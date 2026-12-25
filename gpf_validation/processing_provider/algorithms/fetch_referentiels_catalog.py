"""Algorithme : exporter en CSV le catalogue des modèles de validation."""

from __future__ import annotations

import json

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterString,
)

from ...core.exceptions import GpfValidationError
from ...core.referentiel_catalog import builtin_referentiels, fetch_gpu_model_names, write_csv


class FetchReferentielsCatalogAlgorithm(QgsProcessingAlgorithm):
    """Indépendant de l'API Validation : aucune authentification nécessaire."""

    OUT_CSV = "OUT_CSV"
    FAMILY = "FAMILY"
    REFRESH = "REFRESH"
    OUT_COUNT = "OUT_COUNT"
    OUT_GPU_NAMES = "OUT_GPU_NAMES"

    def group(self):
        return "Géoplateforme – Outils"

    def groupId(self):
        return "geopf_tools"

    def name(self):
        return "geopf_fetch_referentiels_catalog"

    def displayName(self):
        return "Géoplateforme – Exporter le catalogue de référentiels (CSV)"

    def shortHelpString(self):
        return (
            "Produit un CSV (nom, titre, famille, source, plugins, url_doc) des modèles de validation "
            "publiés par IGNF. La liste embarquée dans le plugin est utilisée, sauf si vous demandez "
            "de l'actualiser depuis GitHub."
        )

    def createInstance(self):
        return FetchReferentielsCatalogAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterFileDestination(self.OUT_CSV, "Fichier CSV de sortie", "CSV (*.csv)")
        )
        self.addParameter(
            QgsProcessingParameterString(self.FAMILY, "Famille (PLU, SUP, PCRS... ; vide : toutes)", optional=True)
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.REFRESH, "Actualiser la liste depuis GitHub", defaultValue=False)
        )
        self.addOutput(QgsProcessingOutputNumber(self.OUT_COUNT, "Nombre de référentiels"))
        self.addOutput(
            QgsProcessingOutputString(self.OUT_GPU_NAMES, "Modèles d'urbanisme actualisés (JSON)")
        )

    def processAlgorithm(self, parameters, context, feedback):
        out_csv = self.parameterAsFileOutput(parameters, self.OUT_CSV, context)
        family = self.parameterAsString(parameters, self.FAMILY, context).strip().lower()
        try:
            names = fetch_gpu_model_names() if self.parameterAsBool(parameters, self.REFRESH, context) else None
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        referentiels = [r for r in builtin_referentiels(names) if not family or r.famille.lower() == family]
        count = write_csv(out_csv, referentiels)
        feedback.pushInfo(f"{count} référentiel(s) écrit(s) dans {out_csv}")
        return {self.OUT_CSV: out_csv, self.OUT_COUNT: float(count), self.OUT_GPU_NAMES: json.dumps(names or [])}
