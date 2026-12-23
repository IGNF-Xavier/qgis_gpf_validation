"""Onglet « Validation » : sélection de la source, du référentiel, et envoi.

Point de vigilance threading : `QgsVectorFileWriter` appliqué à une couche
**du projet**, partagée avec le thread GUI, doit s'exécuter sur le thread GUI.
Un fichier local est au contraire préparé dans la tâche d'arrière-plan.
"""

from __future__ import annotations

import json
import os
from typing import Callable

from qgis.core import QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QCompleter,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core.api_client import ValidationApiClient
from ...core.constants import (
    DEFAULT_ENCODING,
    DEFAULT_MAX_ERRORS,
    DEFAULT_RETENTION_DAYS,
    DEFAULT_SRS,
    EXPORT_FORMATS,
    MAX_RETENTION_DAYS,
)
from ...core.exceptions import GpfValidationError
from ...core.export import cleanup_temp_zip, layer_to_zip, prepare_archive
from ...core.models import Referentiel
from ...core.settings import PluginSettings
from ...core.urls import parse_plugins_field
from ..tasks import run_in_background

_USER_ROLE = Qt.ItemDataRole.UserRole


class ValidateTab(QWidget):
    def __init__(self, iface, referentiels_provider: Callable[[], list[Referentiel]], parent=None):
        super().__init__(parent)
        self.iface = iface
        self._referentiels_provider = referentiels_provider
        self._referentiels: list[Referentiel] = []
        self._jobs: list[tuple] = []
        self._settings: dict = {}
        self._done = 0
        self._failed = 0

        outer = QVBoxLayout(self)

        # --- Source -----------------------------------------------------
        source_grid = QGridLayout()
        source_grid.addWidget(QLabel("Source :"), 0, 0)
        self.source_combo = QComboBox()
        self.source_combo.addItems(["Couches du projet", "Fichiers locaux (archive ou vecteur)"])
        self.source_combo.currentIndexChanged.connect(self._on_source_changed)
        source_grid.addWidget(self.source_combo, 0, 1)
        source_grid.setColumnStretch(1, 1)
        source_grid.addWidget(QLabel("Envoyer en :"), 0, 2)
        self.format_combo = QComboBox()
        self.format_combo.addItems(list(EXPORT_FORMATS))
        self.format_combo.setToolTip(
            "Format des couches et fichiers vecteur envoyés (archive zip). Les archives sont envoyées telles quelles.\n"
            "Le PCRS n'accepte que GML et GeoPackage."
        )
        source_grid.addWidget(self.format_combo, 0, 3)

        self.items_list = QListWidget()
        self.items_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.items_list.setMaximumHeight(130)
        source_grid.addWidget(self.items_list, 1, 0, 1, 4)

        files_row = QHBoxLayout()
        self.add_files_btn = QPushButton("Ajouter des fichiers…")
        self.add_files_btn.clicked.connect(self._add_files)
        self.clear_files_btn = QPushButton("Vider la liste")
        self.clear_files_btn.clicked.connect(self.items_list.clear)
        files_row.addWidget(self.add_files_btn)
        files_row.addWidget(self.clear_files_btn)
        files_row.addStretch(1)
        source_grid.addLayout(files_row, 2, 0, 1, 4)
        outer.addLayout(source_grid)

        # --- Référentiel --------------------------------------------------
        model_form = QFormLayout()
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        completer = self.model_combo.completer()
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.model_combo.currentIndexChanged.connect(self._on_model_changed)
        model_form.addRow("Référentiel :", self.model_combo)
        self.model_url_edit = QLineEdit()
        self.model_url_edit.setPlaceholderText("URL du modèle JSON (avec « URL personnalisée »)")
        model_form.addRow("URL du modèle :", self.model_url_edit)
        outer.addLayout(model_form)

        # --- Paramètres -----------------------------------------------
        params_grid = QGridLayout()
        self.srs_edit = QLineEdit(DEFAULT_SRS)
        self.encoding_edit = QLineEdit(DEFAULT_ENCODING)
        self.max_errors_sb = QSpinBox()
        self.max_errors_sb.setRange(0, 100000)
        self.max_errors_sb.setValue(DEFAULT_MAX_ERRORS)
        self.retention_sb = QSpinBox()
        self.retention_sb.setRange(1, MAX_RETENTION_DAYS)
        self.retention_sb.setValue(DEFAULT_RETENTION_DAYS)
        self.plugins_edit = QLineEdit()
        self.plugins_edit.setPlaceholderText("ex. CNIG")
        self.extra_edit = QLineEdit()
        self.extra_edit.setPlaceholderText('{"cle": "valeur"} (facultatif)')
        self.normalize_cb = QCheckBox("Produire aussi la donnée normalisée")
        self.normalize_cb.setChecked(True)

        params_grid.addWidget(QLabel("SRS des données :"), 0, 0)
        params_grid.addWidget(self.srs_edit, 0, 1)
        params_grid.addWidget(QLabel("Encodage :"), 0, 2)
        params_grid.addWidget(self.encoding_edit, 0, 3)
        params_grid.addWidget(QLabel("Erreurs max :"), 1, 0)
        params_grid.addWidget(self.max_errors_sb, 1, 1)
        params_grid.addWidget(QLabel("Rétention (jours) :"), 1, 2)
        params_grid.addWidget(self.retention_sb, 1, 3)
        params_grid.addWidget(QLabel("Plugins :"), 2, 0)
        params_grid.addWidget(self.plugins_edit, 2, 1)
        params_grid.addWidget(self.normalize_cb, 2, 2, 1, 2)
        params_grid.addWidget(QLabel("extra (JSON) :"), 3, 0)
        params_grid.addWidget(self.extra_edit, 3, 1, 1, 3)
        outer.addLayout(params_grid)

        # --- Envoi et compte rendu ---------------------------------------
        self.run_btn = QPushButton("Téléverser et lancer la validation")
        self.run_btn.clicked.connect(self._start_jobs)
        outer.addWidget(self.run_btn)

        progress_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.status_label = QLabel("Prêt.")
        progress_row.addWidget(self.progress_bar)
        progress_row.addWidget(self.status_label)
        outer.addLayout(progress_row)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("Le compte rendu des envois s'affiche ici.")
        outer.addWidget(self.log_view, 1)

        self.reload_referentiels()
        self._on_source_changed(0)
        QgsProject.instance().layersAdded.connect(self._reload_layers)
        QgsProject.instance().layersRemoved.connect(self._reload_layers)

    # ------------------------------------------------------------------
    # Référentiels
    # ------------------------------------------------------------------
    def reload_referentiels(self) -> None:
        current_url = self.model_combo.currentData()
        self._referentiels = self._referentiels_provider()
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for referentiel in self._referentiels:
            self.model_combo.addItem(referentiel.display_label, referentiel.url_doc)
        self.model_combo.addItem("URL personnalisée…", "")
        if current_url:
            index = self.model_combo.findData(current_url)
            if index >= 0:
                self.model_combo.setCurrentIndex(index)
        self.model_combo.blockSignals(False)
        self._on_model_changed()

    def _selected_referentiel(self) -> Referentiel | None:
        url = self.model_combo.currentData()
        return next((r for r in self._referentiels if r.url_doc == url), None) if url else None

    def _on_model_changed(self, *_args) -> None:
        referentiel = self._selected_referentiel()
        self.model_url_edit.setReadOnly(referentiel is not None)
        self.model_url_edit.setText(referentiel.url_doc if referentiel else "")
        self.model_url_edit.setCursorPosition(0)
        self.plugins_edit.setText(referentiel.plugins if referentiel else "")

    # ------------------------------------------------------------------
    # Sources
    # ------------------------------------------------------------------
    def _on_source_changed(self, index: int) -> None:
        is_layers = index == 0
        self.add_files_btn.setVisible(not is_layers)
        self.clear_files_btn.setVisible(not is_layers)
        self.items_list.clear()
        if is_layers:
            self._reload_layers()

    def _append_item(self, label: str, data: tuple, checked: bool = False) -> None:
        item = QListWidgetItem(label)
        item.setData(_USER_ROLE, data)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        self.items_list.addItem(item)

    def _reload_layers(self, *_args) -> None:
        if self.source_combo.currentIndex() != 0:
            return
        checked = {data[1] for data in self._checked_jobs()}
        self.items_list.clear()
        layers = QgsProject.instance().mapLayers().values()
        for layer in sorted(layers, key=lambda lyr: lyr.name().lower()):
            if isinstance(layer, QgsVectorLayer) and layer.isValid():
                # On garde l'identifiant, pas l'objet : la couche peut être retirée.
                self._append_item(layer.name(), ("layer", layer.id()), layer.id() in checked)

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Ajouter des fichiers",
            PluginSettings.last_save_dir(),
            "Archives et vecteurs (*.zip *.7z *.tar *.tar.gz *.gpkg *.shp *.geojson *.gml);;Tous les fichiers (*)",
        )
        for path in paths or []:
            PluginSettings.remember_save_dir(path)
            self._append_item(os.path.basename(path), ("file", path), True)

    def _checked_jobs(self) -> list[tuple]:
        items = (self.items_list.item(i) for i in range(self.items_list.count()))
        return [tuple(item.data(_USER_ROLE)) for item in items if item.checkState() == Qt.CheckState.Checked]

    # ------------------------------------------------------------------
    # Envoi
    # ------------------------------------------------------------------
    def _log(self, text: str) -> None:
        self.log_view.appendPlainText(text)

    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def _confirm_crs(self, jobs: list[tuple], srs: str) -> bool:
        mismatched = []
        for kind, value in jobs:
            layer = QgsProject.instance().mapLayer(value) if kind == "layer" else None
            if layer is not None and layer.crs().authid().upper() != srs.upper():
                mismatched.append(f"• {layer.name()} : {layer.crs().authid() or 'SRS inconnu'}")
        if not mismatched:
            return True
        answer = QMessageBox.question(
            self,
            "Systèmes de coordonnées différents",
            f"Vous annoncez des données en {srs}, mais :\n" + "\n".join(mismatched)
            + "\n\nLes couches sont envoyées dans leur système d'origine. Continuer ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _start_jobs(self) -> None:
        authcfg = PluginSettings.default_authcfg()
        if not authcfg:
            self._warn(
                "Authentification requise",
                "Connectez-vous avec l'extension « Géoplateforme », ou choisissez une configuration dans l'onglet Paramètres.",
            )
            return

        model_url = self.model_combo.currentData() or self.model_url_edit.text().strip()
        if self.model_combo.currentText() != self.model_combo.itemText(self.model_combo.currentIndex()):
            self._warn("Référentiel", "Choisissez un référentiel dans la liste.")
            return
        if not model_url:
            self._warn("Référentiel", "Sélectionnez un référentiel ou renseignez l'URL d'un modèle.")
            return

        srs = self.srs_edit.text().strip()
        if not srs:
            self._warn("SRS", "Renseignez le système de coordonnées des données (ex. EPSG:2154).")
            return

        extra_raw = self.extra_edit.text().strip()
        try:
            extra = json.loads(extra_raw) if extra_raw else {}
        except ValueError as exc:
            self._warn("Champ extra", f"JSON invalide : {exc}")
            return

        jobs = self._checked_jobs()
        if not jobs:
            QMessageBox.information(self, "Validation", "Aucun élément coché.")
            return
        if not self._confirm_crs(jobs, srs):
            return

        self._settings = {
            "api_base": PluginSettings.api_base(),
            "authcfg": authcfg,
            "model_url": model_url,
            "srs": srs,
            "extra": extra,
            "max_errors": self.max_errors_sb.value(),
            "normalize": self.normalize_cb.isChecked(),
            "encoding": self.encoding_edit.text().strip(),
            "retention": self.retention_sb.value(),
            "plugins": parse_plugins_field(self.plugins_edit.text()),
            "format": self.format_combo.currentText(),
        }
        self._jobs = list(jobs)
        self._done = self._failed = 0
        self.run_btn.setEnabled(False)
        self.log_view.clear()
        self._run_next_job()

    def _job_failed(self, label: str, error: object) -> None:
        self._failed += 1
        self._log(f"✗ {label} : {error}")
        self._run_next_job()

    def _run_next_job(self) -> None:
        if not self._jobs:
            self.run_btn.setEnabled(True)
            self.status_label.setText(f"Terminé : {self._done} lancée(s), {self._failed} échec(s).")
            return

        kind, value = self._jobs.pop(0)
        layer = QgsProject.instance().mapLayer(value) if kind == "layer" else None
        label = layer.name() if layer is not None else os.path.basename(value)
        self.status_label.setText(f"Envoi : {label}")
        self.progress_bar.setValue(0)

        prepared = None
        if kind == "layer":
            try:
                prepared = layer_to_zip(layer, self._settings["format"])
            except GpfValidationError as exc:
                self._job_failed(label, exc)
                return

        settings = dict(self._settings)

        def work(is_canceled, set_progress):
            archive = prepared or prepare_archive(value, settings["format"])
            client = ValidationApiClient(api_base=settings["api_base"], authcfg=settings["authcfg"])
            try:
                return client.upload_and_start(
                    archive_path=archive,
                    model_url=settings["model_url"],
                    retention_days=settings["retention"],
                    srs=settings["srs"],
                    max_errors=settings["max_errors"],
                    normalize=settings["normalize"],
                    encoding=settings["encoding"],
                    plugins=settings["plugins"],
                    extra=settings["extra"],
                    progress_cb=lambda sent, total: set_progress(sent * 100.0 / total if total > 0 else 0.0),
                    is_canceled_cb=is_canceled,
                )
            finally:
                cleanup_temp_zip(archive)

        def on_success(result):
            self._done += 1
            self.progress_bar.setValue(100)
            self._log(f"✓ {label} : validation lancée (validationID={result.validation_id})")
            self._run_next_job()

        run_in_background(
            f"Envoi vers la Géoplateforme : {label}",
            work,
            on_success,
            lambda exc: self._job_failed(label, exc),
            on_progress=lambda p: self.progress_bar.setValue(int(p)),
        )
