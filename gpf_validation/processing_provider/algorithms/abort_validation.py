"""Algorithme : annuler une validation."""

from __future__ import annotations

from qgis.core import QgsProcessingException, QgsProcessingOutputString, QgsProcessingParameterBoolean

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class AbortValidationAlgorithm(GpfAlgorithmBase):
    CONFIRM = "CONFIRM"
    OUT_MESSAGE = "OUT_MESSAGE"

    def name(self):
        return "geopf_abort_validation"

    def displayName(self):
        return "Géoplateforme – Annuler une validation"

    def shortHelpString(self):
        return (
            "Interrompt une validation en cours (POST /validations/{id}/abort). Ses ressources (données, logs) "
            "ne sont plus récupérables ensuite. Action définitive."
        )

    def createInstance(self):
        return AbortValidationAlgorithm()

    def initAlgorithm(self, config=None):
        self.add_validation_id_parameter()
        self.addParameter(
            QgsProcessingParameterBoolean(self.CONFIRM, "Je confirme l'annulation définitive", defaultValue=False)
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_MESSAGE, "Message"))

    def processAlgorithm(self, parameters, context, feedback):
        validation_id = self.validation_id(parameters, context)
        if not self.parameterAsBool(parameters, self.CONFIRM, context):
            raise QgsProcessingException("Annulation abandonnée : la case de confirmation n'est pas cochée.")
        try:
            self.build_client(parameters, context).abort_validation(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc
        message = f"Validation {validation_id} annulée."
        feedback.pushInfo(message)
        return {self.OUT_MESSAGE: message}
