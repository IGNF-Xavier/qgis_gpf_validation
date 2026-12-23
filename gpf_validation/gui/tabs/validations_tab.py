"""Onglet « Validations » : suivi, détail, téléchargement, annulation, suppression."""

from __future__ import annotations

import os

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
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
from ...core.constants import LIST_MAX_LIMIT, STATUS_LABELS, VALIDATION_STATUSES
from ...core.exceptions import GpfValidationError
from ...core.models import ValidationSummary, format_date
from ...core.settings import PluginSettings
from ..details_dialog import ValidationDetailsDialog
from ..tasks import run_in_background

_COLUMNS = ("Statut", "Jeu de données", "Créée le (UTC)", "validationID")


class ValidationsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[ValidationSummary] = []

        outer = QVBoxLayout(self)

        filters = QGridLayout()
        self.status_combo = QComboBox()
        self.status_combo.addItem("(tous)", None)
        for status in VALIDATION_STATUSES:
            self.status_combo.addItem(STATUS_LABELS[status], status)
        self.dataset_edit = QLineEdit()
        self.dataset_edit.setPlaceholderText("Nom de l'archive, * accepté")
        self.page_sb = QSpinBox()
        self.page_sb.setRange(1, 9999)
        self.limit_sb = QSpinBox()
        self.limit_sb.setRange(1, LIST_MAX_LIMIT)
        self.limit_sb.setValue(LIST_MAX_LIMIT)
        self.list_btn = QPushButton("Lister")
        self.list_btn.clicked.connect(self.list_validations)
        filters.addWidget(QLabel("Statut :"), 0, 0)
        filters.addWidget(self.status_combo, 0, 1)
        filters.addWidget(QLabel("Jeu de données :"), 0, 2)
        filters.addWidget(self.dataset_edit, 0, 3)
        filters.addWidget(QLabel("Page :"), 1, 0)
        filters.addWidget(self.page_sb, 1, 1)
        filters.addWidget(QLabel("Par page :"), 1, 2)
        filters.addWidget(self.limit_sb, 1, 3)
        filters.addWidget(self.list_btn, 0, 4, 2, 1)
        outer.addLayout(filters)

        self.status_label = QLabel("Cliquez sur « Lister » pour afficher vos validations.")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: #666;")
        outer.addWidget(self.status_label)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.itemDoubleClicked.connect(lambda _item: self._show_details())
        outer.addWidget(self.table)

        actions = QHBoxLayout()
        self.details_btn = QPushButton("Détails…")
        self.details_btn.clicked.connect(self._show_details)
        self.logs_btn = QPushButton("Logs (.txt)…")
        self.logs_btn.clicked.connect(self._download_logs)
        self.abort_btn = QPushButton("Annuler la validation…")
        self.abort_btn.clicked.connect(self._abort_selected)
        self.delete_btn = QPushButton("Supprimer…")
        self.delete_btn.clicked.connect(self._delete_selected)
        actions.addWidget(self.details_btn)
        actions.addWidget(self.logs_btn)
        actions.addStretch(1)
        actions.addWidget(self.abort_btn)
        actions.addWidget(self.delete_btn)
        outer.addLayout(actions)

        downloads = QHBoxLayout()
        self.report_cb = QCheckBox("Rapport (CSV)")
        self.report_cb.setChecked(True)
        self.source_cb = QCheckBox("Source")
        self.normalized_cb = QCheckBox("Données normalisées")
        self.download_btn = QPushButton("Télécharger…")
        self.download_btn.clicked.connect(self._download_outputs)
        downloads.addWidget(self.report_cb)
        downloads.addWidget(self.source_cb)
        downloads.addWidget(self.normalized_cb)
        downloads.addStretch(1)
        downloads.addWidget(self.download_btn)
        outer.addLayout(downloads)

        self._on_selection_changed()

    # ------------------------------------------------------------------
    def _client(self) -> ValidationApiClient | None:
        authcfg = PluginSettings.default_authcfg()
        if not authcfg:
            QMessageBox.warning(
                self, "Authentification requise", 
                    "Connectez-vous avec l'extension « Géoplateforme », "
                    "ou choisissez une configuration dans l'onglet Paramètres."
            )
            return None
        return ValidationApiClient(api_base=PluginSettings.api_base(), authcfg=authcfg)

    def _selected(self) -> ValidationSummary | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows) or not self.table.selectedItems():
            return None
        return self._rows[row]

    def _on_selection_changed(self) -> None:
        summary = self._selected()
        alive = bool(summary and not summary.is_deleted)
        success = bool(summary and summary.is_success)
        self.details_btn.setEnabled(summary is not None)
        # L'API refuse les logs (409) tant que le traitement n'est pas fini.
        self.logs_btn.setEnabled(alive and summary.is_finished)
        self.delete_btn.setEnabled(alive)
        self.abort_btn.setEnabled(bool(summary and summary.can_abort))
        self.report_cb.setEnabled(success)
        self.normalized_cb.setEnabled(success)
        self.source_cb.setEnabled(alive)
        self.download_btn.setEnabled(alive)

    def _run(self, description: str, message: str, work, on_success) -> None:
        """Lance `work` en arrière-plan et affiche l'erreur éventuelle."""
        self.status_label.setText(message)
        self.list_btn.setEnabled(False)

        def done(result):
            self.list_btn.setEnabled(True)
            on_success(result)

        def failed(exc):
            self.list_btn.setEnabled(True)
            self.status_label.setText(f"Erreur : {exc}")
            self._on_selection_changed()

        run_in_background(description, lambda is_canceled, set_progress: work(), done, failed)

    # ------------------------------------------------------------------
    def list_validations(self, *_args) -> None:
        client = self._client()
        if client is None:
            return
        query = {
            "page": self.page_sb.value(),
            "limit": self.limit_sb.value(),
            "dataset_name": self.dataset_edit.text().strip() or None,
            "status": self.status_combo.currentData(),
        }

        def on_success(page):
            self.show_rows(page.validations)
            suite = " — d'autres résultats en page suivante." if page.has_next else "."
            self.status_label.setText(f"{len(page.validations)} validation(s){suite}")

        self._run("Liste des validations", "Chargement…", lambda: client.list_page(**query), on_success)

    def show_rows(self, summaries: list[ValidationSummary]) -> None:
        self._rows = list(summaries)
        self.table.clearSelection()
        self.table.setRowCount(len(self._rows))
        for row, summary in enumerate(self._rows):
            values = (summary.status_label, summary.dataset_name, format_date(summary.created), summary.validation_id)
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self._on_selection_changed()

    def _show_details(self) -> None:
        summary = self._selected()
        client = self._client() if summary else None
        if client is None:
            return
        validation_id = summary.validation_id

        def on_success(detail):
            row = next((i for i, r in enumerate(self._rows) if r.validation_id == validation_id), -1)
            if row >= 0:
                self._rows[row] = detail
                self.table.item(row, 0).setText(detail.status_label)
            self.status_label.setText(f"Statut actualisé : {detail.status_label}.")
            self._on_selection_changed()
            ValidationDetailsDialog(detail, self).exec()

        self._run("Détail de la validation", "Chargement du détail…", lambda: client.get_validation(validation_id), on_success)

    # ------------------------------------------------------------------
    def _download_outputs(self) -> None:
        summary = self._selected()
        client = self._client() if summary else None
        if client is None:
            return
        wanted = []
        if summary.is_success and self.report_cb.isChecked():
            wanted.append(("results.csv", client.download_results_csv))
        if self.source_cb.isChecked():
            wanted.append(("source.zip", client.download_source_file))
        if summary.has_normalized_output and self.normalized_cb.isChecked():
            wanted.append(("normalized.zip", client.download_normalized_file))
        if not wanted:
            QMessageBox.information(
                self,
                "Téléchargement",
                "Rien à télécharger : le rapport et les données normalisées n'existent que pour une validation "
                "terminée (et lancée avec la normalisation). La source reste disponible pendant la rétention.",
            )
            return

        directory = QFileDialog.getExistingDirectory(self, "Dossier de destination", PluginSettings.last_save_dir())
        if not directory:
            return
        PluginSettings.set_last_save_dir(directory)
        validation_id = summary.validation_id

        def work():
            paths, errors = [], []
            for suffix, download in wanted:
                try:
                    content = download(validation_id)
                except GpfValidationError as exc:
                    errors.append(f"{suffix} : {exc}")
                    continue
                path = os.path.join(directory, f"{validation_id}_{suffix}")
                with open(path, "wb") as handle:
                    handle.write(content)
                paths.append(path)
            return paths, errors

        def on_success(result):
            paths, errors = result
            lines = (["Enregistré : " + ", ".join(paths)] if paths else []) + [f"Échec — {e}" for e in errors]
            self.status_label.setText("\n".join(lines))

        self._run("Téléchargement des résultats", "Téléchargement en cours…", work, on_success)

    def _download_logs(self) -> None:
        summary = self._selected()
        client = self._client() if summary else None
        if client is None:
            return
        default = os.path.join(PluginSettings.last_save_dir(), f"{summary.validation_id}_logs.txt")
        path, _ = QFileDialog.getSaveFileName(self, "Enregistrer les logs", default, "Texte (*.txt)")
        if not path:
            return
        PluginSettings.remember_save_dir(path)
        validation_id = summary.validation_id

        def work():
            lines = client.download_logs(validation_id)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
            return len(lines)

        self._run(
            "Téléchargement des logs",
            "Téléchargement des logs…",
            work,
            lambda count: self.status_label.setText(f"{count} ligne(s) de log enregistrée(s) : {path}"),
        )

    # ------------------------------------------------------------------
    def _confirm(self, title: str, question: str) -> bool:
        answer = QMessageBox.question(
            self,
            title,
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _destroy(self, title: str, question: str, action_name: str, done_message: str) -> None:
        summary = self._selected()
        client = self._client() if summary else None
        if client is None:
            return
        name = summary.dataset_name or summary.validation_id
        if not self._confirm(title, question.format(name=name)):
            return
        validation_id = summary.validation_id

        def on_success(_result):
            self.status_label.setText(done_message.format(name=name))
            self.list_validations()

        self._run(title, "Opération en cours…", lambda: getattr(client, action_name)(validation_id), on_success)

    def _abort_selected(self) -> None:
        self._destroy(
            "Annuler la validation",
            "Annuler la validation « {name} » ?\nLe traitement sera interrompu et ses ressources (données, logs) "
            "ne seront plus récupérables. Cette action est définitive.",
            "abort_validation",
            "Validation « {name} » annulée.",
        )

    def _delete_selected(self) -> None:
        self._destroy(
            "Supprimer la validation",
            "Supprimer la validation « {name} » ?\nToutes ses ressources (données, rapport, logs) seront effacées "
            "de la plateforme. Cette action est définitive.",
            "delete_validation",
            "Validation « {name} » supprimée.",
        )
