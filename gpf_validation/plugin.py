"""Point d'entrée du plugin QGIS : cycle de vie (initGui/unload) et actions.

Le chargement du sous-module `gui` (widgets PyQt) est différé jusqu'au
premier clic sur l'action, pour ne pas alourdir le démarrage de QGIS.
"""

from __future__ import annotations

import os

from qgis.core import QgsApplication
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .processing_provider.provider import GpfValidationProvider

MENU_NAME = "&Géoplateforme"


class GpfValidationPlugin:
    def __init__(self, iface):
        self.iface = iface
        self._provider = None
        self._action = None
        self._dialog = None

    # ------------------------------------------------------------------
    # Cycle de vie QGIS
    # ------------------------------------------------------------------
    def initGui(self) -> None:
        self._provider = GpfValidationProvider()
        QgsApplication.processingRegistry().addProvider(self._provider)

        icon_path = os.path.join(os.path.dirname(__file__), "resources", "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        self._action = QAction(icon, "Géoplateforme – Validation", self.iface.mainWindow())
        self._action.setWhatsThis("Ouvre le panneau de validation de la Géoplateforme")
        self._action.triggered.connect(self._show_dialog)

        self.iface.addPluginToMenu(MENU_NAME, self._action)
        self.iface.addToolBarIcon(self._action)

    def unload(self) -> None:
        if self._action is not None:
            self.iface.removePluginMenu(MENU_NAME, self._action)
            self.iface.removeToolBarIcon(self._action)
            self._action = None

        if self._provider is not None:
            QgsApplication.processingRegistry().removeProvider(self._provider)
            self._provider = None

        if self._dialog is not None:
            self._dialog.close()
            self._dialog = None

    # ------------------------------------------------------------------
    def _show_dialog(self) -> None:
        from .gui.main_dialog import GpfValidationDialog

        if self._dialog is None:
            self._dialog = GpfValidationDialog(self.iface)
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()
