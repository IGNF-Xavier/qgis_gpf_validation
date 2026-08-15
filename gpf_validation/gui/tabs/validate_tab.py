"""Onglet « Validation » : sélection de la source, du référentiel, et envoi.

Point de vigilance threading (important pour qui relit ce fichier) :
les classes QGIS ne sont pas toutes thread-safe. `QgsVectorFileWriter`
appliqué à une couche **du projet**, partagée avec le thread GUI, doit
donc s'exécuter sur le thread GUI — c'est pourquoi `_prepare_zip_path`
est appelé de façon synchrone avant de lancer la tâche d'arrière-plan.
Pour un fichier local, `QgsVectorLayer(path, ...)` crée un objet neuf,
non partagé avec le thread GUI : il peut alors être construit et exporté
sans risque à l'intérieur du `QgsTask` (c'est d'ailleurs déjà ce que fait
`QgsProcessingAlgorithm.processAlgorithm`, qui tourne hors du thread GUI
quand il est lancé depuis Processing).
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
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core.api_client import ValidationApiClient
from ...core.constants import DEFAULT_ENCODING, DEFAULT_MAX_ERRORS, DEFAULT_RETENTION_DAYS, DEFAULT_SRS
from ...core.exceptions import GpfValidationError
from ...core.export import cleanup_temp_zip, layer_to_gpkg_zip, vector_file_to_gpkg_zip
from ...core.models import Referentiel
from ...core.settings import PluginSettings
from ...core.urls import parse_plugins_field
from ..tasks import run_in_background


class ValidateTab(QWidget):
    def __init__(self, iface, referentiels_provider: Callable[[], list[Referentiel]], parent=None):
        super().__init__(parent)
        self.iface = iface
        self._referentiels_provider = referentiels_provider
        self._jobs: list[tuple] = []
        self._job_index = 0
        self._auth_snapshot = ""
        self._model_url_snapshot = ""

        outer = QVBoxLayout(self)

        # --- Source -----------------------------------------------------
        source_grid = QGridLayout()
        source_grid.addWidget(QLabel("Source :"), 0, 0)
        self.source_combo = QComboBox()
        self.source_combo.addItems(["Couches du projet", "Fichiers locaux (ZIP / vecteur)"])
        self.source_combo.currentIndexChanged.connect(self._on_source_changed)
        source_grid.addWidget(self.source_combo, 0, 1, 1, 2)

        self.items_list = QListWidget()
        self.items_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        source_grid.addWidget(self.items_list, 1, 0, 1, 3)

        files_row = QHBoxLayout()
        self.add_files_btn = QPushButton("Ajouter des fichiers…")
        self.add_files_btn.clicked.connect(self._add_files)
        self.clear_files_btn = QPushButton("Vider la liste")
        self.clear_files_btn.clicked.connect(self._clear_files)
        files_row.addWidget(self.add_files_btn)
        files_row.addWidget(self.clear_files_btn)
        files_row.addStretch(1)
        source_grid.addLayout(files_row, 2, 0, 1, 3)
        outer.addLayout(source_grid)

        # --- Référentiel --------------------------------------------------
        model_form = QFormLayout()
        self.model_combo = QComboBox()
        model_form.addRow("Référentiel :", self.model_combo)
        self.model_url_edit = QLineEdit()
        self.model_url_edit.setPlaceholderText("URL directe (si « URL personnalisée » sélectionnée)")
        model_form.addRow("URL personnalisée :", self.model_url_edit)
        outer.addLayout(model_form)
        self.reload_referentiels()

        # --- Paramètres -----------------------------------------------
        params_grid = QGridLayout()
        self.srs_edit = QLineEdit(DEFAULT_SRS)
        self.normalize_cb = QCheckBox("normalize")
        self.normalize_cb.setChecked(True)
        self.max_errors_sb = QSpinBox()
        self.max_errors_sb.setRange(0, 100000)
        self.max_errors_sb.setValue(DEFAULT_MAX_ERRORS)
        self.encoding_edit = QLineEdit(DEFAULT_ENCODING)
        self.plugins_edit = QLineEdit()
        self.plugins_edit.setPlaceholderText("plugin1, plugin2…")
        self.extra_edit = QLineEdit()
        self.extra_edit.setPlaceholderText('{"cle": "valeur"}')
        self.retention_sb = QSpinBox()
        self.retention_sb.setRange(1, 30)
        self.retention_sb.setValue(DEFAULT_RETENTION_DAYS)

        params_grid.addWidget(QLabel("SRS :"), 0, 0)
        params_grid.addWidget(self.srs_edit, 0, 1)
        params_grid.addWidget(QLabel("max-errors :"), 0, 2)
        params_grid.addWidget(self.max_errors_sb, 0, 3)
        params_grid.addWidget(QLabel("encoding :"), 1, 0)
        params_grid.addWidget(self.encoding_edit, 1, 1)
        params_grid.addWidget(self.normalize_cb, 1, 2)
        params_grid.addWidget(QLabel("plugins :"), 2, 0)
        params_grid.addWidget(self.plugins_edit, 2, 1)
        params_grid.addWidget(QLabel("rétention (j) :"), 2, 2)
        params_grid.addWidget(self.retention_sb, 2, 3)
        params_grid.addWidget(QLabel("extra (JSON) :"), 3, 0)
        params_grid.addWidget(self.extra_edit, 3, 1, 1, 3)
        outer.addLayout(params_grid)

        # --- Progression -------------------------------------------------
        progress_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.status_label = QLabel("Prêt.")
        progress_row.addWidget(self.progress_bar)
        progress_row.addWidget(self.status_label)
        outer.addLayout(progress_row)

        self.run_btn = QPushButton("Téléverser et lancer la validation")
        self.run_btn.clicked.connect(self._start_jobs)
        outer.addWidget(self.run_btn)

        self._on_source_changed(0)

    # ------------------------------------------------------------------
    def reload_referentiels(self) -> None:
        current_url = self.model_combo.currentData()
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for referentiel in self._referentiels_provider():
            self.model_combo.addItem(referentiel.display_label, referentiel.url_doc)
        self.model_combo.addItem("URL personnalisée…", "")
        if current_url:
            idx = self.model_combo.findData(current_url)
            if idx >= 0:
                self.model_combo.setCurrentIndex(idx)
        self.model_combo.blockSignals(False)

    def _on_source_changed(self, index: int) -> None:
        is_layers = index == 0
        self.add_files_btn.setVisible(not is_layers)
        self.clear_files_btn.setVisible(not is_layers)
        self.items_list.clear()
        if is_layers:
            for layer in QgsProject.instance().mapLayers().values():
                if isinstance(layer, QgsVectorLayer) and layer.isValid():
                    item = QListWidgetItem(layer.name())
                    item.setData(Qt.ItemDataRole.UserRole, ("layer", layer))
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked)
                    self.items_list.addItem(item)

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Ajouter des fichiers",
            PluginSettings.last_save_dir(),
            "ZIP / vecteur (*.zip *.gpkg *.shp *.geojson);;Tous les fichiers (*)",
        )
        for path in paths or []:
            item = QListWidgetItem(os.path.basename(path))
            item.setData(Qt.ItemDataRole.UserRole, ("file", path))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.items_list.addItem(item)

    def _clear_files(self) -> None:
        self.items_list.clear()

    def _resolve_model_url(self) -> str:
        data = self.model_combo.currentData()
        return data if data else self.model_url_edit.text().strip()

    def _checked_jobs(self) -> list[tuple]:
        jobs = []
        for i in range(self.items_list.count()):
            item = self.items_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                jobs.append(item.data(Qt.ItemDataRole.UserRole))
        return jobs

    # ------------------------------------------------------------------
    def _start_jobs(self) -> None:
        authcfg = PluginSettings.default_authcfg()
        if not authcfg:
            QMessageBox.warning(
                self, "Authentification requise", "Sélectionnez une configuration d'authentification dans l'onglet Paramètres."
            )
            return

        model_url = self._resolve_model_url()
        if not model_url:
            QMessageBox.warning(self, "Référentiel", "Sélectionnez un référentiel ou renseignez une URL personnalisée.")
            return

        jobs = self._checked_jobs()
        if not jobs:
            QMessageBox.information(self, "Validation", "Aucun élément coché.")
            return

        self._jobs = jobs
        self._job_index = 0
        self._auth_snapshot = authcfg
        self._model_url_snapshot = model_url
        self.run_btn.setEnabled(False)
        self._run_next_job()

    def _run_next_job(self) -> None:
        if self._job_index >= len(self._jobs):
            self.run_btn.setEnabled(True)
            self.status_label.setText("Terminé.")
            return

        kind, payload = self._jobs[self._job_index]
        label = payload.name() if kind == "layer" else os.path.basename(payload)
        self.status_label.setText(f"Préparation : {label}")
        self.progress_bar.setValue(0)

        # Cf. docstring du module : l'export d'une couche du PROJET doit
        # rester sur le thread GUI. Les fichiers/zips locaux, eux, seront
        # traités dans la tâche d'arrière-plan.
        prepared_zip_path = None
        owns_prepared_zip = False
        if kind == "layer":
            try:
                prepared_zip_path = layer_to_gpkg_zip(payload)
                owns_prepared_zip = True
            except GpfValidationError as exc:
                self.status_label.setText(f"{label} : échec de l'export — {exc}")
                self._job_index += 1
                self._run_next_job()
                return

        try:
            plugins = parse_plugins_field(self.plugins_edit.text())
            extra = {}
            extra_raw = self.extra_edit.text().strip()
            if extra_raw:
                try:
                    extra = json.loads(extra_raw)
                except json.JSONDecodeError as exc:
                    self.status_label.setText(f"Champ « extra » ignoré (JSON invalide) : {exc}")

            srs = self.srs_edit.text().strip()
            max_errors = self.max_errors_sb.value()
            normalize = self.normalize_cb.isChecked()
            encoding = self.encoding_edit.text().strip()
            retention = self.retention_sb.value()
            api_base = PluginSettings.api_base()
            authcfg = self._auth_snapshot
            model_url = self._model_url_snapshot

            def work(is_canceled, set_progress):
                if prepared_zip_path is not None:
                    zip_path = prepared_zip_path
                    owns_zip = owns_prepared_zip
                elif payload.lower().endswith(".zip"):
                    zip_path = payload
                    owns_zip = False
                else:
                    zip_path = vector_file_to_gpkg_zip(payload)
                    owns_zip = True

                client = ValidationApiClient(api_base=api_base, authcfg=authcfg)
                try:
                    return client.upload_and_start(
                        zip_path=zip_path,
                        model_url=model_url,
                        retention_days=retention,
                        srs=srs,
                        max_errors=max_errors,
                        normalize=normalize,
                        encoding=encoding,
                        plugins=plugins,
                        extra=extra,
                        progress_cb=lambda sent, total: set_progress((sent * 100.0 / total) if total > 0 else 0.0),
                        is_canceled_cb=is_canceled,
                    )
                finally:
                    if owns_zip:
                        cleanup_temp_zip(zip_path)

            def on_success(result):
                self.status_label.setText(f"{label} : validation démarrée (validationID={result.validation_id}).")
                self.progress_bar.setValue(100)
                self._job_index += 1
                self._run_next_job()

            def on_error(exc):
                self.status_label.setText(f"{label} : échec — {exc}")
                self._job_index += 1
                self._run_next_job()

            run_in_background(
                f"Envoi vers la Géoplateforme : {label}",
                work,
                on_success,
                on_error,
                on_progress=lambda p: self.progress_bar.setValue(int(p)),
            )
        except Exception:
            if owns_prepared_zip and prepared_zip_path:
                cleanup_temp_zip(prepared_zip_path)
            raise
