"""Algorithme : lister les validations existantes, avec filtres et export CSV."""

from __future__ import annotations

import csv
import json

from qgis.core import (
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
)

from ...core.constants import VALIDATION_STATUSES
from ...core.exceptions import GpfValidationError
from .base import GpfAlgorithmBase


class ListValidationsAlgorithm(GpfAlgorithmBase):
    FILTER_STATUS = "FILTER_STATUS"
    FILTER_DATASET_NAME = "FILTER_DATASET_NAME"
    PAGE = "PAGE"
    LIMIT = "LIMIT"
    INCLUDE_DETAILS = "INCLUDE_DETAILS"
    EXPORT_CSV = "EXPORT_CSV"
    OUT_LIST_JSON = "OUT_LIST_JSON"

    _STATUS_OPTIONS = ("(tous)",) + VALIDATION_STATUSES

    def name(self):
        return "geopf_list_validations"

    def displayName(self):
        return "Géoplateforme – Lister les validations"

    def shortHelpString(self):
        return (
            "Liste les validations existantes avec filtres (statut, nom de jeu de données) "
            "et export CSV optionnel. Cocher « Inclure les détails » ajoute une requête par "
            "validation (modèle, srs, normalize, encoding...)."
        )

    def createInstance(self):
        return ListValidationsAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterEnum(self.FILTER_STATUS, "Filtrer par statut", options=list(self._STATUS_OPTIONS), defaultValue=0)
        )
        self.addParameter(
            QgsProcessingParameterString(self.FILTER_DATASET_NAME, "Filtrer par nom de jeu de données", optional=True)
        )
        self.addParameter(
            QgsProcessingParameterNumber(self.PAGE, "Page", QgsProcessingParameterNumber.Integer, defaultValue=1, minValue=1)
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.LIMIT, "Limite (1 à 100)", QgsProcessingParameterNumber.Integer, defaultValue=50, minValue=1, maxValue=100
            )
        )
        self.addParameter(QgsProcessingParameterBoolean(self.INCLUDE_DETAILS, "Inclure les détails", defaultValue=False))
        self.addParameter(
            QgsProcessingParameterFileDestination(self.EXPORT_CSV, "Exporter en CSV (optionnel)", "validations.csv", optional=True)
        )
        self.add_auth_config_parameter()
        self.addOutput(QgsProcessingOutputString(self.OUT_LIST_JSON, "Résultat (JSON)"))

    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        status_idx = self.parameterAsEnum(parameters, self.FILTER_STATUS, context)
        status = None if status_idx == 0 else self._STATUS_OPTIONS[status_idx]

        try:
            summaries = client.list_validations(
                page=self.parameterAsInt(parameters, self.PAGE, context),
                limit=self.parameterAsInt(parameters, self.LIMIT, context),
                dataset_name=self.parameterAsString(parameters, self.FILTER_DATASET_NAME, context).strip() or None,
                status=status,
                with_details=self.parameterAsBool(parameters, self.INCLUDE_DETAILS, context),
            )
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        feedback.pushInfo(f"{len(summaries)} validation(s) trouvée(s).")

        csv_path = self.parameterAsFileOutput(parameters, self.EXPORT_CSV, context)
        if csv_path:
            with open(csv_path, "w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(
                    ["validationID", "status", "dataset_name", "created", "model", "srs", "normalize", "max-errors", "plugins", "encoding"]
                )
                for summary in summaries:
                    plugins = ",".join(summary.plugins) if isinstance(summary.plugins, list) else (summary.plugins or "")
                    writer.writerow(
                        [
                            summary.validation_id,
                            summary.status,
                            summary.dataset_name,
                            summary.created,
                            summary.model or "",
                            summary.srs or "",
                            summary.normalize,
                            summary.max_errors if summary.max_errors is not None else "",
                            plugins,
                            summary.encoding or "",
                        ]
                    )
            feedback.pushInfo(f"CSV exporté : {csv_path}")

        payload = [
            {
                "validationID": summary.validation_id,
                "status": summary.status,
                "dataset_name": summary.dataset_name,
                "created": summary.created,
                "model": summary.model,
                "srs": summary.srs,
                "normalize": summary.normalize,
                "max-errors": summary.max_errors,
                "plugins": summary.plugins,
                "encoding": summary.encoding,
                "message": summary.message,
            }
            for summary in summaries
        ]

        return {self.OUT_LIST_JSON: json.dumps(payload, ensure_ascii=False, indent=2)}
