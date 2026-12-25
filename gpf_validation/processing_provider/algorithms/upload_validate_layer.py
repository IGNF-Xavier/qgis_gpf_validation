"""Algorithme : téléverser une couche vecteur du projet puis la valider."""

from __future__ import annotations

from qgis.core import QgsProcessingException, QgsProcessingParameterVectorLayer

from ...core.exceptions import GpfValidationError
from ...core.export import cleanup_temp_zip, layer_to_zip
from .base import UploadValidateAlgorithmBase


class UploadValidateFromLayer(UploadValidateAlgorithmBase):
    LAYER = "LAYER"
    _zip = ""

    def name(self):
        return "geopf_upload_validate_from_layer"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (couche du projet)"

    def shortHelpString(self):
        return (
            "Exporte une couche vecteur du projet (GML par défaut ; la table porte le nom de la couche), "
            "la téléverse vers l'API Validation puis lance la validation. La couche est envoyée dans "
            "son système de coordonnées d'origine : le paramètre SRS doit lui correspondre."
        )

    def createInstance(self):
        return UploadValidateFromLayer()

    def _init_source_parameter(self, config):
        self.addParameter(QgsProcessingParameterVectorLayer(self.LAYER, "Couche vecteur du projet"))
        self.add_format_parameter()

    def prepareAlgorithm(self, parameters, context, feedback):
        # L'export lit une couche du projet : il se fait ici, sur le thread principal de QGIS,
        # et non dans `processAlgorithm` qui peut s'exécuter en arrière-plan.
        layer = self.parameterAsVectorLayer(parameters, self.LAYER, context)
        export_format = self.export_format(parameters, context)
        if layer is not None:
            feedback.pushInfo(f"Export de la couche « {layer.name()} » en {export_format}…")
            srs = self.parameterAsString(parameters, self.SRS, context).strip().upper()
            if layer.crs().authid().upper() != srs:
                feedback.pushWarning(f"La couche est en {layer.crs().authid()} mais le SRS annoncé est {srs}.")
        try:
            self._zip = layer_to_zip(layer, export_format)
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc
        return True

    def _resolve_zip_path(self, parameters, context, feedback):
        return self._zip

    def _cleanup(self, zip_path):
        cleanup_temp_zip(zip_path or self._zip)
