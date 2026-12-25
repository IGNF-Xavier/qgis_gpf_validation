"""Algorithme : télécharger le journal (logs) d'une validation, quel que soit son statut."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterFileDestination,
)

from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class DownloadValidationLogsAlgorithm(GpfAlgorithmBase):
    SAVE_LOGS_FILE = "SAVE_LOGS_FILE"
    OUT_LOGS_PATH = "OUT_LOGS_PATH"
    OUT_LINE_COUNT = "OUT_LINE_COUNT"

    def name(self):
        return "geopf_download_validation_logs"

    def displayName(self):
        return "Géoplateforme – Télécharger les logs d'une validation"

    def shortHelpString(self):
        return (
            "Télécharge le journal d'exécution d'une validation terminée, que le traitement ait réussi "
            "ou échoué (l'API le refuse tant qu'il est en cours)."
        )

    def createInstance(self):
        return DownloadValidationLogsAlgorithm()

    def initAlgorithm(self, config=None):
        self.add_validation_id_parameter()
        self.addParameter(QgsProcessingParameterFileDestination(self.SAVE_LOGS_FILE, "Enregistrer les logs sous", "Texte (*.txt)"))
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_LOGS_PATH, "Chemin du fichier de logs"))
        self.addOutput(QgsProcessingOutputNumber(self.OUT_LINE_COUNT, "Nombre de lignes"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        validation_id = self.validation_id(parameters, context)
        out_path = self.parameterAsFileOutput(parameters, self.SAVE_LOGS_FILE, context)

        try:
            lines = client.download_logs(validation_id)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
        feedback.pushInfo(f"{len(lines)} ligne(s) de log enregistrée(s) : {out_path}")

        return {self.OUT_LOGS_PATH: out_path, self.SAVE_LOGS_FILE: out_path, self.OUT_LINE_COUNT: float(len(lines))}
