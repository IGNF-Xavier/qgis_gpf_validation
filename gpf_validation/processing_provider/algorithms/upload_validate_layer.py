"""Algorithme : téléverser une couche vecteur du projet puis la valider."""

from __future__ import annotations

from qgis.core import QgsProcessingParameterVectorLayer

from ...core.export import cleanup_temp_zip, layer_to_gpkg_zip
from .base import UploadValidateAlgorithmBase


class UploadValidateFromLayer(UploadValidateAlgorithmBase):
    LAYER = "LAYER"

    def name(self):
        return "geopf_upload_validate_from_layer"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (couche du projet)"

    def shortHelpString(self):
        return (
            "Exporte une couche vecteur du projet QGIS au format GeoPackage, "
            "la téléverse vers l'API Validation, puis lance la validation."
        )

    def createInstance(self):
        return UploadValidateFromLayer()

    def _init_source_parameter(self, config):
        self.addParameter(QgsProcessingParameterVectorLayer(self.LAYER, "Couche vecteur du projet"))

    def _resolve_zip_path(self, parameters, context, feedback):
        layer = self.parameterAsVectorLayer(parameters, self.LAYER, context)
        feedback.pushInfo(f"Export de la couche « {layer.name() if layer else '?'} » en GeoPackage…")
        return layer_to_gpkg_zip(layer)

    def _cleanup(self, zip_path):
        cleanup_temp_zip(zip_path)
