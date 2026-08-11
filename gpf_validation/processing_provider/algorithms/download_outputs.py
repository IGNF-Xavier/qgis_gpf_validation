"""Algorithme : télécharger les résultats (rapport / source / normalisé) d'une validation."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterString,
)

from ...core.exceptions import GpfValidationError, ValidationPolicyError
from .base import GpfAlgorithmBase


class DownloadValidationOutputsAlgorithm(GpfAlgorithmBase):
    VALIDATION_ID = "VALIDATION_ID"
    DOWNLOAD_REPORT = "DOWNLOAD_REPORT"
    SAVE_REPORT_CSV = "SAVE_REPORT_CSV"
    DOWNLOAD_SOURCE = "DOWNLOAD_SOURCE"
    SAVE_SOURCE_FILE = "SAVE_SOURCE_FILE"
    DOWNLOAD_NORMALIZED = "DOWNLOAD_NORMALIZED"
    SAVE_NORMALIZED_FILE = "SAVE_NORMALIZED_FILE"

    OUT_STATUS = "OUT_STATUS"
    OUT_REPORT_PATH = "OUT_REPORT_PATH"
    OUT_SOURCE_PATH = "OUT_SOURCE_PATH"
    OUT_NORMALIZED_PATH = "OUT_NORMALIZED_PATH"

    def name(self):
        return "geopf_download_validation_outputs"

    def displayName(self):
        return "Géoplateforme – Télécharger les résultats d'une validation"

    def shortHelpString(self):
        return (
            "Télécharge le rapport (CSV), le fichier source et/ou le fichier normalisé d'une "
            "validation. Politique de l'API respectée strictement : ces téléchargements ne "
            "sont autorisés que lorsque le statut de la validation est SUCCESS."
        )

    def createInstance(self):
        return DownloadValidationOutputsAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(self.VALIDATION_ID, "validationID"))
        self.addParameter(QgsProcessingParameterBoolean(self.DOWNLOAD_REPORT, "Télécharger le rapport (CSV)", defaultValue=True))
        self.addParameter(
            QgsProcessingParameterFileDestination(self.SAVE_REPORT_CSV, "Enregistrer le rapport sous", "results.csv", optional=True)
        )
        self.addParameter(QgsProcessingParameterBoolean(self.DOWNLOAD_SOURCE, "Télécharger le fichier source", defaultValue=False))
        self.addParameter(
            QgsProcessingParameterFileDestination(self.SAVE_SOURCE_FILE, "Enregistrer la source sous", "source.zip", optional=True)
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.DOWNLOAD_NORMALIZED, "Télécharger le fichier normalisé", defaultValue=False)
        )
        self.addParameter(
            QgsProcessingParameterFileDestination(
                self.SAVE_NORMALIZED_FILE, "Enregistrer le fichier normalisé sous", "normalized.zip", optional=True
            )
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_STATUS, "Statut de la validation"))
        self.addOutput(QgsProcessingOutputString(self.OUT_REPORT_PATH, "Chemin du rapport enregistré"))
        self.addOutput(QgsProcessingOutputString(self.OUT_SOURCE_PATH, "Chemin de la source enregistrée"))
        self.addOutput(QgsProcessingOutputString(self.OUT_NORMALIZED_PATH, "Chemin du normalisé enregistré"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        validation_id = self.parameterAsString(parameters, self.VALIDATION_ID, context).strip()
        if not validation_id:
            raise QgsProcessingException("validationID manquant.")

        want_report = self.parameterAsBool(parameters, self.DOWNLOAD_REPORT, context)
        want_source = self.parameterAsBool(parameters, self.DOWNLOAD_SOURCE, context)
        want_normalized = self.parameterAsBool(parameters, self.DOWNLOAD_NORMALIZED, context)

        report_path = source_path = normalized_path = ""

        try:
            summary = client.get_validation(validation_id)
            if (want_report or want_source or want_normalized) and not summary.is_success:
                raise ValidationPolicyError(
                    f"Statut actuel = « {summary.status} ». Le téléchargement des résultats "
                    "n'est autorisé que lorsque le statut est SUCCESS."
                )

            if want_report:
                report_path = self.parameterAsFileOutput(parameters, self.SAVE_REPORT_CSV, context)
                if not report_path:
                    raise QgsProcessingException("Chemin de destination du rapport manquant.")
                with open(report_path, "wb") as handle:
                    handle.write(client.download_results_csv(validation_id))
                feedback.pushInfo(f"Rapport enregistré : {report_path}")

            if want_source:
                source_path = self.parameterAsFileOutput(parameters, self.SAVE_SOURCE_FILE, context)
                if not source_path:
                    raise QgsProcessingException("Chemin de destination de la source manquant.")
                with open(source_path, "wb") as handle:
                    handle.write(client.download_source_file(validation_id).body)
                feedback.pushInfo(f"Source enregistrée : {source_path}")

            if want_normalized:
                if not summary.normalize:
                    feedback.reportError("normalize=false pour cette validation : aucun fichier normalisé disponible.")
                else:
                    normalized_path = self.parameterAsFileOutput(parameters, self.SAVE_NORMALIZED_FILE, context)
                    if not normalized_path:
                        raise QgsProcessingException("Chemin de destination du normalisé manquant.")
                    with open(normalized_path, "wb") as handle:
                        handle.write(client.download_normalized_file(validation_id).body)
                    feedback.pushInfo(f"Fichier normalisé enregistré : {normalized_path}")

        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        return {
            self.OUT_STATUS: summary.status,
            self.OUT_REPORT_PATH: report_path,
            self.OUT_SOURCE_PATH: source_path,
            self.OUT_NORMALIZED_PATH: normalized_path,
        }
