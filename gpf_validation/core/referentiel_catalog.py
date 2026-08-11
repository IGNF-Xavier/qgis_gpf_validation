"""Récupération et mise en forme du catalogue de référentiels.

La Géoplateforme s'appuie sur schema.data.gouv.fr comme registre de
schémas de validation (voir `SCHEMA_DATA_GOUV_CATALOG_URL`). Ce module ne
dépend ni de Qt ni de QGIS : il n'utilise que `urllib` (comme le faisait le
plugin d'origine) afin de pouvoir être testé avec un simple `pytest`, et
d'être réutilisable depuis un algorithme Processing comme depuis un widget.
"""

from __future__ import annotations

import csv
import json
import ssl
import urllib.request

from .constants import BUILTIN_REFERENTIELS, SCHEMA_DATA_GOUV_CATALOG_URL
from .exceptions import ModelResolutionError
from .models import Referentiel

# Champs candidats pour le statut de maturité d'un schéma, dans l'index
# schema.data.gouv.fr (le plus significatif en premier).
_STATUS_FIELDS = ("status", "schema_status", "maturity", "stability")


def _is_json_schema_url(url: str) -> bool:
    return bool(url) and url.strip().lower().endswith(".json")


def _pick_status(entry: dict) -> str:
    for field in _STATUS_FIELDS:
        value = (entry.get(field) or "").strip()
        if value:
            return value
    return ""


def _extract_versions(entry: dict, include_all: bool) -> list[str]:
    versions = []
    for version in entry.get("versions") or []:
        url_v = (version.get("schema_url") or "").strip()
        tag = (version.get("version") or "").strip()
        if _is_json_schema_url(url_v) and tag:
            versions.append(tag)
    if not include_all and versions:
        return [versions[-1]]
    return versions


def parse_schema_index(index: dict, type_filter: str | None = None, include_all_versions: bool = True) -> list[Referentiel]:
    """Transforme l'index brut schema.data.gouv.fr en une liste de `Referentiel`.

    Ne conserve que les entrées dont le schéma "courant" pointe vers un
    fichier `.json` explicite (comportement du plugin d'origine, conservé
    car l'API Validation attend un modèle JSON).
    """
    referentiels: list[Referentiel] = []
    for entry in index.get("schemas", []):
        schema_type = (entry.get("schema_type") or "").strip()
        if type_filter and schema_type != type_filter:
            continue

        url_doc = (entry.get("schema_url") or "").strip()
        if not _is_json_schema_url(url_doc):
            continue

        referentiels.append(
            Referentiel(
                nom=(entry.get("name") or "").strip(),
                titre=(entry.get("title") or "").strip(),
                type=schema_type,
                mandataire=(entry.get("contact") or "").strip(),
                url_doc=url_doc,
                versions=tuple(_extract_versions(entry, include_all_versions)),
                statut=_pick_status(entry),
            )
        )

    referentiels.sort(key=lambda r: ((r.titre or "").lower(), (r.nom or "").lower(), r.url_doc.lower()))
    return referentiels


def fetch_schema_index(url: str = SCHEMA_DATA_GOUV_CATALOG_URL, timeout: int = 30) -> dict:
    """Télécharge l'index JSON brut. Lève `ModelResolutionError` en cas d'échec."""
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(url, timeout=timeout, context=context) as response:
            raw = response.read().decode("utf-8")
        return json.loads(raw)
    except Exception as exc:  # noqa: BLE001 - toutes les erreurs réseau/JSON sont converties
        raise ModelResolutionError(f"Échec du téléchargement du catalogue ({url}) : {exc}") from exc


def fetch_referentiels(
    url: str = SCHEMA_DATA_GOUV_CATALOG_URL,
    type_filter: str | None = None,
    include_all_versions: bool = True,
    timeout: int = 30,
) -> list[Referentiel]:
    """Point d'entrée haut niveau : télécharge puis parse le catalogue distant."""
    return parse_schema_index(fetch_schema_index(url, timeout), type_filter, include_all_versions)


def builtin_referentiels() -> list[Referentiel]:
    """Référentiel(s) embarqué(s), disponible(s) sans accès réseau."""
    return [Referentiel(nom=nom, titre=nom, url_doc=url, versions=("2.0",), statut="intégré") for nom, url in BUILTIN_REFERENTIELS]


def write_csv(path: str, referentiels: list[Referentiel]) -> int:
    """Écrit le catalogue au format CSV (nom,titre,type,mandataire,url_doc,versions,statut).

    Retourne le nombre de lignes écrites.
    """
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["nom", "titre", "type", "mandataire", "url_doc", "versions", "statut"])
        for referentiel in referentiels:
            writer.writerow(referentiel.to_row())
    return len(referentiels)
