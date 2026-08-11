"""Conversion de couches / fichiers vecteur en archive ZIP prête à l'envoi.

L'API Validation attend une archive contenant un GeoPackage. Ce module
isole les seules parties du plugin qui dépendent de `QgsVectorFileWriter`,
afin que le reste de la logique (core.api_client, core.urls...) reste
testable sans QGIS.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import zipfile

from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer

from .exceptions import GpfValidationError

_TMP_PREFIX = "gpf_validation_"


def _zip_single_file(file_path: str, zip_path: str) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(file_path, arcname=os.path.basename(file_path))


def layer_to_gpkg_zip(layer: QgsVectorLayer) -> str:
    """Exporte une couche vecteur en GeoPackage puis la compresse.

    Retourne le chemin de l'archive créée dans un dossier temporaire
    (à nettoyer ensuite avec `cleanup_temp_zip`).
    """
    if layer is None or not layer.isValid():
        raise GpfValidationError("Couche invalide ou introuvable.")

    tmp_dir = tempfile.mkdtemp(prefix=_TMP_PREFIX)
    gpkg_path = os.path.join(tmp_dir, "dataset.gpkg")

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.fileEncoding = "UTF-8"

    result, error_message = QgsVectorFileWriter.writeAsVectorFormatV2(
        layer, gpkg_path, QgsProject.instance().transformContext(), options
    )
    if result != QgsVectorFileWriter.NoError:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise GpfValidationError(f"Échec de l'export GeoPackage : {error_message}")

    zip_path = os.path.join(tmp_dir, "dataset.zip")
    _zip_single_file(gpkg_path, zip_path)
    return zip_path


def vector_file_to_gpkg_zip(path: str) -> str:
    """Charge un fichier vecteur via OGR puis délègue à `layer_to_gpkg_zip`."""
    layer = QgsVectorLayer(path, "source", "ogr")
    if not layer.isValid():
        raise GpfValidationError(f"Fichier vecteur invalide : {path}")
    return layer_to_gpkg_zip(layer)


def cleanup_temp_zip(zip_path: str) -> None:
    """Supprime le dossier temporaire produit par les fonctions ci-dessus.

    Ne touche jamais à un chemin fourni directement par l'utilisateur
    (reconnu au préfixe `gpf_validation_` du dossier parent).
    """
    if not zip_path:
        return
    tmp_dir = os.path.dirname(zip_path)
    if tmp_dir and os.path.basename(tmp_dir).startswith(_TMP_PREFIX):
        shutil.rmtree(tmp_dir, ignore_errors=True)
