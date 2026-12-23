"""Accès typé aux réglages persistés du plugin (`QgsSettings`).

Toute lecture/écriture de `QgsSettings` passe par cette classe : les clés ne
sont écrites qu'à un seul endroit et les valeurs par défaut sont garanties
cohérentes entre la GUI et les algorithmes Processing.
"""

from __future__ import annotations

import json

from qgis.core import QgsApplication, QgsSettings

from .auth import resolve_authcfg
from .constants import (
    DEFAULT_API_BASE,
    SETTINGS_KEY_API_BASE,
    SETTINGS_KEY_CUSTOM_CATALOG,
    SETTINGS_KEY_DEFAULT_AUTHCFG,
    SETTINGS_KEY_LAST_SAVE_DIR,
    SETTINGS_KEY_OFFICIAL_AUTHCFG,
)
from .models import Referentiel


class PluginSettings:
    """Façade statique autour de `QgsSettings` pour le namespace du plugin."""

    @staticmethod
    def api_base() -> str:
        return QgsSettings().value(SETTINGS_KEY_API_BASE, DEFAULT_API_BASE) or DEFAULT_API_BASE

    @staticmethod
    def set_api_base(value: str) -> None:
        QgsSettings().setValue(SETTINGS_KEY_API_BASE, (value or DEFAULT_API_BASE).rstrip("/"))

    @staticmethod
    def default_authcfg() -> str:
        """Configuration utilisable : celle choisie ici, sinon celle de l'extension officielle."""
        settings = QgsSettings()
        return resolve_authcfg(
            settings.value(SETTINGS_KEY_DEFAULT_AUTHCFG, ""),
            settings.value(SETTINGS_KEY_OFFICIAL_AUTHCFG, ""),
            QgsApplication.authManager().configIds(),
        )

    @staticmethod
    def set_default_authcfg(value: str) -> None:
        QgsSettings().setValue(SETTINGS_KEY_DEFAULT_AUTHCFG, (value or "").strip())

    @staticmethod
    def last_save_dir() -> str:
        import os

        value = QgsSettings().value(SETTINGS_KEY_LAST_SAVE_DIR, "")
        return value if value and os.path.isdir(value) else os.path.expanduser("~")

    @staticmethod
    def remember_save_dir(file_path: str) -> None:
        import os

        if file_path:
            QgsSettings().setValue(SETTINGS_KEY_LAST_SAVE_DIR, os.path.dirname(file_path))

    @staticmethod
    def set_last_save_dir(directory: str) -> None:
        if directory:
            QgsSettings().setValue(SETTINGS_KEY_LAST_SAVE_DIR, directory)

    @staticmethod
    def custom_referentiels() -> list[Referentiel]:
        raw = QgsSettings().value(SETTINGS_KEY_CUSTOM_CATALOG, "")
        if not raw:
            return []
        try:
            rows = json.loads(raw)
        except (TypeError, ValueError):
            return []
        return [Referentiel.from_row(row) for row in rows]

    @staticmethod
    def set_custom_referentiels(referentiels: list[Referentiel]) -> None:
        rows = [r.to_dict() for r in referentiels]
        QgsSettings().setValue(SETTINGS_KEY_CUSTOM_CATALOG, json.dumps(rows, ensure_ascii=False))
