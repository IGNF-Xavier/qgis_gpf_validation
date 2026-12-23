"""Algorithmes : téléverser une archive ou un fichier vecteur, puis valider."""

from __future__ import annotations

import os

from qgis.core import QgsProcessingException, QgsProcessingParameterFile

from ...core.export import cleanup_temp_zip, vector_file_to_zip
from ...core.files import is_archive
from .base import UploadValidateAlgorithmBase


class UploadValidateFromZip(UploadValidateAlgorithmBase):
    """Téléverse une archive déjà prête."""

    ZIP_FILE = "ZIP_FILE"

    def name(self):
        return "geopf_upload_validate_from_zip"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (archive)"

    def shortHelpString(self):
        return (
            "Téléverse une archive existante (.zip, .7z, .tar, .tar.gz) vers l'API Validation puis lance "
            "la validation. C'est la voie à suivre pour un document complet (plusieurs tables et pièces)."
        )

    def createInstance(self):
        return UploadValidateFromZip()

    def _init_source_parameter(self, config):
        self.addParameter(
            QgsProcessingParameterFile(
                self.ZIP_FILE, "Archive à valider", fileFilter="Archives (*.zip *.7z *.tar *.tar.gz)"
            )
        )

    def _resolve_zip_path(self, parameters, context, feedback):
        path = self.parameterAsFile(parameters, self.ZIP_FILE, context)
        if not path or not os.path.isfile(path):
            raise QgsProcessingException("Archive introuvable.")
        if not is_archive(path):
            raise QgsProcessingException("Format non accepté : .zip, .7z, .tar ou .tar.gz attendu.")
        return path


class UploadValidateFromVectorFile(UploadValidateAlgorithmBase):
    """Compresse un fichier vecteur (converti si besoin) puis l'envoie."""

    VECTOR_FILE = "VECTOR_FILE"

    def name(self):
        return "geopf_upload_validate_from_vectorfile"

    def displayName(self):
        return "Géoplateforme – Téléverser et valider (fichier vecteur)"

    def shortHelpString(self):
        return (
            "Convertit au format d'envoi (GML par défaut) un fichier vecteur lisible par OGR, avec toutes "
            "ses tables, puis lance la validation. Un fichier déjà au format choisi est envoyé tel quel."
        )

    def createInstance(self):
        return UploadValidateFromVectorFile()

    def _init_source_parameter(self, config):
        self.addParameter(QgsProcessingParameterFile(self.VECTOR_FILE, "Fichier vecteur (OGR)"))
        self.add_format_parameter()

    def _resolve_zip_path(self, parameters, context, feedback):
        vector_path = self.parameterAsFile(parameters, self.VECTOR_FILE, context)
        if not vector_path or not os.path.isfile(vector_path):
            raise QgsProcessingException("Fichier vecteur introuvable.")
        feedback.pushInfo(f"Préparation de « {os.path.basename(vector_path)} »…")
        return vector_file_to_zip(vector_path, self.export_format(parameters, context))

    def _cleanup(self, zip_path):
        cleanup_temp_zip(zip_path)
