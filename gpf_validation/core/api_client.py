"""Client de haut niveau pour l'API Validation de la Géoplateforme.

Documentation de référence :
https://geoplateforme.github.io/tutoriels/production/hautniveau/validation/api/

Toute la logique d'accès réseau du plugin transite par cette classe : les
algorithmes Processing et l'interface graphique ne connaissent que ce
client, jamais `QNetworkAccessManager` directement. Cela élimine la
duplication qui existait dans le plugin d'origine (le même code
`http_get`/`http_json_request` était recopié dans cinq fichiers
différents) et centralise l'interprétation des erreurs HTTP.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Callable

from ..network.http_client import HttpResponse, NetworkClient
from . import urls
from .exceptions import ApiRequestError, ModelResolutionError
from .models import ValidationSummary


@dataclass
class UploadResult:
    validation_id: str
    upload_response: dict
    start_response: dict


def _ensure_ok(response: HttpResponse, method: str, url: str) -> HttpResponse:
    if not response.ok:
        raise ApiRequestError(method, url, response.status_code, response.body)
    return response


def _parse_json(response: HttpResponse, context: str) -> dict:
    try:
        return json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiRequestError("GET", context, response.status_code, response.body) from exc


class ValidationApiClient:
    """Enveloppe les opérations de l'API Validation pour un `authcfg` donné."""

    def __init__(self, api_base: str, authcfg: str = ""):
        self._api_base = api_base.rstrip("/")
        self._authcfg = authcfg
        self._network = NetworkClient(authcfg=authcfg)

    # ------------------------------------------------------------------
    # Téléversement + démarrage
    # ------------------------------------------------------------------
    def fetch_model_json(self, model_url: str) -> dict:
        response = self._network.get(model_url)
        if not response.ok:
            raise ModelResolutionError(f"Impossible de récupérer le modèle ({response.status_code}) : {model_url}")
        try:
            data = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelResolutionError(f"Modèle JSON illisible ({model_url}) : {exc}") from exc
        if not isinstance(data, dict):
            raise ModelResolutionError(f"Modèle JSON inattendu, racine non-objet ({model_url}).")
        return data

    def start_validation(self, validation_id: str, arguments: dict) -> dict:
        url = urls.validation_detail_url(self._api_base, validation_id)
        response = self._network.request_json("PATCH", url, arguments)
        if response.status_code == 405 or not response.ok:
            response = self._network.request_json("PUT", url, arguments)
        _ensure_ok(response, "PATCH/PUT", url)
        return _parse_json(response, url)

    def upload_and_start(
        self,
        zip_path: str,
        model_url: str,
        retention_days: int,
        srs: str,
        max_errors: int,
        normalize: bool,
        encoding: str,
        plugins: Iterable[str] | None = None,
        extra: dict | None = None,
        verify_model: bool = True,
        progress_cb: Callable[[int, int], None] | None = None,
        is_canceled_cb: Callable[[], bool] | None = None,
    ) -> UploadResult:
        """Téléverse une archive ZIP puis démarre la validation.

        Correspond au flux `POST /validations` (multipart) suivi de
        `PATCH /validations/{id}` décrit par le tutoriel API Validation.
        """
        upload_url = urls.validations_url(self._api_base)
        response = self._network.upload_multipart_file(
            upload_url,
            zip_path,
            extra_fields={"retention": str(int(retention_days))},
            progress_cb=progress_cb,
            is_canceled_cb=is_canceled_cb,
        )
        _ensure_ok(response, "POST", upload_url)
        upload_json = _parse_json(response, upload_url)

        validation_id = upload_json.get("validationID")
        if not validation_id:
            raise ApiRequestError("POST", upload_url, response.status_code, b"validationID absent de la reponse")

        if verify_model:
            self.fetch_model_json(model_url)

        arguments = urls.build_start_arguments(
            model_url=model_url,
            srs=srs,
            max_errors=max_errors,
            normalize=normalize,
            encoding=encoding,
            plugins=plugins,
            extra=extra,
        )
        start_json = self.start_validation(validation_id, arguments)

        return UploadResult(validation_id=validation_id, upload_response=upload_json, start_response=start_json)

    # ------------------------------------------------------------------
    # Consultation
    # ------------------------------------------------------------------
    def get_validation(self, validation_id: str) -> ValidationSummary:
        url = urls.validation_detail_url(self._api_base, validation_id)
        response = _ensure_ok(self._network.get(url), "GET", url)
        return ValidationSummary.from_json(_parse_json(response, url))

    def list_validations(
        self,
        page: int = 1,
        limit: int = 100,
        dataset_name: str | None = None,
        status: str | None = None,
        with_details: bool = False,
    ) -> list[ValidationSummary]:
        url = urls.list_validations_url(self._api_base, page=page, limit=limit, dataset_name=dataset_name, status=status)
        response = _ensure_ok(self._network.get(url), "GET", url)
        payload = _parse_json(response, url)
        raw_items = payload.get("validations") if isinstance(payload, dict) else payload
        if raw_items is None and isinstance(payload, dict):
            raw_items = payload.get("items")
        if not isinstance(raw_items, list):
            raise ApiRequestError("GET", url, response.status_code, b"reponse inattendue : pas de liste")

        summaries = [ValidationSummary.from_json(item) for item in raw_items]
        if with_details:
            summaries = [self.get_validation(s.validation_id) if s.validation_id else s for s in summaries]
        return summaries

    # ------------------------------------------------------------------
    # Téléchargements (uniquement si statut == SUCCESS, imposé par l'appelant)
    # ------------------------------------------------------------------
    def download_results_csv(self, validation_id: str) -> bytes:
        url = urls.results_csv_url(self._api_base, validation_id)
        return _ensure_ok(self._network.get(url), "GET", url).body

    def download_source_file(self, validation_id: str) -> HttpResponse:
        url = urls.source_file_url(self._api_base, validation_id)
        return _ensure_ok(self._network.get(url), "GET", url)

    def download_normalized_file(self, validation_id: str) -> HttpResponse:
        url = urls.normalized_file_url(self._api_base, validation_id)
        return _ensure_ok(self._network.get(url), "GET", url)

    def download_logs(self, validation_id: str, page_size: int = 1000, max_pages: int = 2000) -> list[str]:
        lines: list[str] = []
        page = 1
        while page <= max_pages:
            url = urls.logs_url(self._api_base, validation_id, page=page, limit=page_size)
            response = self._network.get(url)
            if not response.ok:
                if page == 1:
                    raise ApiRequestError("GET", url, response.status_code, response.body)
                break
            batch = _parse_json(response, url)
            if not isinstance(batch, list) or not batch:
                break
            lines.extend(str(item) for item in batch)
            if len(batch) < page_size:
                break
            page += 1
        return lines

    # ------------------------------------------------------------------
    # Suppression
    # ------------------------------------------------------------------
    def delete_validation_data(self, validation_id: str) -> None:
        """Supprime les fichiers source/normalisé côté serveur.

        La validation et le rapport `results.csv` restent consultables :
        c'est le comportement documenté de l'API (`DELETE /validations/{id}`
        ne supprime que les données, pas l'historique de validation).
        """
        url = urls.validation_detail_url(self._api_base, validation_id)
        _ensure_ok(self._network.delete(url), "DELETE", url)
