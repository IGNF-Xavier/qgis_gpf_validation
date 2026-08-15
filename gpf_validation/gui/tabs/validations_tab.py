"""Onglet « Validations » : suivi, téléchargement et suppression."""

from __future__ import annotations

import os

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.api_client import ValidationApiClient
from ...core.constants import VALIDATION_STATUSES
from ...core.models import ValidationSummary
from ...core.settings import PluginSettings
from ..tasks import run_in_background

_COLUMNS = ("validationID", "status", "dataset_name", "created")


class ValidationsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[ValidationSummary] = []

        outer = QVBoxLayout(self)

        filters = QGridLayout()
        self.status_combo = QComboBox()
        self.status_combo.addItems(["(tous)"] + list(VALIDATION_STATUSES))
        self.dataset_edit = QLineEdit()
        self.page_sb = QSpinBox()
        self.page_sb.setRange(1, 9999)
        self.page_sb.setValue(1)
        self.limit_sb = QSpinBox()
        self.limit_sb.setRange(1, 100)
        self.limit_sb.setValue(50)
        self.list_btn = QPushButton("Lister")
        self.list_btn.clicked.connect(self._list_validations)
        filters.addWidget(QLabel("Statut :"), 0, 0)
        filters.addWidget(self.status_combo, 0, 1)
        filters.addWidget(QLabel("Jeu de données :"), 0, 2)
        filters.addWidget(self.dataset_edit, 0, 3)
        filters.addWidget(QLabel("Page :"), 1, 0)
        filters.addWidget(self.page_sb, 1, 1)
        filters.addWidget(QLabel("Limite :"), 1, 2)
        filters.addWidget(self.limit_sb, 1, 3)
        filters.addWidget(self.list_btn, 0, 4, 2, 1)
        outer.addLayout(filters)

        self.status_label = QLabel("Aucun résultat pour le moment.")
        self.status_label.setStyleSheet("color: #666;")
        outer.addWidget(self.status_label)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        outer.addWidget(self.table)

        dl_row = QHBoxLayout()
        self.report_cb = QCheckBox("Rapport (CSV)")
        self.report_cb.setChecked(True)
        self.source_cb = QCheckBox("Source")
        self.normalized_cb = QCheckBox("Normalisé")
        self.download_btn = QPushButton("Télécharger la sélection (SUCCESS uniquement)")
        self.download_btn.clicked.connect(self._download_outputs)
        dl_row.addWidget(self.report_cb)
        dl_row.addWidget(self.source_cb)
        dl_row.addWidget(self.normalized_cb)
        dl_row.addStretch(1)
        dl_row.addWidget(self.download_btn)
        outer.addLayout(dl_row)

        logs_row = QHBoxLayout()
        self.logs_btn = QPushButton("Télécharger les logs (.txt)")
        self.logs_btn.clicked.connect(self._download_logs)
        self.delete_btn = QPushButton("Supprimer les données de la sélection…")
        self.delete_btn.clicked.connect(self._delete_selected)
        logs_row.addWidget(self.logs_btn)
        logs_row.addStretch(1)
        logs_row.addWidget(self.delete_btn)
        outer.addLayout(logs_row)

        self._on_selection_changed()

    # ------------------------------------------------------------------
    def _client(self) -> ValidationApiClient | None:
        authcfg = PluginSettings.default_authcfg()
        if not authcfg:
            QMessageBox.warning(
                self, "Authentification requise", "Sélectionnez une configuration d'authentification dans l'onglet Paramètres."
            )
            return None
        return ValidationApiClient(api_base=PluginSettings.api_base(), authcfg=authcfg)

    def _selected_summary(self) -> ValidationSummary | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _on_selection_changed(self) -> None:
        summary = self._selected_summary()
        is_success = bool(summary and summary.is_success)
        self.download_btn.setEnabled(is_success)
        self.normalized_cb.setEnabled(is_success)
        self.logs_btn.setEnabled(summary is not None)
        self.delete_btn.setEnabled(summary is not None)

    # ------------------------------------------------------------------
    def _list_validations(self) -> None:
        client = self._client()
        if client is None:
            return
        status_idx = self.status_combo.currentIndex()
        status = None if status_idx == 0 else VALIDATION_STATUSES[status_idx - 1]
        dataset_name = self.dataset_edit.text().strip() or None
        page = self.page_sb.value()
        limit = self.limit_sb.value()

        self.list_btn.setEnabled(False)
        self.status_label.setText("Chargement…")

        def work(is_canceled, set_progress):
            return client.list_validations(page=page, limit=limit, dataset_name=dataset_name, status=status)

        def on_success(summaries):
            self.list_btn.setEnabled(True)
            self._rows = summaries
            self._populate_table()
            self.status_label.setText(f"{len(summaries)} résultat(s).")

        def on_error(exc):
            self.list_btn.setEnabled(True)
            self.status_label.setText(f"Erreur : {exc}")

        run_in_background("Liste des validations", work, on_success, on_error)

    def _populate_table(self) -> None:
        self.table.setRowCount(0)
        for summary in self._rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(summary.validation_id))
            self.table.setItem(row, 1, QTableWidgetItem(summary.status))
            self.table.setItem(row, 2, QTableWidgetItem(summary.dataset_name))
            self.table.setItem(row, 3, QTableWidgetItem(summary.created))
        self._on_selection_changed()

    # ------------------------------------------------------------------
    def _download_outputs(self) -> None:
        summary = self._selected_summary()
        client = self._client()
        if summary is None or client is None:
            return
        if not summary.is_success:
            QMessageBox.information(
                self, "Téléchargement", "Les résultats ne sont disponibles que pour les validations au statut SUCCESS."
            )
            return

        want_report = self.report_cb.isChecked()
        want_source = self.source_cb.isChecked()
        want_normalized = self.normalized_cb.isChecked() and bool(summary.normalize)
        if not (want_report or want_source or want_normalized):
            QMessageBox.information(self, "Téléchargement", "Aucun élément sélectionné.")
            return

        directory = QFileDialog.getExistingDirectory(self, "Dossier de destination", PluginSettings.last_save_dir())
        if not directory:
            return
        PluginSettings.set_last_save_dir(directory)

        self.download_btn.setEnabled(False)
        self.status_label.setText("Téléchargement en cours…")
        validation_id = summary.validation_id

        def work(is_canceled, set_progress):
            paths = {}
            if want_report:
                path = os.path.join(directory, f"{validation_id}_results.csv")
                with open(path, "wb") as handle:
                    handle.write(client.download_results_csv(validation_id))
                paths["report"] = path
            if want_source:
                path = os.path.join(directory, f"{validation_id}_source.zip")
                with open(path, "wb") as handle:
                    handle.write(client.download_source_file(validation_id).body)
                paths["source"] = path
            if want_normalized:
                path = os.path.join(directory, f"{validation_id}_normalized.zip")
                with open(path, "wb") as handle:
                    handle.write(client.download_normalized_file(validation_id).body)
                paths["normalized"] = path
            return paths

        def on_success(paths):
            self.download_btn.setEnabled(True)
            self.status_label.setText("Téléchargement terminé : " + ", ".join(paths.values()))

        def on_error(exc):
            self.download_btn.setEnabled(True)
            self.status_label.setText(f"Échec du téléchargement : {exc}")

        run_in_background("Téléchargement des résultats", work, on_success, on_error)

    def _download_logs(self) -> None:
        summary = self._selected_summary()
        client = self._client()
        if summary is None or client is None:
            return

        default_name = f"{summary.validation_id}_logs.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "Enregistrer les logs", os.path.join(PluginSettings.last_save_dir(), default_name), "Texte (*.txt)"
        )
        if not path:
            return
        PluginSettings.remember_save_dir(path)

        self.logs_btn.setEnabled(False)
        self.status_label.setText("Téléchargement des logs…")
        validation_id = summary.validation_id

        def work(is_canceled, set_progress):
            lines = client.download_logs(validation_id)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
            return len(lines)

        def on_success(count):
            self.logs_btn.setEnabled(True)
            self.status_label.setText(f"{count} ligne(s) de log enregistrée(s) : {path}")

        def on_error(exc):
            self.logs_btn.setEnabled(True)
            self.status_label.setText(f"Échec du téléchargement des logs : {exc}")

        run_in_background("Téléchargement des logs", work, on_success, on_error)

    def _delete_selected(self) -> None:
        summary = self._selected_summary()
        client = self._client()
        if summary is None or client is None:
            return
        confirm = QMessageBox.question(
            self,
            "Confirmer la suppression",
            f"Supprimer les données (source et normalisé) de la validation {summary.validation_id} ?\n"
            "Le rapport (results.csv) restera consultable.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        self.delete_btn.setEnabled(False)
        self.status_label.setText("Suppression en cours…")
        validation_id = summary.validation_id

        def work(is_canceled, set_progress):
            client.delete_validation_data(validation_id)
            return validation_id

        def on_success(deleted_id):
            self.delete_btn.setEnabled(True)
            self.status_label.setText(f"Données supprimées pour {deleted_id}.")

        def on_error(exc):
            self.delete_btn.setEnabled(True)
            self.status_label.setText(f"Échec de la suppression : {exc}")

        run_in_background("Suppression des données", work, on_success, on_error)
