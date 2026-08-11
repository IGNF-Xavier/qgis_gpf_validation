"""Algorithme : télécharger le journal (logs) d'une validation, quel que soit son statut."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterString,
)

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class DownloadValidationLogsAlgorithm(GpfAlgorithmBase):
    VALIDATION_ID = "VALIDATION_ID"
    SAVE_LOGS_FILE = "SAVE_LOGS_FILE"
    OUT_LOGS_PATH = "OUT_LOGS_PATH"
    OUT_LINE_COUNT = "OUT_LINE_COUNT"

    def name(self):
        return "geopf_download_validation_logs"

    def displayName(self):
        return "Géoplateforme – Télécharger les logs d'une validation"

    def shortHelpString(self):
        return (
            "Télécharge (paginé) le journal d'exécution d'une validation. Disponible quel "
            "que soit le statut, contrairement aux résultats (CSV/source/normalisé)."
        )

    def createInstance(self):
        return DownloadValidationLogsAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(self.VALIDATION_ID, "validationID"))
        self.addParameter(QgsProcessingParameterFileDestination(self.SAVE_LOGS_FILE, "Enregistrer les logs sous", "logs.txt"))
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_LOGS_PATH, "Chemin du fichier de logs"))
        self.addOutput(QgsProcessingOutputNumber(self.OUT_LINE_COUNT, "Nombre de lignes"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        validation_id = self.parameterAsString(parameters, self.VALIDATION_ID, context).strip()
        if not validation_id:
            raise QgsProcessingException("validationID manquant.")
        out_path = self.parameterAsFileOutput(parameters, self.SAVE_LOGS_FILE, context)

        try:
            lines = client.download_logs(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
        feedback.pushInfo(f"{len(lines)} ligne(s) de log enregistrée(s) : {out_path}")

        return {self.OUT_LOGS_PATH: out_path, self.OUT_LINE_COUNT: float(len(lines))}
