"""Algorithme : télécharger les résultats (rapport / source / normalisé) d'une validation."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFileDestination,
)

from ...core.exceptions import GpfValidationError, ValidationPolicyError
from .base import GpfAlgorithmBase


class DownloadValidationOutputsAlgorithm(GpfAlgorithmBase):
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
            "Télécharge le rapport (CSV), le fichier source et/ou le fichier normalisé d'une validation. "
            "Le rapport et le normalisé n'existent que pour une validation SUCCESS ; la source reste "
            "disponible pendant toute la durée de rétention."
        )

    def createInstance(self):
        return DownloadValidationOutputsAlgorithm()

    def initAlgorithm(self, config=None):
        self.add_validation_id_parameter()
        self.addParameter(QgsProcessingParameterBoolean(self.DOWNLOAD_REPORT, "Télécharger le rapport (CSV)", defaultValue=True))
        self.addParameter(
            QgsProcessingParameterFileDestination(
                self.SAVE_REPORT_CSV, "Enregistrer le rapport sous", "CSV (*.csv)", optional=True
            )
        )
        self.addParameter(QgsProcessingParameterBoolean(self.DOWNLOAD_SOURCE, "Télécharger le fichier source", defaultValue=False))
        self.addParameter(
            QgsProcessingParameterFileDestination(self.SAVE_SOURCE_FILE, "Enregistrer la source sous", "ZIP (*.zip)", optional=True)
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.DOWNLOAD_NORMALIZED, "Télécharger le fichier normalisé", defaultValue=False)
        )
        self.addParameter(
            QgsProcessingParameterFileDestination(
                self.SAVE_NORMALIZED_FILE, "Enregistrer le fichier normalisé sous", "ZIP (*.zip)", optional=True
            )
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_STATUS, "Statut de la validation"))
        self.addOutput(QgsProcessingOutputString(self.OUT_REPORT_PATH, "Chemin du rapport enregistré"))
        self.addOutput(QgsProcessingOutputString(self.OUT_SOURCE_PATH, "Chemin de la source enregistrée"))
        self.addOutput(QgsProcessingOutputString(self.OUT_NORMALIZED_PATH, "Chemin du normalisé enregistré"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        validation_id = self.validation_id(parameters, context)

        want_report = self.parameterAsBool(parameters, self.DOWNLOAD_REPORT, context)
        want_source = self.parameterAsBool(parameters, self.DOWNLOAD_SOURCE, context)
        want_normalized = self.parameterAsBool(parameters, self.DOWNLOAD_NORMALIZED, context)

        report_path = source_path = normalized_path = ""

        try:
            summary = client.get_validation(validation_id)
            if (want_report or want_normalized) and not summary.is_success:
                raise ValidationPolicyError(
                    f"Statut actuel = « {summary.status_code} ». Le rapport et le fichier normalisé "
                    "n'existent que lorsque le statut est SUCCESS."
                )

            failures = []

            def save(label, parameter, download):
                path = self.parameterAsFileOutput(parameters, parameter, context)
                if not path:
                    raise QgsProcessingException(f"Chemin de destination manquant : {label}.")
                try:
                    content = download(validation_id)
                except GpfValidationError as exc:
                    failures.append(f"{label} : {exc}")
                    feedback.reportError(failures[-1])
                    return ""
                with open(path, "wb") as handle:
                    handle.write(content)
                feedback.pushInfo(f"Enregistré ({label}) : {path}")
                return path

            if want_report:
                report_path = save("rapport", self.SAVE_REPORT_CSV, client.download_results_csv)
            if want_source:
                source_path = save("source", self.SAVE_SOURCE_FILE, client.download_source_file)
            if want_normalized:
                if not summary.normalize:
                    feedback.reportError("normalize=false pour cette validation : aucun fichier normalisé disponible.")
                else:
                    normalized_path = save("normalisé", self.SAVE_NORMALIZED_FILE, client.download_normalized_file)
            if failures:
                raise ValidationPolicyError(" ; ".join(failures))

        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        return {
            self.OUT_STATUS: summary.status_code,
            self.OUT_REPORT_PATH: report_path,
            self.OUT_SOURCE_PATH: source_path,
            self.OUT_NORMALIZED_PATH: normalized_path,
            # Aussi sous le nom des paramètres : c'est lui que lit un modèle pour ses sorties.
            self.SAVE_REPORT_CSV: report_path,
            self.SAVE_SOURCE_FILE: source_path,
            self.SAVE_NORMALIZED_FILE: normalized_path,
        }
