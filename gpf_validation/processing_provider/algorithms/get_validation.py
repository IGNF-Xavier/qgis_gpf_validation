"""Algorithme : consulter une validation, en attendant éventuellement sa fin."""

from __future__ import annotations

import json
from dataclasses import asdict

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputBoolean,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterNumber,
)

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class GetValidationAlgorithm(GpfAlgorithmBase):
    WAIT = "WAIT"
    TIMEOUT = "TIMEOUT"

    OUT_STATUS = "OUT_STATUS"
    OUT_FINISHED = "OUT_FINISHED"
    OUT_ERROR_COUNT = "OUT_ERROR_COUNT"
    OUT_WARNING_COUNT = "OUT_WARNING_COUNT"
    OUT_JSON = "OUT_JSON"

    def name(self):
        return "geopf_get_validation"

    def displayName(self):
        return "Géoplateforme – Consulter une validation (attendre la fin)"

    def shortHelpString(self):
        return (
            "Rend le statut d'une validation et ses messages. Avec « Attendre la fin », interroge l'API "
            "toutes les 5 secondes : à placer après un envoi dans un modèle.\n\n"
            "Attention : SUCCESS signifie que le traitement est allé à son terme, pas que les données sont "
            "conformes. Regardez le nombre d'erreurs (-1 : le service ne l'a pas transmis)."
        )

    def createInstance(self):
        return GetValidationAlgorithm()

    def initAlgorithm(self, config=None):
        self.add_validation_id_parameter()
        self.addParameter(QgsProcessingParameterBoolean(self.WAIT, "Attendre la fin du traitement", defaultValue=True))
        self.addParameter(
            QgsProcessingParameterNumber(
                self.TIMEOUT, "Attente maximale (secondes)", QgsProcessingParameterNumber.Type.Integer,
                defaultValue=1800, minValue=1,
            )
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_STATUS, "Statut"))
        self.addOutput(QgsProcessingOutputBoolean(self.OUT_FINISHED, "Traitement fini"))
        self.addOutput(QgsProcessingOutputNumber(self.OUT_ERROR_COUNT, "Nombre d'erreurs (ERROR et FATAL)"))
        self.addOutput(QgsProcessingOutputNumber(self.OUT_WARNING_COUNT, "Nombre d'avertissements"))
        self.addOutput(QgsProcessingOutputString(self.OUT_JSON, "Détail (JSON)"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        validation_id = self.validation_id(parameters, context)
        try:
            if self.parameterAsBool(parameters, self.WAIT, context):
                summary = client.wait_until_finished(
                    validation_id,
                    timeout_s=self.parameterAsInt(parameters, self.TIMEOUT, context),
                    is_canceled_cb=feedback.isCanceled,
                )
            else:
                summary = client.get_validation(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        counts = summary.level_counts()
        errors = counts.get("ERROR", 0) + counts.get("FATAL", 0)
        warnings = counts.get("WARNING", 0)
        if not summary.issues_readable:
            errors = warnings = -1
            feedback.pushWarning(
                "Le service n'a pas transmis la liste des messages : nombre d'erreurs inconnu (-1). "
                "Consultez le rapport CSV ou les logs."
            )
            feedback.pushInfo(f"Statut : {summary.status_label}.")
        else:
            feedback.pushInfo(f"Statut : {summary.status_label} — {errors} erreur(s), {warnings} avertissement(s).")
        if not summary.is_finished:
            feedback.pushWarning("Le traitement n'est pas terminé.")

        return {
            self.OUT_STATUS: summary.status_code,
            self.OUT_FINISHED: summary.is_finished,
            self.OUT_ERROR_COUNT: float(errors),
            self.OUT_WARNING_COUNT: float(warnings),
            self.OUT_JSON: json.dumps(asdict(summary), ensure_ascii=False, indent=2),
        }
