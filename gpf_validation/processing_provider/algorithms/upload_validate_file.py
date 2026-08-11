"""Algorithmes : téléverser une archive ZIP ou un fichier vecteur, puis valider."""

from __future__ import annotations

import os

from qgis.core import QgsProcessingException, QgsProcessingParameterFile

from ...core.export import cleanup_temp_zip, vector_file_to_gpkg_zip
from .base import UploadValidateAlgorithmBase


class UploadValidateFromZip(UploadValidateAlgorithmBase):
    """Téléverse un ZIP déjà prêt (contenant un GeoPackage ou un shapefile)."""

    ZIP_FILE = "ZIP_FILE"

    def name(self):
        return "geopf_upload_validate_from_zip"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (archive ZIP)"

    def shortHelpString(self):
        return "Téléverse une archive ZIP existante vers l'API Validation puis lance la validation."

    def createInstance(self):
        return UploadValidateFromZip()

    def _init_source_parameter(self, config):
        self.addParameter(QgsProcessingParameterFile(self.ZIP_FILE, "Archive ZIP à valider", extension="zip"))

    def _resolve_zip_path(self, parameters, context, feedback):
        zip_path = self.parameterAsFile(parameters, self.ZIP_FILE, context)
        if not zip_path or not os.path.exists(zip_path):
            raise QgsProcessingException("Archive ZIP introuvable.")
        return zip_path

    def _cleanup(self, zip_path):
        # Fichier fourni directement par l'utilisateur : on ne le supprime jamais.
        pass


class UploadValidateFromVectorFile(UploadValidateAlgorithmBase):
    """Convertit un fichier vecteur OGR (shapefile, GeoJSON...) en GeoPackage puis l'envoie."""

    VECTOR_FILE = "VECTOR_FILE"

    def name(self):
        return "geopf_upload_validate_from_vectorfile"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (fichier vecteur)"

    def shortHelpString(self):
        return (
            "Convertit un fichier vecteur lisible par OGR (shapefile, GeoJSON...) en "
            "GeoPackage, le téléverse, puis lance la validation."
        )

    def createInstance(self):
        return UploadValidateFromVectorFile()

    def _init_source_parameter(self, config):
        self.addParameter(QgsProcessingParameterFile(self.VECTOR_FILE, "Fichier vecteur (OGR)"))

    def _resolve_zip_path(self, parameters, context, feedback):
        vector_path = self.parameterAsFile(parameters, self.VECTOR_FILE, context)
        if not vector_path or not os.path.exists(vector_path):
            raise QgsProcessingException("Fichier vecteur introuvable.")
        feedback.pushInfo(f"Conversion de « {os.path.basename(vector_path)} » en GeoPackage…")
        return vector_file_to_gpkg_zip(vector_path)

    def _cleanup(self, zip_path):
        cleanup_temp_zip(zip_path)
