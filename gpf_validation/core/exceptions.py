"""Hiérarchie d'exceptions du plugin.

Toutes les erreurs métier (réseau, authentification, modèle invalide...)
sont converties vers ces types afin que la couche GUI et les algorithmes
Processing n'aient qu'un seul type d'erreur à intercepter.
"""

from __future__ import annotations

from .responses import error_detail

_STATUS_HINTS = {
    0: "pas de réponse (réseau, délai dépassé ou envoi annulé)",
    401: "authentification refusée : vérifiez la configuration OAuth2 sélectionnée",
    403: "accès refusé à ce compte",
    404: "validation introuvable",
    413: "archive trop volumineuse",
}


class GpfValidationError(Exception):
    """Racine commune de toutes les erreurs du plugin."""


class AuthConfigMissingError(GpfValidationError):
    """La configuration d'authentification (authcfg) est absente ou inutilisable."""

    def __init__(self, message: str = "Aucune configuration d'authentification définie."):
        super().__init__(message)


class ApiRequestError(GpfValidationError):
    """Une requête vers l'API Validation a échoué (statut HTTP hors 2xx)."""

    def __init__(self, method: str, url: str, status_code: int, body: bytes = b"", reason: str = ""):
        self.method = method
        self.url = url
        self.status_code = status_code
        self.body = body
        parts = [part for part in (_STATUS_HINTS.get(status_code), error_detail(body) or reason) if part]
        message = f"{method} {url} -> HTTP {status_code}"
        super().__init__(f"{message} : {' — '.join(parts)}" if parts else message)


class ModelResolutionError(GpfValidationError):
    """Le référentiel/modèle sélectionné n'a pas pu être récupéré ou lu."""


class ValidationPolicyError(GpfValidationError):
    """Une opération est refusée par une règle métier (ex. statut != SUCCESS)."""
