"""Tests du client API avec un réseau simulé (sans QGIS)."""

import json

import pytest

from gpf_validation.core.api_client import ValidationApiClient
from gpf_validation.core.exceptions import ApiRequestError, GpfValidationError, ModelResolutionError
from gpf_validation.core.responses import HttpResponse, unwrap_multipart

BASE = "https://api.example.org/api"
MODEL = "https://models.example.org/m.json"


def reply(status=200, payload=None, body=None, content_type="application/json"):
    body = json.dumps(payload).encode() if body is None else body
    return HttpResponse(status, body, {"content-type": content_type})


class FakeNetwork:
    def __init__(self, **replies):
        self.replies = replies
        self.calls = []

    def _answer(self, verb, url, *details):
        self.calls.append((verb, url, *details))
        return self.replies[verb].pop(0)

    def get(self, url, authenticated=True):
        return self._answer("GET", url, authenticated)

    def post(self, url):
        return self._answer("POST", url)

    def delete(self, url):
        return self._answer("DELETE", url)

    def request_json(self, method, url, payload):
        return self._answer(method, url, payload)

    def upload_multipart_file(self, url, path, **kwargs):
        return self._answer("UPLOAD", url, path)


def launch(network, **overrides):
    options = dict(retention_days=3, srs="EPSG:2154", max_errors=10, normalize=False, encoding="UTF-8")
    options.update(overrides)
    return ValidationApiClient(BASE, network=network).upload_and_start("a.zip", MODEL, **options)


def test_upload_flow_fetches_model_anonymously_before_uploading():
    network = FakeNetwork(
        GET=[reply(payload={"name": "m"})],
        UPLOAD=[reply(201, {"validationID": "v1"})],
        PATCH=[reply(payload={"status": "progress"})],
    )
    assert launch(network, plugins=["CNIG"]).validation_id == "v1"
    assert [call[0] for call in network.calls] == ["GET", "UPLOAD", "PATCH"]
    # Le jeton ne doit pas partir vers l'hébergeur du modèle.
    assert network.calls[0] == ("GET", MODEL, False)
    assert network.calls[1][1] == f"{BASE}/validations?retention=3"
    assert network.calls[2][2]["plugins"] == "CNIG"


def test_unreadable_model_stops_before_upload():
    network = FakeNetwork(GET=[reply(body=b"<html>")])
    with pytest.raises(ModelResolutionError):
        launch(network)
    assert len(network.calls) == 1


def test_refused_launch_removes_the_orphan_validation():
    problem = {"title": "Conflit", "detail": "etat incorrect"}
    network = FakeNetwork(
        GET=[reply(payload={})],
        UPLOAD=[reply(201, {"validationID": "v1"})],
        PATCH=[reply(409, problem)],
        DELETE=[reply(204, body=b"")],
    )
    with pytest.raises(GpfValidationError, match="etat incorrect.*a été supprimée"):
        launch(network)
    assert network.calls[-1] == ("DELETE", f"{BASE}/validations/v1")


def test_list_page_reads_pagination_links():
    payload = {"validations": [{"validationID": "v1", "status": "deleted"}], "links": [{"rel": "next"}]}
    page = ValidationApiClient(BASE, network=FakeNetwork(GET=[reply(payload=payload)])).list_page()
    assert page.has_next and page.validations[0].is_deleted


def test_logs_are_fetched_in_one_call():
    network = FakeNetwork(GET=[reply(payload=["a"] * 1500)])
    assert len(ValidationApiClient(BASE, network=network).download_logs("v1")) == 1500
    assert network.calls == [("GET", f"{BASE}/validations/v1/logs", True)]


def test_abort_and_delete_routes():
    network = FakeNetwork(POST=[reply(204, body=b"")], DELETE=[reply(204, body=b"")])
    client = ValidationApiClient(BASE, network=network)
    client.abort_validation("v1")
    client.delete_validation("v1")
    assert network.calls == [("POST", f"{BASE}/validations/v1/abort"), ("DELETE", f"{BASE}/validations/v1")]


def test_problem_detail_is_reported():
    problem = {"title": "Etat de la validation incorrect", "detail": "pas de rapport"}
    client = ValidationApiClient(BASE, network=FakeNetwork(GET=[reply(409, problem)]))
    with pytest.raises(ApiRequestError, match="HTTP 409 : pas de rapport"):
        client.download_results_csv("v1")


def test_wait_until_finished_polls_until_final_status():
    network = FakeNetwork(GET=[reply(payload={"status": "progress"}), reply(payload={"status": "success"})])
    now = [0.0]
    summary = ValidationApiClient(BASE, network=network).wait_until_finished(
        "v1", interval_s=5, timeout_s=60, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0]
    )
    assert summary.is_success and len(network.calls) == 2


def test_wait_until_finished_gives_up_after_timeout():
    network = FakeNetwork(GET=[reply(payload={"status": "progress"}) for _ in range(5)])
    now = [0.0]
    summary = ValidationApiClient(BASE, network=network).wait_until_finished(
        "v1", interval_s=5, timeout_s=12, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0]
    )
    assert not summary.is_finished and len(network.calls) <= 4


def test_unwrap_multipart_only_when_body_really_is_multipart():
    body = b'--B\r\nContent-Disposition: form-data; name="f"\r\n\r\na;b\r\n--B--\r\n'
    assert unwrap_multipart(body, "multipart/form-data; boundary=B") == b"a;b"
    assert unwrap_multipart(b"a;b", "multipart/form-data") == b"a;b"
    assert unwrap_multipart(b"PK..", "application/zip") == b"PK.."
