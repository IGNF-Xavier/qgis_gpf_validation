"""Provider Processing du plugin gpf_validation.

À la différence de la version précédente — qui scannait dynamiquement le
paquet `algorithms` avec `pkgutil.walk_packages` et avalait silencieusement
(juste un `print`) toute erreur d'import — les algorithmes sont ici
enregistrés explicitement. Un algorithme cassé fait donc échouer le
chargement de façon visible dans le panneau « Journal » de QGIS, et
l'ordre d'apparition dans la boîte à outils Processing est maîtrisé.
"""

from __future__ import annotations

import glob
import os

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsMessageLog,
    QgsProcessingModelAlgorithm,
    QgsProcessingProvider,
)
from qgis.PyQt.QtGui import QIcon

from .algorithms.abort_validation import AbortValidationAlgorithm
from .algorithms.delete_validation import DeleteValidationDataAlgorithm
from .algorithms.download_logs import DownloadValidationLogsAlgorithm
from .algorithms.download_outputs import DownloadValidationOutputsAlgorithm
from .algorithms.fetch_referentiels_catalog import FetchReferentielsCatalogAlgorithm
from .algorithms.get_validation import GetValidationAlgorithm
from .algorithms.list_validations import ListValidationsAlgorithm
from .algorithms.upload_validate_file import UploadValidateFromVectorFile, UploadValidateFromZip
from .algorithms.upload_validate_layer import UploadValidateFromLayer

PROVIDER_ID = "gpf_validation"
PROVIDER_NAME = "Géoplateforme – Validation"
MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")

_ALGORITHM_CLASSES = (
    UploadValidateFromLayer,
    UploadValidateFromZip,
    UploadValidateFromVectorFile,
    ListValidationsAlgorithm,
    GetValidationAlgorithm,
    DownloadValidationOutputsAlgorithm,
    DownloadValidationLogsAlgorithm,
    AbortValidationAlgorithm,
    DeleteValidationDataAlgorithm,
    FetchReferentielsCatalogAlgorithm,
)


class GpfValidationProvider(QgsProcessingProvider):
    def id(self):  # noqa: A003 - imposé par l'API QGIS
        return PROVIDER_ID

    def name(self):
        return PROVIDER_NAME

    def longName(self):
        return PROVIDER_NAME

    def icon(self):
        icon_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "icon.png")
        if os.path.exists(icon_path):
            return QIcon(icon_path)
        return super().icon()

    def load(self):
        QgsApplication.processingRegistry().providerAdded.connect(self._on_provider_added)
        return super().load()

    def unload(self):
        QgsApplication.processingRegistry().providerAdded.disconnect(self._on_provider_added)
        super().unload()

    def _on_provider_added(self, provider_id: str) -> None:
        # Les modèles utilisent les algorithmes ci-dessus, qui n'existent pour eux qu'une fois le
        # fournisseur enregistré : on les charge à ce moment-là.
        if provider_id == PROVIDER_ID:
            self.refreshAlgorithms()

    def loadAlgorithms(self):
        for algorithm_class in _ALGORITHM_CLASSES:
            self.addAlgorithm(algorithm_class())
        if QgsApplication.processingRegistry().providerById(PROVIDER_ID) is None:
            return
        for path in sorted(glob.glob(os.path.join(MODELS_DIR, "*.model3"))):
            model = QgsProcessingModelAlgorithm()
            if model.fromFile(path):
                self.addAlgorithm(model)
            else:
                QgsMessageLog.logMessage(f"Modèle illisible : {path}", PROVIDER_NAME, Qgis.MessageLevel.Warning)
