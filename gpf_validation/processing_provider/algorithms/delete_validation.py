"""Algorithme : supprimer une validation et ses ressources."""

from __future__ import annotations

from qgis.core import (
    QgsApplication,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
)

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class DeleteValidationDataAlgorithm(GpfAlgorithmBase):
    CONFIRM_DELETE = "CONFIRM_DELETE"
    REQUIRE_OAUTH2 = "REQUIRE_OAUTH2"
    OUT_MESSAGE = "OUT_MESSAGE"

    def name(self):
        return "geopf_delete_validation_data"

    def displayName(self):
        return "Géoplateforme – Supprimer une validation"

    def shortHelpString(self):
        return (
            "Supprime une validation (DELETE /validations/{id}). Elle passe au statut « deleted » et toutes "
            "ses ressources (données, rapport, logs) sont effacées de la plateforme. Action définitive."
        )

    def createInstance(self):
        return DeleteValidationDataAlgorithm()

    def initAlgorithm(self, config=None):
        self.add_validation_id_parameter()
        self.addParameter(
            QgsProcessingParameterBoolean(self.CONFIRM_DELETE, "Je confirme la suppression côté serveur", defaultValue=False)
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.REQUIRE_OAUTH2, "Exiger que l'authentification soit OAuth2", defaultValue=False)
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_MESSAGE, "Message"))

    def processAlgorithm(self, parameters, context, feedback):
        validation_id = self.validation_id(parameters, context)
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
            client.delete_validation(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        message = f"Validation {validation_id} supprimée, ainsi que ses ressources."
        feedback.pushInfo(message)
        return {self.OUT_MESSAGE: message}
