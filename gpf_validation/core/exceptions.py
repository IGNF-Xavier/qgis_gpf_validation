"""Hiérarchie d'exceptions du plugin.

Toutes les erreurs métier (réseau, authentification, modèle invalide...)
sont converties vers ces types afin que la couche GUI et les algorithmes
Processing n'aient qu'un seul type d'erreur à intercepter.
"""

from __future__ import annotations


class GpfValidationError(Exception):
    """Racine commune de toutes les erreurs du plugin."""


class AuthConfigMissingError(GpfValidationError):
    """Aucune configuration d'authentification (authcfg) n'a été fournie."""

    def __init__(self, message: str = "Aucune configuration d'authentification définie."):
        super().__init__(message)


class ApiRequestError(GpfValidationError):
    """Une requête vers l'API Validation a échoué (statut HTTP hors 2xx)."""

    def __init__(self, method: str, url: str, status_code: int, body: bytes = b""):
        self.method = method
        self.url = url
        self.status_code = status_code
        self.body = body
        snippet = body[:300].decode("utf-8", "ignore") if body else ""
        super().__init__(f"{method} {url} -> HTTP {status_code}{': ' + snippet if snippet else ''}")


class ModelResolutionError(GpfValidationError):
    """Le référentiel/modèle sélectionné n'a pas pu être récupéré ou lu."""


class ValidationPolicyError(GpfValidationError):
    """Une opération est refusée par une règle métier (ex. statut != SUCCESS)."""
