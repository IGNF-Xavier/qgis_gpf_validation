"""Fenêtre principale du plugin : assemble les quatre onglets.

Contrairement au plugin d'origine, cette fenêtre ne contient plus aucune
logique métier : elle se contente de composer les onglets et de relier le
signal `catalogUpdated` de l'onglet Référentiels au rafraîchissement du
combo de l'onglet Validation.

Elle est non modale et n'intercepte pas `closeEvent` : les tâches
d'arrière-plan (`QgsTask`) continuent indépendamment de la fenêtre, il
n'est donc plus nécessaire de « masquer au lieu de fermer » comme le
faisait le plugin d'origine pour éviter de perdre un envoi en cours.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QDialog, QHBoxLayout, QPushButton, QTabWidget, QVBoxLayout

from ..core.constants import DOCUMENTATION_URL
from .tabs.referentiels_tab import ReferentielsTab
from .tabs.settings_tab import SettingsTab
from .tabs.validate_tab import ValidateTab
from .tabs.validations_tab import ValidationsTab


class GpfValidationDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.setWindowTitle("Géoplateforme – Validation")
        self.resize(900, 700)

        self.referentiels_tab = ReferentielsTab(self)
        self.validate_tab = ValidateTab(iface, self.referentiels_tab.referentiels, self)
        self.validations_tab = ValidationsTab(self)
        self.settings_tab = SettingsTab(self)

        self.referentiels_tab.catalogUpdated.connect(self.validate_tab.reload_referentiels)

        self.tabs = tabs = QTabWidget(self)
        tabs.addTab(self.validate_tab, "Validation")
        tabs.addTab(self.validations_tab, "Validations")
        tabs.addTab(self.referentiels_tab, "Référentiels")
        tabs.addTab(self.settings_tab, "Paramètres")

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)

        help_btn = QPushButton("Documentation et tutoriel…")
        help_btn.setAutoDefault(False)
        help_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(DOCUMENTATION_URL)))
        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(help_btn)
        layout.addLayout(footer)
