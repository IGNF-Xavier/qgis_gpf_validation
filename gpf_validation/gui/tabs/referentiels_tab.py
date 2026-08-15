"""Onglet « Référentiels » : catalogue des modèles de validation.

Combine le référentiel intégré, les entrées ajoutées manuellement par
l'utilisateur (persistées via `PluginSettings`) et, à la demande, le
catalogue publié par schema.data.gouv.fr — la source de référentiels du
plugin d'origine (voir `core.referentiel_catalog`).
"""

from __future__ import annotations

from qgis.PyQt.QtCore import pyqtSignal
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

from ...core.constants import SCHEMA_DATA_GOUV_CATALOG_URL
from ...core.models import Referentiel
from ...core.referentiel_catalog import builtin_referentiels, fetch_referentiels
from ...core.settings import PluginSettings
from ..tasks import run_in_background

_COLUMNS = ("Nom", "Titre", "Type", "Mandataire", "URL", "Versions", "Statut")


class AddReferentielDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajouter un référentiel")
        form = QFormLayout(self)
        self.nom_edit = QLineEdit()
        self.titre_edit = QLineEdit()
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://…/document.json")
        form.addRow("Nom :", self.nom_edit)
        form.addRow("Titre :", self.titre_edit)
        form.addRow("URL du modèle JSON :", self.url_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def referentiel(self) -> Referentiel:
        nom = self.nom_edit.text().strip() or self.url_edit.text().strip()
        return Referentiel(
            nom=nom,
            titre=self.titre_edit.text().strip() or nom,
            url_doc=self.url_edit.text().strip(),
            statut="personnalisé",
        )


class ReferentielsTab(QWidget):
    """Émet `catalogUpdated` à chaque changement, pour que l'onglet Validation
    puisse rafraîchir son combo de choix de référentiel."""

    catalogUpdated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._referentiels: list[Referentiel] = []

        layout = QVBoxLayout(self)

        info = QLabel(
            "Catalogue combinant le référentiel intégré, vos entrées personnalisées, et "
            "(sur demande) l'index publié par schema.data.gouv.fr."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        buttons_row = QHBoxLayout()
        self.refresh_btn = QPushButton("Rafraîchir depuis schema.data.gouv.fr")
        self.refresh_btn.clicked.connect(self._refresh_remote)
        self.add_btn = QPushButton("Ajouter…")
        self.add_btn.clicked.connect(self._add_entry)
        self.remove_btn = QPushButton("Supprimer la sélection")
        self.remove_btn.clicked.connect(self._remove_selected)
        buttons_row.addWidget(self.refresh_btn)
        buttons_row.addWidget(self.add_btn)
        buttons_row.addWidget(self.remove_btn)
        buttons_row.addStretch(1)
        layout.addLayout(buttons_row)

        self.status_label = QLabel("Prêt.")
        self.status_label.setStyleSheet("color: #666;")
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self._reload_local()

    # ------------------------------------------------------------------
    def referentiels(self) -> list[Referentiel]:
        return list(self._referentiels)

    def _reload_local(self) -> None:
        self._referentiels = builtin_referentiels() + PluginSettings.custom_referentiels()
        self._populate_table()

    def _populate_table(self) -> None:
        self.table.setRowCount(0)
        for referentiel in self._referentiels:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, value in enumerate(referentiel.to_row()):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))
        self.catalogUpdated.emit()

    def _refresh_remote(self) -> None:
        self.refresh_btn.setEnabled(False)
        self.status_label.setText("Téléchargement du catalogue distant…")

        def work(is_canceled, set_progress):
            return fetch_referentiels(url=SCHEMA_DATA_GOUV_CATALOG_URL)

        def on_success(remote_referentiels):
            self.refresh_btn.setEnabled(True)
            merged = {r.url_doc: r for r in (builtin_referentiels() + PluginSettings.custom_referentiels())}
            for referentiel in remote_referentiels:
                merged.setdefault(referentiel.url_doc, referentiel)
            self._referentiels = list(merged.values())
            self._populate_table()
            self.status_label.setText(f"{len(remote_referentiels)} référentiel(s) distant(s) chargé(s).")

        def on_error(exc):
            self.refresh_btn.setEnabled(True)
            self.status_label.setText(f"Échec du chargement du catalogue distant : {exc}")

        run_in_background("Chargement du catalogue de référentiels", work, on_success, on_error)

    def _add_entry(self) -> None:
        dialog = AddReferentielDialog(self)
        if dialog.exec_() != QDialog.DialogCode.Accepted:
            return
        referentiel = dialog.referentiel()
        if not referentiel.url_doc:
            QMessageBox.warning(self, "Référentiel", "L'URL du modèle JSON est obligatoire.")
            return
        custom = PluginSettings.custom_referentiels()
        custom.append(referentiel)
        PluginSettings.set_custom_referentiels(custom)
        self._reload_local()

    def _remove_selected(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        urls_to_remove = {self.table.item(row, 4).text() for row in rows}
        custom = [r for r in PluginSettings.custom_referentiels() if r.url_doc not in urls_to_remove]
        PluginSettings.set_custom_referentiels(custom)
        self._reload_local()
