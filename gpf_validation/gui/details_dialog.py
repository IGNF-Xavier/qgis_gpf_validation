"""Fenêtre de détail d'une validation : paramètres, dates et messages."""

from __future__ import annotations

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..core.models import ValidationSummary, format_date

_COLUMNS = ("Niveau", "Code", "Fichier", "Attribut", "Objet", "Message")


class ValidationDetailsDialog(QDialog):
    def __init__(self, summary: ValidationSummary, parent=None):
        super().__init__(parent)
        self._summary = summary
        self.setWindowTitle(f"Validation – {summary.dataset_name or summary.validation_id}")
        self.resize(900, 560)
        layout = QVBoxLayout(self)

        lines = [
            f"Statut : {summary.status_label} ({summary.status_code})",
            f"Message : {summary.message or '—'}",
            f"validationID : {summary.validation_id}",
            f"Créée : {format_date(summary.created) or '—'}    Lancée : {format_date(summary.started) or '—'}"
            f"    Terminée : {format_date(summary.finished) or '—'}   (UTC)",
            f"Modèle : {summary.model or '—'}",
            f"SRS : {summary.srs or '—'}    Encodage : {summary.encoding or '—'}    Plugins : {summary.plugins or '—'}"
            f"    Normalisation : {'oui' if summary.normalize else 'non'}",
        ]
        header = QLabel("\n".join(lines))
        header.setWordWrap(True)
        layout.addWidget(header)

        counts = summary.level_counts()
        if not summary.issues_readable:
            verdict = (
                "⚠ Le service n'a pas transmis la liste des messages : cela ne veut pas dire qu'il n'y a pas "
                "d'erreur. Consultez le rapport CSV ou les logs."
            )
        elif counts:
            verdict = "Messages : " + ", ".join(f"{level} {count}" for level, count in counts.items())
        elif summary.is_success:
            verdict = "Aucun message renvoyé."
        else:
            verdict = "Aucun résultat : consultez les logs."
        filter_row = QHBoxLayout()
        verdict_label = QLabel(verdict)
        verdict_label.setWordWrap(True)
        filter_row.addWidget(verdict_label, 1)
        filter_row.addWidget(QLabel("Afficher :"))
        self.level_combo = QComboBox()
        self.level_combo.addItem("Tous les niveaux", "")
        for level in counts:
            self.level_combo.addItem(level, level)
        self.level_combo.currentIndexChanged.connect(self._populate)
        filter_row.addWidget(self.level_combo)
        layout.addLayout(filter_row)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._populate()

    def _populate(self, *_args) -> None:
        level = self.level_combo.currentData()
        issues = [i for i in self._summary.issues if not level or i.level == level]
        self.table.setRowCount(len(issues))
        for row, issue in enumerate(issues):
            values = (issue.level, issue.code, issue.file, issue.attribute, issue.feature_id, issue.message)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()
        for column in range(len(_COLUMNS) - 1):
            self.table.setColumnWidth(column, min(self.table.columnWidth(column), 220))
