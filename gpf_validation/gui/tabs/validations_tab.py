"""Onglet « Validations » : suivi, détail, téléchargement, annulation, suppression."""

from __future__ import annotations

import json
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

from ...core.constants import LIST_MAX_LIMIT, STATUS_LABELS, VALIDATION_STATUSES
from ...core.models import ValidationSummary, format_date
from ...core.settings import PluginSettings
from ..details_dialog import ValidationDetailsDialog
from ..tasks import run_algorithm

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
    def _authcfg(self) -> str:
        """Configuration d'authentification à utiliser ; prévient s'il n'y en a pas."""
        authcfg = PluginSettings.default_authcfg()
        if not authcfg:
            QMessageBox.warning(
                self,
                "Authentification requise",
                "Connectez-vous avec l'extension « Géoplateforme », "
                "ou choisissez une configuration dans l'onglet Paramètres.",
            )
        return authcfg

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

    def _run(self, name: str, parameters: dict, message: str, on_success, on_error=None) -> None:
        """Lance un algorithme en arrière-plan et affiche l'erreur éventuelle."""
        self.status_label.setText(message)
        self.list_btn.setEnabled(False)

        def done(results, feedback):
            self.list_btn.setEnabled(True)
            on_success(results, feedback)

        def failed(error, feedback):
            self.list_btn.setEnabled(True)
            if on_error is None:
                self.status_label.setText(f"Erreur : {error}")
            else:
                on_error(error, feedback)
            self._on_selection_changed()

        run_algorithm(name, parameters, done, failed)

    # ------------------------------------------------------------------
    def list_validations(self, *_args) -> None:
        authcfg = self._authcfg()
        if not authcfg:
            return
        status = self.status_combo.currentData()
        parameters = {
            "PAGE": self.page_sb.value(),
            "LIMIT": self.limit_sb.value(),
            "FILTER_DATASET_NAME": self.dataset_edit.text().strip(),
            # Position dans la liste de l'algorithme : « (tous) », puis les statuts.
            "FILTER_STATUS": VALIDATION_STATUSES.index(status) + 1 if status else 0,
            "AUTH_CONFIG": authcfg,
        }

        def on_success(results, _feedback):
            summaries = [ValidationSummary.from_listing(item) for item in json.loads(results["OUT_LIST_JSON"])]
            self.show_rows(summaries)
            suite = " — d'autres résultats en page suivante." if results["OUT_HAS_NEXT"] else "."
            self.status_label.setText(f"{len(summaries)} validation(s){suite}")

        self._run("geopf_list_validations", parameters, "Chargement…", on_success)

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
        authcfg = self._authcfg() if summary else ""
        if not authcfg:
            return
        validation_id = summary.validation_id

        def on_success(results, _feedback):
            detail = ValidationSummary.from_dict(json.loads(results["OUT_JSON"]))
            row = next((i for i, r in enumerate(self._rows) if r.validation_id == validation_id), -1)
            if row >= 0:
                self._rows[row] = detail
                self.table.item(row, 0).setText(detail.status_label)
            self.status_label.setText(f"Statut actualisé : {detail.status_label}.")
            self._on_selection_changed()
            ValidationDetailsDialog(detail, self).exec()

        self._run(
            "geopf_get_validation",
            {"VALIDATION_ID": validation_id, "WAIT": False, "AUTH_CONFIG": authcfg},
            "Chargement du détail…",
            on_success,
        )

    # ------------------------------------------------------------------
    def _download_outputs(self) -> None:
        summary = self._selected()
        authcfg = self._authcfg() if summary else ""
        if not authcfg:
            return
        report = summary.is_success and self.report_cb.isChecked()
        source = self.source_cb.isChecked()
        normalized = summary.has_normalized_output and self.normalized_cb.isChecked()
        if not (report or source or normalized):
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
        base = os.path.join(directory, summary.validation_id)
        parameters = {
            "VALIDATION_ID": summary.validation_id,
            "DOWNLOAD_REPORT": report,
            "DOWNLOAD_SOURCE": source,
            "DOWNLOAD_NORMALIZED": normalized,
            "AUTH_CONFIG": authcfg,
        }
        for wanted, key, suffix in (
            (report, "SAVE_REPORT_CSV", "results.csv"),
            (source, "SAVE_SOURCE_FILE", "source.zip"),
            (normalized, "SAVE_NORMALIZED_FILE", "normalized.zip"),
        ):
            if wanted:
                parameters[key] = f"{base}_{suffix}"

        def show(feedback, error=""):
            # L'algorithme signale chaque fichier enregistré, même quand un autre a échoué.
            lines = [info for info in feedback.infos if info.startswith("Enregistré")]
            self.status_label.setText("\n".join(lines + ([f"Échec — {error}"] if error else [])))

        self._run(
            "geopf_download_validation_outputs",
            parameters,
            "Téléchargement en cours…",
            lambda _results, feedback: show(feedback),
            lambda error, feedback: show(feedback, error),
        )

    def _download_logs(self) -> None:
        summary = self._selected()
        authcfg = self._authcfg() if summary else ""
        if not authcfg:
            return
        default = os.path.join(PluginSettings.last_save_dir(), f"{summary.validation_id}_logs.txt")
        path, _ = QFileDialog.getSaveFileName(self, "Enregistrer les logs", default, "Texte (*.txt)")
        if not path:
            return
        PluginSettings.remember_save_dir(path)

        self._run(
            "geopf_download_validation_logs",
            {"VALIDATION_ID": summary.validation_id, "SAVE_LOGS_FILE": path, "AUTH_CONFIG": authcfg},
            "Téléchargement des logs…",
            lambda results, _feedback: self.status_label.setText(
                f"{int(results['OUT_LINE_COUNT'])} ligne(s) de log enregistrée(s) : {path}"
            ),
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

    def _destroy(self, title: str, question: str, algorithm: str, confirm_key: str, done_message: str) -> None:
        summary = self._selected()
        authcfg = self._authcfg() if summary else ""
        if not authcfg:
            return
        name = summary.dataset_name or summary.validation_id
        if not self._confirm(title, question.format(name=name)):
            return

        def on_success(_results, _feedback):
            self.status_label.setText(done_message.format(name=name))
            self.list_validations()

        self._run(
            algorithm,
            {"VALIDATION_ID": summary.validation_id, confirm_key: True, "AUTH_CONFIG": authcfg},
            "Opération en cours…",
            on_success,
        )

    def _abort_selected(self) -> None:
        self._destroy(
            "Annuler la validation",
            "Annuler la validation « {name} » ?\nLe traitement sera interrompu et ses ressources (données, logs) "
            "ne seront plus récupérables. Cette action est définitive.",
            "geopf_abort_validation",
            "CONFIRM",
            "Validation « {name} » annulée.",
        )

    def _delete_selected(self) -> None:
        self._destroy(
            "Supprimer la validation",
            "Supprimer la validation « {name} » ?\nToutes ses ressources (données, rapport, logs) seront effacées "
            "de la plateforme. Cette action est définitive.",
            "geopf_delete_validation_data",
            "CONFIRM_DELETE",
            "Validation « {name} » supprimée.",
        )
