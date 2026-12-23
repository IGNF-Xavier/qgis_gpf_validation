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

from osgeo import gdal
from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer

from .constants import DEFAULT_EXPORT_FORMAT, EXPORT_FORMATS
from .exceptions import GpfValidationError
from .files import is_archive, safe_stem

_TMP_PREFIX = "gpf_validation_"


#: Fichiers accompagnant un jeu de données d'un format donné.
_COMPANIONS = {
    ".gml": (".gml", ".xsd", ".gfs"),
    ".gpkg": (".gpkg",),
    ".shp": (".shp", ".shx", ".dbf", ".prj", ".cpg", ".qix"),
}


def _zip_files(paths: list, stem: str) -> str:
    """Archive `stem.zip` créée dans un dossier temporaire à nettoyer."""
    zip_path = os.path.join(tempfile.mkdtemp(prefix=_TMP_PREFIX), f"{stem}.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, arcname=os.path.basename(path))
    return zip_path


def _files_in(directory: str) -> list:
    return sorted(os.path.join(directory, name) for name in os.listdir(directory))


def layer_to_zip(layer: QgsVectorLayer, export_format: str = DEFAULT_EXPORT_FORMAT) -> str:
    """Exporte une couche vecteur puis la compresse.

    La table et l'archive portent le nom de la couche : le validateur
    reconnaît les tables d'après leur nom. Retourne le chemin de l'archive
    (voir `cleanup_temp_zip`).
    """
    if layer is None or not layer.isValid():
        raise GpfValidationError("Couche invalide ou introuvable.")

    driver, extension = EXPORT_FORMATS[export_format]
    stem = safe_stem(layer.name())
    with tempfile.TemporaryDirectory(prefix=_TMP_PREFIX) as work_dir:
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = driver
        options.fileEncoding = "UTF-8"
        options.layerName = stem
        # La clé technique « fid » d'un GeoPackage n'est pas un attribut métier.
        keys = set(layer.dataProvider().pkAttributeIndexes())
        names = layer.fields().names()
        technical = {i for i in keys if names[i].lower() == "fid"}
        if technical and driver != "GPKG":
            options.attributes = [i for i in range(len(names)) if i not in technical]
            if not options.attributes:
                options.skipAttributeCreation = True

        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, os.path.join(work_dir, stem + extension), QgsProject.instance().transformContext(), options
        )
        if result[0] != QgsVectorFileWriter.WriterError.NoError:
            raise GpfValidationError(f"Échec de l'export {export_format} : {result[1]}")
        return _zip_files(_files_in(work_dir), stem)


def vector_file_to_zip(path: str, export_format: str = DEFAULT_EXPORT_FORMAT) -> str:
    """Compresse un fichier vecteur, converti si besoin, avec toutes ses tables.

    Un fichier déjà au format demandé est envoyé tel quel.
    """
    driver, extension = EXPORT_FORMATS[export_format]
    base, source_extension = os.path.splitext(path)
    stem = safe_stem(os.path.basename(base))
    if source_extension.lower() == extension:
        directory, name = os.path.split(os.path.abspath(base))
        wanted = {(name + suffix).lower() for suffix in _COMPANIONS[extension]}
        return _zip_files([p for p in _files_in(directory) if os.path.basename(p).lower() in wanted], stem)

    with tempfile.TemporaryDirectory(prefix=_TMP_PREFIX) as work_dir:
        # Le pilote Shapefile écrit un fichier par table dans un dossier.
        target = work_dir if driver == "ESRI Shapefile" else os.path.join(work_dir, stem + extension)
        if gdal.VectorTranslate(target, path, format=driver) is None:
            raise GpfValidationError(f"Conversion en {export_format} impossible : {path}")
        return _zip_files(_files_in(work_dir), stem)


def prepare_archive(path: str, export_format: str = DEFAULT_EXPORT_FORMAT) -> str:
    """Archive prête à l'envoi : le fichier lui-même s'il en est déjà une."""
    if not os.path.isfile(path):
        raise GpfValidationError(f"Fichier introuvable : {path}")
    return path if is_archive(path) else vector_file_to_zip(path, export_format)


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
