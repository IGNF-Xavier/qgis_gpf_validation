"""Construction des URLs et des payloads de l'API Validation.

Fonctions pures (pas d'appel réseau, pas de dépendance à Qt/QGIS) afin de
pouvoir vérifier par des tests unitaires classiques que le plugin dialogue
avec l'API comme décrit par sa spécification OpenAPI :
https://data.geopf.fr/validation/v3/api-docs
"""

from __future__ import annotations

from collections.abc import Iterable
from urllib.parse import quote

from .constants import LIST_MAX_LIMIT


def validations_url(api_base: str) -> str:
    return f"{api_base.rstrip('/')}/validations"


def create_validation_url(api_base: str, retention_days: int) -> str:
    """La rétention est un paramètre d'URL, pas un champ du formulaire."""
    return f"{validations_url(api_base)}?retention={int(retention_days)}"


def validation_detail_url(api_base: str, validation_id: str) -> str:
    return f"{validations_url(api_base)}/{quote(validation_id.strip(), safe='')}"


def abort_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/abort"


def results_csv_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/results.csv"


def source_file_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/files/source"


def normalized_file_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/files/normalized"


def logs_url(api_base: str, validation_id: str) -> str:
    return f"{validation_detail_url(api_base, validation_id)}/logs"


def list_validations_url(
    api_base: str,
    page: int = 1,
    limit: int = LIST_MAX_LIMIT,
    dataset_name: str | None = None,
    status: str | None = None,
) -> str:
    limit = max(1, min(int(limit), LIST_MAX_LIMIT))
    query = [f"page={max(1, int(page))}", f"limit={limit}"]
    if dataset_name:
        # `*` est le joker reconnu par l'API : il doit rester tel quel.
        query.append(f"dataset_name={quote(dataset_name, safe='*')}")
    if status:
        query.append(f"status={quote(status.upper())}")
    return f"{validations_url(api_base)}?{'&'.join(query)}"


def build_start_arguments(
    model_url: str,
    srs: str,
    max_errors: int,
    normalize: bool,
    encoding: str,
    plugins: Iterable[str] | str | None = None,
    extra: dict | None = None,
) -> dict:
    """Construit le corps JSON du PATCH qui lance une validation.

    `plugins` est une chaîne (noms séparés par des virgules) et `extra` un
    objet à part entière : ses clés ne peuvent donc pas écraser les
    paramètres saisis dans l'interface.
    """
    args: dict = {
        "model": model_url,
        "srs": srs,
        "max-errors": int(max_errors),
        "normalize": bool(normalize),
    }
    if encoding:
        args["encoding"] = encoding
    if isinstance(plugins, str):
        plugins = parse_plugins_field(plugins)
    joined = ",".join(p for p in (plugins or []) if p)
    if joined:
        args["plugins"] = joined
    if extra:
        args["extra"] = extra
    return args


def parse_plugins_field(raw: str) -> list:
    """Transforme le champ texte "plugins" (séparé par des virgules) en liste."""
    return [p.strip() for p in (raw or "").split(",") if p.strip()]
