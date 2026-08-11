"""Algorithme : exporter en CSV le catalogue de référentiels (schema.data.gouv.fr)."""

from __future__ import annotations

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterString,
)

from ...core.constants import SCHEMA_DATA_GOUV_CATALOG_URL, SCHEMA_TYPES
from ...core.exceptions import GpfValidationError
from ...core.referentiel_catalog import fetch_referentiels, write_csv


class FetchReferentielsCatalogAlgorithm(QgsProcessingAlgorithm):
    """Cet algorithme est volontairement indépendant de l'API Validation :

    le catalogue de référentiels est publié par schema.data.gouv.fr, pas
    par la Géoplateforme elle-même, et ne nécessite donc aucune
    authentification (`authcfg`).
    """

    OUT_CSV = "OUT_CSV"
    API_URL = "API_URL"
    FILTER_TYPE = "FILTER_TYPE"
    INCLUDE_VERSIONS = "INCLUDE_VERSIONS"
    TIMEOUT = "TIMEOUT"
    OUT_COUNT = "OUT_COUNT"

    _TYPE_OPTIONS = ("(tous)",) + SCHEMA_TYPES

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
            f"Télécharge l'index des schémas publié sur {SCHEMA_DATA_GOUV_CATALOG_URL} et "
            "produit un CSV (nom, titre, type, mandataire, url_doc, versions, statut). "
            "Seules les entrées dont le schéma courant pointe vers un fichier .json sont "
            "conservées, car l'API Validation attend un modèle JSON."
        )

    def createInstance(self):
        return FetchReferentielsCatalogAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFileDestination(self.OUT_CSV, "Fichier CSV de sortie", "referentiels.csv"))
        self.addParameter(
            QgsProcessingParameterString(self.API_URL, "URL de l'index des schémas", defaultValue=SCHEMA_DATA_GOUV_CATALOG_URL)
        )
        self.addParameter(
            QgsProcessingParameterEnum(self.FILTER_TYPE, "Filtrer par type de schéma", options=list(self._TYPE_OPTIONS), defaultValue=0)
        )
        self.addParameter(QgsProcessingParameterBoolean(self.INCLUDE_VERSIONS, "Inclure toutes les versions", defaultValue=True))
        self.addParameter(QgsProcessingParameterString(self.TIMEOUT, "Timeout (secondes)", defaultValue="30"))
        self.addOutput(QgsProcessingOutputNumber(self.OUT_COUNT, "Nombre de référentiels"))

    def processAlgorithm(self, parameters, context, feedback):
        out_csv = self.parameterAsFileOutput(parameters, self.OUT_CSV, context)
        api_url = self.parameterAsString(parameters, self.API_URL, context).strip() or SCHEMA_DATA_GOUV_CATALOG_URL
        type_idx = self.parameterAsEnum(parameters, self.FILTER_TYPE, context)
        type_filter = None if type_idx == 0 else self._TYPE_OPTIONS[type_idx]
        include_versions = self.parameterAsBool(parameters, self.INCLUDE_VERSIONS, context)
        try:
            timeout = int(self.parameterAsString(parameters, self.TIMEOUT, context))
        except ValueError:
            timeout = 30

        feedback.pushInfo(f"Téléchargement de l'index : {api_url}")
        try:
            referentiels = fetch_referentiels(url=api_url, type_filter=type_filter, include_all_versions=include_versions, timeout=timeout)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc

        count = write_csv(out_csv, referentiels)
        feedback.pushInfo(f"{count} référentiel(s) écrit(s) dans {out_csv}")
        return {self.OUT_CSV: out_csv, self.OUT_COUNT: float(count)}
