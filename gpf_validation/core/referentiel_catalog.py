"""Catalogue des modèles de validation.

Le service de validation attend un modèle au format de
[IGNF/validator](https://github.com/IGNF/validator). Le guide officiel
désigne deux sources :

- les standards d'urbanisme CNIG : dépôt IGNF/validator-config-gpu ;
- les autres standards : dépôt IGNF/validator.

La liste des modèles est embarquée dans le plugin (aucun appel réseau pour
l'afficher) et peut être actualisée depuis GitHub à la demande. Ce module ne
dépend ni de Qt ni de QGIS.
"""

from __future__ import annotations

import csv
import json
import os
import re
import urllib.request

from .constants import GPU_MODEL_URL_TEMPLATE, GPU_MODELS_LISTING_URL, VALIDATOR_MODELS
from .exceptions import ModelResolutionError
from .models import Referentiel

SNAPSHOT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "gpu_models.json")

_MODEL_NAME = re.compile(r"^(cnig|GPU)_[A-Za-z0-9_]+$")
_GITHUB_BLOB = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/blob/(.+)$")


def normalize_model_url(value: str) -> str:
    """Accepte un nom de modèle, une URL directe ou une page GitHub.

    - `cnig_PLU_2024` devient l'URL publiée du modèle ;
    - `https://github.com/…/blob/…` (page HTML) devient l'URL du fichier brut.
    """
    value = (value or "").strip()
    if _MODEL_NAME.match(value):
        return GPU_MODEL_URL_TEMPLATE.format(name=value)
    match = _GITHUB_BLOB.match(value)
    if match:
        owner, repo, rest = match.groups()
        return f"https://raw.githubusercontent.com/{owner}/{repo}/{rest}"
    return value


def family_of(name: str) -> str:
    if name.startswith("GPU_"):
        return "GpU"
    parts = name.split("_")
    return parts[1] if len(parts) > 1 else name


def default_plugins(name: str) -> str:
    """Les standards CNIG d'urbanisme doivent être validés avec le plugin CNIG."""
    return "CNIG" if name.startswith("cnig_") else ""


def gpu_referentiel(name: str) -> Referentiel:
    return Referentiel(
        nom=name,
        titre=name.replace("cnig_", "CNIG ").replace("_", " "),
        famille=family_of(name),
        source="IGNF/validator-config-gpu",
        plugins=default_plugins(name),
        url_doc=GPU_MODEL_URL_TEMPLATE.format(name=name),
    )


def validator_referentiels() -> list[Referentiel]:
    return [
        Referentiel(nom=nom, titre=titre, famille=famille, source="IGNF/validator", url_doc=url)
        for nom, titre, famille, url in VALIDATOR_MODELS
    ]


def snapshot_model_names() -> list[str]:
    try:
        with open(SNAPSHOT_PATH, encoding="utf-8") as handle:
            return list(json.load(handle)["models"])
    except (OSError, ValueError, KeyError):
        return []


def builtin_referentiels(gpu_names: list[str] | None = None) -> list[Referentiel]:
    """Modèles disponibles sans réseau. Le premier est l'exemple PCRS."""
    names = snapshot_model_names() if gpu_names is None else gpu_names
    return validator_referentiels() + [gpu_referentiel(name) for name in names]


def parse_gpu_listing(listing: object) -> list[str]:
    """Noms des modèles à partir de la réponse « contents » de l'API GitHub."""
    if not isinstance(listing, list):
        return []
    names = [
        str(entry.get("name"))
        for entry in listing
        if isinstance(entry, dict) and entry.get("type") == "dir" and _MODEL_NAME.match(str(entry.get("name") or ""))
    ]
    return sorted(names, key=str.lower)


def fetch_gpu_model_names(url: str = GPU_MODELS_LISTING_URL, timeout: int = 30) -> list[str]:
    """Liste à jour des modèles d'urbanisme (requête sans authentification)."""
    request = urllib.request.Request(url, headers={"User-Agent": "gpf-validation-qgis"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            names = parse_gpu_listing(json.loads(response.read().decode("utf-8")))
    except Exception as exc:  # noqa: BLE001 - toutes les erreurs réseau/JSON sont converties
        raise ModelResolutionError(f"Échec du téléchargement de la liste des modèles ({url}) : {exc}") from exc
    if not names:
        raise ModelResolutionError(f"Aucun modèle trouvé à l'adresse {url}.")
    return names


def write_csv(path: str, referentiels: list[Referentiel]) -> int:
    """Écrit le catalogue au format CSV et retourne le nombre de lignes."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["nom", "titre", "famille", "source", "plugins", "url_doc"])
        for referentiel in referentiels:
            writer.writerow(referentiel.to_row())
    return len(referentiels)
