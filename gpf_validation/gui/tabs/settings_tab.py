"""Onglet « Paramètres » : URL de l'API et configuration d'authentification par défaut."""

from __future__ import annotations

from qgis.gui import QgsAuthConfigSelect
from qgis.PyQt.QtWidgets import QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget

from ...core.constants import DEFAULT_API_BASE
from ...core.settings import PluginSettings


class SettingsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.api_base_edit = QLineEdit(PluginSettings.api_base())
        self.api_base_edit.setPlaceholderText(DEFAULT_API_BASE)
        form.addRow("URL de base de l'API Validation :", self.api_base_edit)

        self.auth_select = QgsAuthConfigSelect(self)
        current = PluginSettings.default_authcfg()
        if current:
            self.auth_select.setConfigId(current)
        form.addRow("Authentification par défaut (authcfg) :", self.auth_select)

        layout.addLayout(form)

        help_label = QLabel(
            "L'API Validation exige une connexion OAuth2 à votre compte Géoplateforme. Le plus simple : "
            "installez l'extension officielle « Géoplateforme » et connectez-vous avec elle : sa connexion "
            "est alors utilisée sans rien régler ici. Une autre configuration choisie ci-dessus est prioritaire."
        )
        help_label.setWordWrap(True)
        help_label.setStyleSheet("color: #666;")
        layout.addWidget(help_label)

        self.save_btn = QPushButton("Enregistrer les paramètres")
        self.save_btn.clicked.connect(self._save)
        layout.addWidget(self.save_btn)
        layout.addStretch(1)

    def _save(self) -> None:
        PluginSettings.set_api_base(self.api_base_edit.text().strip() or DEFAULT_API_BASE)
        PluginSettings.set_default_authcfg(self.auth_select.configId().strip())
        QMessageBox.information(self, "Paramètres", "Paramètres enregistrés.")
