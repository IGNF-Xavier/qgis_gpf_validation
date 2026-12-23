"""Préparation de l'archive à envoyer à partir d'une couche ou d'un fichier.

L'API Validation attend une archive. Ce module isole les seules parties du
plugin qui dépendent de `QgsVectorFileWriter`, afin que le reste de la
logique (core.api_client, core.urls...) reste testable sans QGIS.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import zipfile

from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer

from .exceptions import GpfValidationError
from .files import is_archive, safe_stem

_TMP_PREFIX = "gpf_validation_"


def _zip_single_file(file_path: str, zip_path: str) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(file_path, arcname=os.path.basename(file_path))


def layer_to_gpkg_zip(layer: QgsVectorLayer) -> str:
    """Exporte une couche vecteur en GeoPackage puis la compresse.

    La table et l'archive portent le nom de la couche : le validateur
    reconnaît les tables d'après leur nom. Retourne le chemin de l'archive,
    créée dans un dossier temporaire (voir `cleanup_temp_zip`).
    """
    if layer is None or not layer.isValid():
        raise GpfValidationError("Couche invalide ou introuvable.")

    stem = safe_stem(layer.name())
    tmp_dir = tempfile.mkdtemp(prefix=_TMP_PREFIX)
    gpkg_path = os.path.join(tmp_dir, f"{stem}.gpkg")

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.fileEncoding = "UTF-8"
    options.layerName = stem

    result = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, gpkg_path, QgsProject.instance().transformContext(), options
    )
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise GpfValidationError(f"Échec de l'export GeoPackage : {result[1]}")

    zip_path = os.path.join(tmp_dir, f"{stem}.zip")
    _zip_single_file(gpkg_path, zip_path)
    return zip_path


def vector_file_to_gpkg_zip(path: str) -> str:
    """Compresse un fichier vecteur.

    Un GeoPackage est envoyé tel quel, avec toutes ses tables. Les autres
    formats sont convertis en GeoPackage.
    """
    if path.lower().endswith(".gpkg"):
        tmp_dir = tempfile.mkdtemp(prefix=_TMP_PREFIX)
        zip_path = os.path.join(tmp_dir, f"{safe_stem(os.path.splitext(os.path.basename(path))[0])}.zip")
        _zip_single_file(path, zip_path)
        return zip_path

    layer = QgsVectorLayer(path, os.path.splitext(os.path.basename(path))[0], "ogr")
    if not layer.isValid():
        raise GpfValidationError(f"Fichier vecteur invalide : {path}")
    return layer_to_gpkg_zip(layer)


def prepare_archive(path: str) -> str:
    """Archive prête à l'envoi : le fichier lui-même s'il en est déjà une."""
    if not os.path.isfile(path):
        raise GpfValidationError(f"Fichier introuvable : {path}")
    return path if is_archive(path) else vector_file_to_gpkg_zip(path)


def cleanup_temp_zip(zip_path: str) -> None:
    """Supprime le dossier temporaire produit par les fonctions ci-dessus.

    Ne touche jamais à un chemin fourni directement par l'utilisateur
    (reconnu au préfixe `gpf_validation_` du dossier parent, lui-même placé
    dans le dossier temporaire du système).
    """
    if not zip_path:
        return
    tmp_dir = os.path.dirname(os.path.abspath(zip_path))
    in_temp = os.path.normcase(os.path.dirname(tmp_dir)) == os.path.normcase(os.path.abspath(tempfile.gettempdir()))
    if in_temp and os.path.basename(tmp_dir).startswith(_TMP_PREFIX):
        shutil.rmtree(tmp_dir, ignore_errors=True)
