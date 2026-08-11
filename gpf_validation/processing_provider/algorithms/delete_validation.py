"""Algorithme : supprimer les données (source/normalisé) d'une validation."""

from __future__ import annotations

from qgis.core import (
    QgsApplication,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterString,
)

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class DeleteValidationDataAlgorithm(GpfAlgorithmBase):
    VALIDATION_ID = "VALIDATION_ID"
    CONFIRM_DELETE = "CONFIRM_DELETE"
    REQUIRE_OAUTH2 = "REQUIRE_OAUTH2"
    OUT_MESSAGE = "OUT_MESSAGE"

    def name(self):
        return "geopf_delete_validation_data"

    def displayName(self):
        return "Géoplateforme – Supprimer les données d'une validation"

    def shortHelpString(self):
        return (
            "Supprime côté serveur les fichiers source et normalisé d'une validation "
            "(DELETE /validations/{id}). La validation et son rapport (results.csv) "
            "restent consultables : comportement documenté de l'API."
        )

    def createInstance(self):
        return DeleteValidationDataAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(self.VALIDATION_ID, "validationID"))
        self.addParameter(
            QgsProcessingParameterBoolean(self.CONFIRM_DELETE, "Je confirme la suppression côté serveur", defaultValue=False)
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.REQUIRE_OAUTH2, "Exiger que l'authentification soit OAuth2", defaultValue=False)
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_MESSAGE, "Message"))

    def processAlgorithm(self, parameters, context, feedback):
        validation_id = self.parameterAsString(parameters, self.VALIDATION_ID, context).strip()
        if not validation_id:
            raise QgsProcessingException("validationID manquant.")
        if not self.parameterAsBool(parameters, self.CONFIRM_DELETE, context):
            raise QgsProcessingException("Suppression annulée : la case de confirmation n'est pas cochée.")

        authcfg = self.parameterAsString(parameters, self.AUTH_CONFIG, context).strip()
        if self.parameterAsBool(parameters, self.REQUIRE_OAUTH2, context):
            method_key = QgsApplication.authManager().configAuthMethodKey(authcfg) or ""
            if "oauth" not in method_key.lower():
                raise QgsProcessingException(
                    f"La configuration d'authentification sélectionnée n'est pas OAuth2 (méthode détectée : « {method_key} »)."
                )

        client = self.build_client(parameters, context)
        try:
            client.delete_validation_data(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        message = f"Données supprimées pour {validation_id} (source et normalisé). Le rapport reste accessible."
        feedback.pushInfo(message)
        return {self.OUT_MESSAGE: message}
