"""Client de haut niveau pour l'API Validation de la Géoplateforme.

Références :
- spécification : https://data.geopf.fr/validation/v3/api-docs
- guide : https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/validation/

Toute la logique d'accès réseau du plugin transite par cette classe : les
algorithmes Processing et l'interface graphique ne connaissent que ce
client, jamais `QNetworkAccessManager` directement. La couche réseau est
injectable, ce qui permet de tester le client sans QGIS.
"""

from __future__ import annotations

import csv
import io
import json
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Callable

from . import urls
from .exceptions import ApiRequestError, GpfValidationError, ModelResolutionError
from .models import ValidationIssue, ValidationSummary
from .referentiel_catalog import normalize_model_url
from .responses import HttpResponse, unwrap_multipart


@dataclass
class UploadResult:
    validation_id: str
    upload_response: dict
    start_response: dict


@dataclass
class ValidationPage:
    validations: list
    has_next: bool = False


def _ensure_ok(response: HttpResponse, method: str, url: str) -> HttpResponse:
    if not response.ok:
        raise ApiRequestError(method, url, response.status_code, response.body, response.error_string)
    return response


def _parse_json(response: HttpResponse, method: str, url: str):
    try:
        return json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ApiRequestError(method, url, response.status_code, response.body) from exc


class ValidationApiClient:
    """Enveloppe les opérations de l'API Validation pour un `authcfg` donné."""

    def __init__(self, api_base: str, authcfg: str = "", network=None):
        self._api_base = api_base.rstrip("/")
        if network is None:
            from ..network.http_client import NetworkClient

            network = NetworkClient(authcfg=authcfg)
        self._network = network

    # ------------------------------------------------------------------
    # Modèle, création et lancement
    # ------------------------------------------------------------------
    def fetch_model_json(self, model_url: str) -> dict:
        """Vérifie que le modèle est lisible et contrôle bien quelque chose.

        La requête est volontairement **anonyme** : le modèle est hébergé par
        un tiers, à qui le jeton Géoplateforme ne doit pas être transmis.
        """
        response = self._network.get(model_url, authenticated=False)
        if not response.ok:
            raise ModelResolutionError(f"Impossible de récupérer le modèle (HTTP {response.status_code}) : {model_url}")
        try:
            data = json.loads(response.body.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ModelResolutionError(f"Le modèle n'est pas un JSON lisible ({model_url}) : {exc}") from exc
        if not isinstance(data, dict):
            raise ModelResolutionError(f"Modèle JSON inattendu, racine non-objet ({model_url}).")
        # Le service accepte n'importe quel JSON et répond « succès » sans rien
        # contrôler (constaté avec un Table Schema de schema.data.gouv.fr).
        files = data.get("files")
        if not isinstance(files, list) or not files:
            raise ModelResolutionError(
                f"Ce fichier n'est pas un modèle du validateur (aucune liste « files ») : {model_url}\n"
                "La validation ne contrôlerait rien. Les schémas de schema.data.gouv.fr (Table Schema, "
                "JSON Schema) sont dans ce cas."
            )
        return data

    def create_validation(
        self,
        archive_path: str,
        retention_days: int,
        progress_cb: Callable[[int, int], None] | None = None,
        is_canceled_cb: Callable[[], bool] | None = None,
    ) -> dict:
        url = urls.create_validation_url(self._api_base, retention_days)
        response = self._network.upload_multipart_file(
            url, archive_path, progress_cb=progress_cb, is_canceled_cb=is_canceled_cb
        )
        data = _parse_json(_ensure_ok(response, "POST", url), "POST", url)
        if not isinstance(data, dict) or not data.get("validationID"):
            raise ApiRequestError("POST", url, response.status_code, b"validationID absent de la reponse")
        return data

    def start_validation(self, validation_id: str, arguments: dict) -> dict:
        url = urls.validation_detail_url(self._api_base, validation_id)
        response = self._network.request_json("PATCH", url, arguments)
        return _parse_json(_ensure_ok(response, "PATCH", url), "PATCH", url)

    def upload_and_start(
        self,
        archive_path: str,
        model_url: str,
        retention_days: int,
        srs: str,
        max_errors: int,
        normalize: bool,
        encoding: str,
        plugins: Iterable[str] | str | None = None,
        extra: dict | None = None,
        verify_model: bool = True,
        progress_cb: Callable[[int, int], None] | None = None,
        is_canceled_cb: Callable[[], bool] | None = None,
    ) -> UploadResult:
        """Enchaîne `POST /validations` (téléversement) et `PATCH` (lancement)."""
        model_url = normalize_model_url(model_url)
        if not model_url or not srs:
            raise GpfValidationError("Le référentiel et le SRS sont obligatoires.")
        # Vérifié avant l'envoi, pour ne pas laisser de validation jamais lancée.
        if verify_model:
            self.fetch_model_json(model_url)

        created = self.create_validation(archive_path, retention_days, progress_cb, is_canceled_cb)
        validation_id = created["validationID"]
        arguments = urls.build_start_arguments(model_url, srs, max_errors, normalize, encoding, plugins, extra)
        try:
            started = self.start_validation(validation_id, arguments)
        except GpfValidationError as exc:
            try:
                self.delete_validation(validation_id)
                outcome = "La validation créée a été supprimée."
            except GpfValidationError:
                outcome = "La validation créée n'a pas pu être supprimée."
            raise GpfValidationError(f"Lancement refusé pour {validation_id} : {exc}. {outcome}") from exc

        return UploadResult(validation_id=validation_id, upload_response=created, start_response=started)

    # ------------------------------------------------------------------
    # Consultation
    # ------------------------------------------------------------------
    def get_validation(self, validation_id: str) -> ValidationSummary:
        url = urls.validation_detail_url(self._api_base, validation_id)
        response = _ensure_ok(self._network.get(url), "GET", url)
        summary = ValidationSummary.from_json(_parse_json(response, "GET", url))
        if summary.is_success and not summary.issues_readable:
            self._read_issues_from_report(summary)
        return summary

    def _read_issues_from_report(self, summary: ValidationSummary) -> None:
        """Le service renvoie parfois un `results` inexploitable : les mêmes messages sont dans le CSV."""
        try:
            text = self.download_results_csv(summary.validation_id).decode("utf-8-sig")
            rows = list(csv.DictReader(io.StringIO(text)))
        except (GpfValidationError, UnicodeDecodeError, csv.Error):
            return
        if rows and {"code", "level", "message"} <= set(rows[0]):
            summary.issues = [ValidationIssue.from_json(row) for row in rows]
            summary.issues_readable = True

    def list_page(
        self,
        page: int = 1,
        limit: int = 50,
        dataset_name: str | None = None,
        status: str | None = None,
    ) -> ValidationPage:
        url = urls.list_validations_url(self._api_base, page=page, limit=limit, dataset_name=dataset_name, status=status)
        response = _ensure_ok(self._network.get(url), "GET", url)
        payload = _parse_json(response, "GET", url)
        items = payload.get("validations") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise ApiRequestError("GET", url, response.status_code, b"reponse inattendue : pas de liste")
        has_next = any(link.get("rel") == "next" for link in payload.get("links") or [] if isinstance(link, dict))
        return ValidationPage([ValidationSummary.from_json(item) for item in items], has_next)

    def wait_until_finished(
        self,
        validation_id: str,
        interval_s: float = 5.0,
        timeout_s: float = 600.0,
        is_canceled_cb: Callable[[], bool] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> ValidationSummary:
        """Interroge la validation jusqu'à sa fin, une annulation ou le délai.

        Rend le dernier état connu : l'appelant teste `is_finished`.
        """
        deadline = clock() + timeout_s
        summary = self.get_validation(validation_id)
        next_poll = clock() + interval_s
        while not summary.is_finished and clock() < deadline:
            if is_canceled_cb and is_canceled_cb():
                break
            if clock() >= next_poll:
                summary = self.get_validation(validation_id)
                next_poll = clock() + interval_s
            else:
                sleep(0.2)
        return summary

    # ------------------------------------------------------------------
    # Téléchargements
    # ------------------------------------------------------------------
    def _download(self, url: str) -> bytes:
        response = _ensure_ok(self._network.get(url), "GET", url)
        return unwrap_multipart(response.body, response.header("Content-Type"))

    def download_results_csv(self, validation_id: str) -> bytes:
        return self._download(urls.results_csv_url(self._api_base, validation_id))

    def download_source_file(self, validation_id: str) -> bytes:
        return self._download(urls.source_file_url(self._api_base, validation_id))

    def download_normalized_file(self, validation_id: str) -> bytes:
        return self._download(urls.normalized_file_url(self._api_base, validation_id))

    def download_logs(self, validation_id: str) -> list[str]:
        url = urls.logs_url(self._api_base, validation_id)
        response = _ensure_ok(self._network.get(url), "GET", url)
        data = _parse_json(response, "GET", url)
        if not isinstance(data, list):
            raise ApiRequestError("GET", url, response.status_code, b"reponse inattendue : pas de liste")
        return [item if isinstance(item, str) else json.dumps(item, ensure_ascii=False) for item in data]

    # ------------------------------------------------------------------
    # Annulation et suppression
    # ------------------------------------------------------------------
    def abort_validation(self, validation_id: str) -> None:
        """Interrompt une validation en cours ; ses ressources ne sont plus récupérables."""
        url = urls.abort_url(self._api_base, validation_id)
        _ensure_ok(self._network.post(url), "POST", url)

    def delete_validation(self, validation_id: str) -> None:
        """Supprime la validation et toutes ses ressources (statut `deleted`)."""
        url = urls.validation_detail_url(self._api_base, validation_id)
        _ensure_ok(self._network.delete(url), "DELETE", url)
