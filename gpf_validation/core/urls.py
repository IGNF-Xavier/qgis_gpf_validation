"""Construction des URLs et des payloads de l'API Validation.

Fonctions pures (pas d'appel réseau, pas de dépendance à Qt/QGIS) afin de
pouvoir vérifier par des tests unitaires classiques que le plugin dialogue
avec l'API comme documenté :
https://geoplateforme.github.io/tutoriels/production/hautniveau/validation/api/
"""

from __future__ import annotations

from collections.abc import Iterable
from urllib.parse import quote


def validations_url(api_base: str) -> str:
    return f"{api_base.rstrip('/')}/validations"


def validation_detail_url(api_base: str, validation_id: str) -> str:
    return f"{validations_url(api_base)}/{validation_id}"


def results_csv_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/results.csv"


def source_file_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/files/source"


def normalized_file_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/files/normalize"


def logs_url(api_base: str, validation_id: str, page: int = 1, limit: int = 1000) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/logs?page={page}&limit={limit}"


def list_validations_url(
    api_base: str,
    page: int = 1,
    limit: int = 100,
    dataset_name: str | None = None,
    status: str | None = None,
) -> str:
    query = [f"page={page}", f"limit={limit}"]
    if dataset_name:
        query.append(f"dataset_name={quote(dataset_name)}")
    if status:
        query.append(f"status={quote(status)}")
    return f"{validations_url(api_base)}?{'&'.join(query)}"


def build_start_arguments(
    model_url: str,
    srs: str,
    max_errors: int,
    normalize: bool,
    encoding: str,
    plugins: Iterable[str] | None = None,
    extra: dict | None = None,
) -> dict:
    """Construit le corps JSON envoyé pour démarrer une validation.

    Les clés `extra` ne peuvent jamais écraser un paramètre "connu" : c'est
    volontaire, pour éviter qu'un champ libre mal formé ne corrompe une
    valeur saisie explicitement dans l'interface.
    """
    args = {
        "model": model_url,
        "srs": srs,
        "max-errors": int(max_errors),
        "normalize": bool(normalize),
        "encoding": encoding,
    }
    plugin_list = [p for p in (plugins or []) if p]
    if plugin_list:
        args["plugins"] = plugin_list
    for key, value in (extra or {}).items():
        args.setdefault(key, value)
    return args


def parse_plugins_field(raw: str) -> list:
    """Transforme le champ texte "plugins" (séparé par des virgules) en liste."""
    return [p.strip() for p in (raw or "").split(",") if p.strip()]
