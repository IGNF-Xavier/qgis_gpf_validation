"""Onglet « Référentiels » : catalogue des modèles de validation.

Combine les modèles embarqués dans le plugin, les entrées ajoutées par
l'utilisateur (persistées via `PluginSettings`) et, à la demande, la liste à
jour des modèles d'urbanisme publiés par IGNF (voir
`core.referentiel_catalog`). Aucun accès réseau sans action de l'utilisateur.
"""

from __future__ import annotations

import json

from qgis.core import QgsProcessing
from qgis.PyQt.QtCore import QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.constants import GPU_MODELS_BROWSER_URL
from ...core.models import Referentiel
from ...core.referentiel_catalog import builtin_referentiels, normalize_model_url
from ...core.settings import PluginSettings
from ..tasks import run_algorithm

_COLUMNS = ("Nom", "Titre", "Famille", "Source", "Plugins", "URL")
_URL_COLUMN = 5


class AddReferentielDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajouter un référentiel")
        self.resize(520, 0)
        form = QFormLayout(self)
        self.nom_edit = QLineEdit()
        self.titre_edit = QLineEdit()
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://…/files.json ou document.json")
        self.plugins_edit = QLineEdit()
        self.plugins_edit.setPlaceholderText("ex. CNIG (facultatif)")
        form.addRow("Nom :", self.nom_edit)
        form.addRow("Titre :", self.titre_edit)
        form.addRow("URL du modèle JSON :", self.url_edit)
        form.addRow("Plugins :", self.plugins_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def referentiel(self) -> Referentiel:
        url = normalize_model_url(self.url_edit.text())
        nom = self.nom_edit.text().strip() or url
        return Referentiel(
            nom=nom,
            titre=self.titre_edit.text().strip() or nom,
            famille="Personnalisé",
            source="personnalisé",
            plugins=self.plugins_edit.text().strip(),
            url_doc=url,
        )


class ReferentielsTab(QWidget):
    """Émet `catalogUpdated` à chaque changement, pour que l'onglet Validation
    puisse rafraîchir sa liste de référentiels."""

    catalogUpdated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._referentiels: list[Referentiel] = []
        self._gpu_names: list[str] | None = None

        layout = QVBoxLayout(self)

        info = QLabel(
            "Modèles publiés par IGNF : standards d'urbanisme CNIG (validator-config-gpu), PCRS et PPR "
            "(validator), complétés par vos propres modèles."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        buttons_row = QHBoxLayout()
        self.refresh_btn = QPushButton("Actualiser depuis GitHub")
        self.refresh_btn.clicked.connect(self._refresh_remote)
        self.add_btn = QPushButton("Ajouter…")
        self.add_btn.clicked.connect(self._add_entry)
        self.remove_btn = QPushButton("Supprimer mon entrée")
        self.remove_btn.clicked.connect(self._remove_selected)
        self.browse_btn = QPushButton("Explorer les modèles…")
        self.browse_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GPU_MODELS_BROWSER_URL)))
        for button in (self.refresh_btn, self.add_btn, self.remove_btn):
            buttons_row.addWidget(button)
        buttons_row.addStretch(1)
        buttons_row.addWidget(self.browse_btn)
        layout.addLayout(buttons_row)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filtrer (ex. PLU 2024, SUP PM1)…")
        self.search_edit.textChanged.connect(self._apply_filter)
        layout.addWidget(self.search_edit)

        self.status_label = QLabel()
        self.status_label.setStyleSheet("color: #666;")
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self._reload()

    # ------------------------------------------------------------------
    def referentiels(self) -> list[Referentiel]:
        return list(self._referentiels)

    def _reload(self) -> None:
        self._referentiels = builtin_referentiels(self._gpu_names) + PluginSettings.custom_referentiels()
        self.table.setRowCount(len(self._referentiels))
        for row, referentiel in enumerate(self._referentiels):
            for column, value in enumerate(referentiel.to_row()):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.status_label.setText(f"{len(self._referentiels)} référentiel(s).")
        self._apply_filter()
        self.catalogUpdated.emit()

    def _apply_filter(self, *_args) -> None:
        words = self.search_edit.text().lower().replace("_", " ").split()
        for row, referentiel in enumerate(self._referentiels):
            text = " ".join(referentiel.to_row()[:5]).lower().replace("_", " ")
            self.table.setRowHidden(row, not all(word in text for word in words))

    def _refresh_remote(self) -> None:
        self.refresh_btn.setEnabled(False)
        self.status_label.setText("Téléchargement de la liste des modèles…")

        def on_success(results, _feedback):
            self.refresh_btn.setEnabled(True)
            self._gpu_names = json.loads(results["OUT_GPU_NAMES"])
            self._reload()
            self.status_label.setText(f"Liste actualisée : {len(self._gpu_names)} modèle(s) d'urbanisme.")

        def on_error(message, _feedback):
            self.refresh_btn.setEnabled(True)
            self.status_label.setText(f"Échec de l'actualisation : {message}")

        run_algorithm(
            "geopf_fetch_referentiels_catalog",
            {"REFRESH": True, "OUT_CSV": QgsProcessing.TEMPORARY_OUTPUT},
            on_success,
            on_error,
        )

    def _add_entry(self) -> None:
        dialog = AddReferentielDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        referentiel = dialog.referentiel()
        if not referentiel.url_doc:
            QMessageBox.warning(self, "Référentiel", "L'URL du modèle JSON est obligatoire.")
            return
        PluginSettings.set_custom_referentiels(PluginSettings.custom_referentiels() + [referentiel])
        self._reload()

    def _remove_selected(self) -> None:
        selected = {self.table.item(index.row(), _URL_COLUMN).text() for index in self.table.selectedIndexes()}
        custom = PluginSettings.custom_referentiels()
        kept = [r for r in custom if r.url_doc not in selected]
        if len(kept) == len(custom):
            self.status_label.setText("Seuls les référentiels que vous avez ajoutés peuvent être supprimés.")
            return
        PluginSettings.set_custom_referentiels(kept)
        self._reload()
