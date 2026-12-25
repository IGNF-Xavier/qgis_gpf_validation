"""Test de bout en bout du plugin dans un QGIS sans interface, contre un faux serveur.

Couvre les algorithmes, les trois modèles et les boutons de la fenêtre. Profil, réglages et
authentification jetables : rien n'est écrit dans le QGIS de l'utilisateur. Une seule vérification
a besoin d'Internet (le référentiel par défaut des modèles).

    python-qgis tests/qgis/bout_en_bout.py . <dossier de travail>
"""

import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
REPO, WORK = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
sys.path.insert(0, REPO)
os.makedirs(WORK, exist_ok=True)
profile = tempfile.mkdtemp(prefix="profil_", dir=WORK)
os.environ["QGIS_CUSTOM_CONFIG_PATH"] = profile
os.environ["QGIS_AUTH_DB_DIR_PATH"] = profile

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsProcessingFeedback, QgsProject, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication, QEventLoop, QSettings, QTimer  # noqa: E402

QCoreApplication.setOrganizationName("gpf_smoke")
QCoreApplication.setApplicationName("gpf_smoke")
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, profile)
app = QgsApplication([], True, profile)
app.initQgis()

REQUESTS = []
STATE = {"status": "progress"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, payload=None, body=None, ctype="application/json"):
        data = body if body is not None else (b"" if payload is None else json.dumps(payload).encode())
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _record(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        REQUESTS.append((self.command, self.path, dict(self.headers), body))
        return body

    def _summary(self, **extra):
        return {"validationID": "v1", "status": STATE["status"], "dataset_name": "PointLeveReseaux.zip",
                "created": "2026-12-23T10:00:00Z", "arguments": {"normalize": True, "srs": "EPSG:2154"}, **extra}

    def do_GET(self):
        self._record()
        path = self.path.split("?")[0]
        if path == "/model.json":
            self._send(200, {"name": "factice", "files": [{"name": "F"}]})
        elif path == "/api/validations":
            self._send(200, {"validations": [self._summary()], "links": [{"rel": "next"}]})
        elif path == "/api/validations/v1":
            results = [{"code": "ATTRIBUTE_UNEXPECTED_NULL", "level": "ERROR", "message": "é", "file": "a"}]
            done = STATE["status"] == "success"
            if STATE.get("bad_results"):
                results = {"array": True, "node_type": "ARRAY"}
            self._send(200, self._summary(**({"results": results, "finished": "2026-12-23T10:01:00Z"} if done else {})))
        elif path.endswith("/results.csv"):
            if STATE.get("bad_results"):
                self._send(200, body=b"code,level,message\nDEPUIS_CSV,ERROR,m\n", ctype="text/csv")
                return
            if STATE.get("report_broken"):
                self._send(500, {"detail": "Erreur lors de la conversion des résultats"})
                return
            self._send(200, body=b"code;level\nX;ERROR\n", ctype="text/csv")
        elif path.endswith("/logs"):
            self._send(200, ["début", "fin"])
        elif path.endswith(("/files/source", "/files/normalized")):
            self._send(200, body=b"PK-factice", ctype="application/zip")
        else:
            self._send(404, {"detail": "inconnu"})

    def do_POST(self):
        self._record()
        if self.path.startswith("/api/validations?"):
            self._send(201, self._summary())
        elif self.path.endswith("/abort"):
            self._send(204)
        else:
            self._send(404, {"detail": "inconnu"})

    def do_PATCH(self):
        self._record()
        self._send(200, self._summary())

    def do_DELETE(self):
        self._record()
        self._send(204)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
ROOT = f"http://127.0.0.1:{server.server_address[1]}"

from gpf_validation.core import export  # noqa: E402
from gpf_validation.core.api_client import ValidationApiClient  # noqa: E402
from gpf_validation.core.settings import PluginSettings  # noqa: E402
from gpf_validation.processing_provider.provider import GpfValidationProvider  # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    print(("OK    " if condition else "ECHEC ") + label + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


PluginSettings.set_api_base(f"{ROOT}/api")
provider = GpfValidationProvider()
app.processingRegistry().addProvider(provider)
algorithms = {a.name(): a for a in provider.algorithms()}
models = {"valider_archive", "valider_couche", "valider_fichier"}
check("10 algorithmes et 3 modèles enregistrés", len(algorithms) == 13 and models <= set(algorithms), sorted(algorithms))

layer = QgsVectorLayer("Point?crs=EPSG:2154&field=nom:string", "PointLeveReseaux", "memory")
feature = QgsFeature(layer.fields())
feature.setGeometry(QgsGeometry.fromWkt("POINT(700000 6600000)"))
feature["nom"] = "essai"
layer.dataProvider().addFeature(feature)
QgsProject.instance().addMapLayer(layer)

import zipfile  # noqa: E402

from osgeo import ogr  # noqa: E402

for fmt, ext in (("GML", ".gml"), ("GeoPackage", ".gpkg"), ("Shapefile", ".shp")):
    archive = export.layer_to_zip(layer, fmt)
    zf = zipfile.ZipFile(archive)
    names = zf.namelist()
    target = tempfile.mkdtemp(dir=WORK)
    zf.extractall(target)
    zf.close()
    dataset = ogr.Open(os.path.join(target, "PointLeveReseaux" + ext))
    lyr = dataset.GetLayer(0) if dataset else None
    check(f"export couche {fmt} : table et contenu",
          lyr is not None and lyr.GetName() == "PointLeveReseaux" and lyr.GetFeatureCount() == 1
          and archive.endswith("PointLeveReseaux.zip"), (names, lyr and lyr.GetName()))
    dataset = lyr = None
    export.cleanup_temp_zip(archive)

# Fichier à deux tables : aucune ne doit se perdre.
source = os.path.join(tempfile.mkdtemp(dir=WORK), "deux tables.gpkg")
ds = ogr.GetDriverByName("GPKG").CreateDataSource(source)
for name in ("ZONE_URBA", "DOC_URBA"):
    table = ds.CreateLayer(name, geom_type=ogr.wkbPoint)
    feat = ogr.Feature(table.GetLayerDefn())
    feat.SetGeometry(ogr.CreateGeometryFromWkt("POINT(1 2)"))
    table.CreateFeature(feat)
ds = feat = table = None
for fmt, ext in (("GML", ".gml"), ("GeoPackage", ".gpkg"), ("Shapefile", ".shp")):
    archive = export.vector_file_to_zip(source, fmt)
    zf = zipfile.ZipFile(archive)
    names = zf.namelist()
    target = tempfile.mkdtemp(dir=WORK)
    zf.extractall(target)
    zf.close()
    tables = set()
    for n in names:
        if n.lower().endswith(ext):
            ds = ogr.Open(os.path.join(target, n))
            tables |= {ds.GetLayer(i).GetName() for i in range(ds.GetLayerCount())}
            ds = None
    check(f"fichier à deux tables en {fmt}", tables == {"ZONE_URBA", "DOC_URBA"}, (names, tables))
    export.cleanup_temp_zip(archive)
check("le fichier source est intact", os.path.isfile(source))

archive = export.layer_to_zip(layer)
client = ValidationApiClient(f"{ROOT}/api")
REQUESTS.clear()
result = client.upload_and_start(archive, f"{ROOT}/model.json", 3, "EPSG:2154", 10, True, "UTF-8", plugins=["CNIG"])
verbs = [(m, p) for m, p, _h, _b in REQUESTS]
check("envoi : modèle puis POST puis PATCH",
      verbs == [("GET", "/model.json"), ("POST", "/api/validations?retention=3"), ("PATCH", "/api/validations/v1")], verbs)
upload = REQUESTS[1]
check("envoi : multipart avec le nom de fichier",
      b'name="file"; filename="PointLeveReseaux.zip"' in upload[3] and b"PK\x03\x04" in upload[3])
sent = json.loads(REQUESTS[2][3])
check("lancement : corps JSON conforme", sent["plugins"] == "CNIG" and sent["model"].endswith("/model.json"), sent)
export.cleanup_temp_zip(archive)
check("nettoyage du dossier temporaire", not os.path.exists(os.path.dirname(archive)))

REQUESTS.clear()
page = client.list_page(status="progress")
check("liste : statut en majuscules et page suivante", page.has_next and "status=PROGRESS" in REQUESTS[0][1])
client.abort_validation("v1")
client.delete_validation("v1")
check("annulation et suppression",
      [(r[0], r[1]) for r in REQUESTS[1:]] == [("POST", "/api/validations/v1/abort"), ("DELETE", "/api/validations/v1")])

sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()

# Les algorithmes exigent un authcfg : un client sans authentification est substitué.
from gpf_validation.processing_provider.algorithms import base  # noqa: E402

base.GpfAlgorithmBase.build_client = lambda self, parameters, context: ValidationApiClient(f"{ROOT}/api")
feedback = QgsProcessingFeedback()


def run(name, params):
    params = {"AUTH_CONFIG": "test000", **params}
    try:
        return processing.run(f"gpf_validation:{name}", params, feedback=feedback)
    except Exception as exc:  # noqa: BLE001
        check(f"algorithme {name}", False, exc)
        return {}


STATE["status"] = "success"
out = run("geopf_upload_validate_from_layer", {"LAYER": layer, "MODEL_SOURCE": 1, "MODEL_URL": f"{ROOT}/model.json"})
check("algo envoi d'une couche", out.get("OUT_VALIDATION_ID") == "v1", out)
out = run("geopf_get_validation", {"VALIDATION_ID": "v1", "WAIT": True})
check("algo consultation", out.get("OUT_STATUS") == "SUCCESS" and out.get("OUT_ERROR_COUNT") == 1, out)
out = run("geopf_list_validations", {"INCLUDE_DETAILS": True, "EXPORT_CSV": os.path.join(WORK, "liste.csv")})
check("algo liste + CSV", "v1" in out.get("OUT_LIST_JSON", ""), out)
targets = {k: os.path.join(WORK, v) for k, v in
           (("SAVE_REPORT_CSV", "r.csv"), ("SAVE_SOURCE_FILE", "s.zip"), ("SAVE_NORMALIZED_FILE", "n.zip"))}
out = run("geopf_download_validation_outputs",
          {"VALIDATION_ID": "v1", "DOWNLOAD_REPORT": True, "DOWNLOAD_SOURCE": True, "DOWNLOAD_NORMALIZED": True, **targets})
check("algo téléchargements", all(os.path.getsize(p) > 0 for p in targets.values() if os.path.exists(p))
      and all(os.path.exists(p) for p in targets.values()), out)
# Rapport en erreur côté service : la source et la donnée normalisée doivent arriver quand même.
STATE["report_broken"] = True
for path in targets.values():
    os.remove(path)
try:
    processing.run("gpf_validation:geopf_download_validation_outputs",
                   {"AUTH_CONFIG": "test000", "VALIDATION_ID": "v1", "DOWNLOAD_REPORT": True,
                    "DOWNLOAD_SOURCE": True, "DOWNLOAD_NORMALIZED": True, **targets}, feedback=feedback)
    check("rapport en erreur : l'algorithme le signale", False, "aucune exception")
except Exception as exc:  # noqa: BLE001
    check("rapport en erreur : l'algorithme le signale", "rapport" in str(exc), exc)
check("rapport en erreur : source et normalisé enregistrés",
      os.path.exists(targets["SAVE_SOURCE_FILE"]) and os.path.exists(targets["SAVE_NORMALIZED_FILE"])
      and not os.path.exists(targets["SAVE_REPORT_CSV"]))
STATE["report_broken"] = False

# Liste des messages inexploitable : le nombre d'erreurs est inconnu, pas nul.
STATE["bad_results"] = True
out = run("geopf_get_validation", {"VALIDATION_ID": "v1", "WAIT": False})
check("messages illisibles : lus dans le CSV", out.get("OUT_ERROR_COUNT") == 1, out)
STATE["bad_results"] = False

out = run("geopf_download_validation_logs", {"VALIDATION_ID": "v1", "SAVE_LOGS_FILE": os.path.join(WORK, "l.txt")})
check("algo logs", out.get("OUT_LINE_COUNT") == 2, out)
out = run("geopf_abort_validation", {"VALIDATION_ID": "v1", "CONFIRM": True})
check("algo annulation", "annulée" in out.get("OUT_MESSAGE", ""), out)
out = run("geopf_delete_validation_data", {"VALIDATION_ID": "v1", "CONFIRM_DELETE": True})
check("algo suppression", "supprimée" in out.get("OUT_MESSAGE", ""), out)
out = run("geopf_fetch_referentiels_catalog", {"FAMILY": "PLU", "OUT_CSV": os.path.join(WORK, "cat.csv")})
check("algo catalogue", out.get("OUT_COUNT") == 5, out)

# --- Interface ------------------------------------------------------------
from qgis.PyQt.QtCore import Qt  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow, QMessageBox  # noqa: E402

from gpf_validation.gui.details_dialog import ValidationDetailsDialog  # noqa: E402
from gpf_validation.gui.main_dialog import GpfValidationDialog  # noqa: E402
from gpf_validation.plugin import GpfValidationPlugin  # noqa: E402,F401


class FakeIface:
    def __init__(self):
        self.window = QMainWindow()

    def mainWindow(self):
        return self.window


def pump(condition, timeout_ms=15000):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: loop.quit() if condition() else None)
    timer.start(50)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    timer.stop()
    return condition()


dialog = GpfValidationDialog(FakeIface())
tab = dialog.validate_tab
check("fenêtre : référentiels chargés", tab.model_combo.count() > 100, tab.model_combo.count())
tab.model_combo.setCurrentIndex(tab.model_combo.findText("CNIG PLU 2024"))
check("choix d'un PLU : URL et plugin CNIG renseignés",
      "cnig_PLU_2024" in tab.model_url_edit.text() and tab.plugins_edit.text() == "CNIG")

# Envoi depuis l'interface : un succès puis un échec, qui doit rester visible.
tab._warn = lambda *a: FAILURES.append(f"avertissement inattendu {a}")
# Connexion de l'extension officielle : retrouvée même si le réglage du plugin est périmé.
from qgis.core import QgsAuthMethodConfig, QgsSettings  # noqa: E402

check("sans configuration : aucune", PluginSettings.default_authcfg() == "", PluginSettings.default_authcfg())
manager = QgsApplication.authManager()
manager.setMasterPassword("mot-de-passe-de-test", True)
official = QgsAuthMethodConfig("Basic")
official.setName("factice")
official.setConfig("username", "u")
official.setConfig("password", "p")
stored = manager.storeAuthenticationConfig(official)
official = stored[1] if isinstance(stored, tuple) else official
QgsSettings().setValue("Géoplateforme/qgis_auth_id", official.id())
PluginSettings.set_default_authcfg("perime0")
check("réglage périmé : la connexion officielle est utilisée",
      bool(official.id()) and PluginSettings.default_authcfg() == official.id(), (official.id(), PluginSettings.default_authcfg()))
# Algorithme sans paramètre d'authentification.
try:
    listed = processing.run("gpf_validation:geopf_list_validations", {}, feedback=feedback)
    check("algo sans authcfg indiqué", "v1" in listed.get("OUT_LIST_JSON", ""), listed)
except Exception as exc:  # noqa: BLE001
    check("algo sans authcfg indiqué", False, exc)
import gpf_validation.gui.tabs.referentiels_tab as rt  # noqa: E402
import gpf_validation.gui.tabs.validate_tab as vt  # noqa: E402
import gpf_validation.gui.tabs.validations_tab as lt  # noqa: E402

LAUNCHED = []
for module in (vt, lt, rt):
    def spy(name, *args, _real=module.run_algorithm, **kwargs):
        LAUNCHED.append(name)
        return _real(name, *args, **kwargs)

    module.run_algorithm = spy
tab.model_combo.setCurrentIndex(tab.model_combo.count() - 1)
tab.model_url_edit.setText(f"{ROOT}/model.json")
tab.items_list.item(0).setCheckState(Qt.CheckState.Checked)
tab._start_jobs()
check("envoi depuis l'interface (QgsTask)", pump(lambda: tab.run_btn.isEnabled()) and "✓" in tab.log_view.toPlainText(),
      tab.log_view.toPlainText())
tab.model_url_edit.setText(f"{ROOT}/absent.json")
tab._start_jobs()
check("échec d'envoi visible dans le compte rendu",
      pump(lambda: tab.run_btn.isEnabled()) and "✗" in tab.log_view.toPlainText() and "1 échec" in tab.status_label.text(),
      (tab.status_label.text(), tab.log_view.toPlainText()))

listing = dialog.validations_tab
listing.list_validations()
check("liste depuis l'interface", pump(lambda: listing.table.rowCount() == 1), listing.status_label.text())
listing.table.selectRow(0)
check("boutons : terminée", listing.logs_btn.isEnabled() and not listing.abort_btn.isEnabled())
STATE["status"] = "progress"
listing.list_validations()
pump(lambda: listing.table.item(0, 0) is not None and listing.table.item(0, 0).text() == "En cours")
listing.table.selectRow(0)
check("boutons : en cours", listing.abort_btn.isEnabled() and not listing.logs_btn.isEnabled()
      and not listing.report_cb.isEnabled())

STATE["status"] = "success"
# Détail, logs, téléchargements, annulation, suppression : depuis les boutons.
from qgis.PyQt.QtWidgets import QFileDialog  # noqa: E402

listing.list_validations()
pump(lambda: listing.table.item(0, 0) is not None and listing.table.item(0, 0).text() == "Terminée")
listing.table.selectRow(0)
SHOWN = []
lt.ValidationDetailsDialog.exec = lambda self: SHOWN.append(self.table.rowCount())
listing._show_details()
check("bouton Détails : messages relus depuis l'algorithme", pump(lambda: SHOWN == [1]), (SHOWN, listing.status_label.text()))

logs_path = os.path.join(WORK, "ui_logs.txt")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (logs_path, ""))
listing.table.selectRow(0)
listing._download_logs()
check("bouton Logs", pump(lambda: "2 ligne(s)" in listing.status_label.text()) and os.path.exists(logs_path),
      listing.status_label.text())

folder = tempfile.mkdtemp(dir=WORK)
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: folder)
listing.report_cb.setChecked(True)
listing.source_cb.setChecked(True)
listing.normalized_cb.setChecked(True)
listing._download_outputs()
check("bouton Télécharger : trois fichiers",
      pump(lambda: listing.status_label.text().count("Enregistré") == 3) and len(os.listdir(folder)) == 3,
      (listing.status_label.text(), os.listdir(folder)))
STATE["report_broken"] = True
for name in os.listdir(folder):
    os.remove(os.path.join(folder, name))
listing._download_outputs()
check("bouton Télécharger : rapport en panne, le reste arrive et l'échec est affiché",
      pump(lambda: "Échec" in listing.status_label.text()) and listing.status_label.text().count("Enregistré") == 2
      and len(os.listdir(folder)) == 2, listing.status_label.text())
STATE["report_broken"] = False

listing._confirm = lambda *a: True
for label, method, expected in (("Annuler", listing._abort_selected, "geopf_abort_validation"),
                                ("Supprimer", listing._delete_selected, "geopf_delete_validation_data")):
    STATE["status"] = "progress" if label == "Annuler" else "success"
    listing.list_validations()
    pump(lambda: listing.list_btn.isEnabled())
    listing.table.selectRow(0)
    REQUESTS.clear()
    del LAUNCHED[:]
    method()
    check(f"bouton {label}", pump(lambda: "geopf_list_validations" in LAUNCHED and listing.list_btn.isEnabled())
          and LAUNCHED[0] == expected and REQUESTS[0][0] in ("POST", "DELETE"), (LAUNCHED, listing.status_label.text()))

STATE["status"] = "success"
detail = ValidationApiClient(f"{ROOT}/api").get_validation("v1")
details = ValidationDetailsDialog(detail, dialog)
check("fenêtre de détail", details.table.rowCount() == 1)

refs = dialog.referentiels_tab
refs.search_edit.setText("SUP PM1 2016")
visible = [r for r in range(refs.table.rowCount()) if not refs.table.isRowHidden(r)]
check("filtre du catalogue", 1 <= len(visible) <= 3, len(visible))
_ = QMessageBox

import gpf_validation.processing_provider.algorithms.fetch_referentiels_catalog as fc  # noqa: E402

fc.fetch_gpu_model_names = lambda: ["cnig_PLU_2099"]
refs.search_edit.clear()
del LAUNCHED[:]
refs._refresh_remote()
check("bouton Actualiser : passe par l'algorithme",
      pump(lambda: "1 modèle(s)" in refs.status_label.text()) and LAUNCHED == ["geopf_fetch_referentiels_catalog"]
      and any("PLU 2099" in r.display_label or "PLU_2099" in r.url_doc for r in refs.referentiels()),
      (refs.status_label.text(), LAUNCHED))

# Envois depuis la fenêtre : une couche, une archive, un fichier vecteur.
tab.model_combo.setCurrentIndex(tab.model_combo.count() - 1)
tab.model_url_edit.setText(f"{ROOT}/model.json")
archive_path = export.layer_to_zip(layer)
for label, items, expected in (
    ("couche", [("PointLeveReseaux", ("layer", layer.id()))], "geopf_upload_validate_from_layer"),
    ("archive", [("a.zip", ("file", archive_path))], "geopf_upload_validate_from_zip"),
    ("fichier", [("s.gpkg", ("file", source))], "geopf_upload_validate_from_vectorfile"),
):
    tab.source_combo.setCurrentIndex(1)
    tab.items_list.clear()
    for text, data in items:
        tab._append_item(text, data, True)
    tab.plugins_edit.setText("")
    REQUESTS.clear()
    del LAUNCHED[:]
    tab._start_jobs()
    done = pump(lambda: tab.run_btn.isEnabled())
    sent = [json.loads(r[3]) for r in REQUESTS if r[0] == "PATCH"]
    check(f"envoi {label} depuis la fenêtre via {expected}",
          done and LAUNCHED == [expected] and "✓" in tab.log_view.toPlainText() and len(sent) == 1
          and not sent[0].get("plugins"), (LAUNCHED, tab.log_view.toPlainText(), sent))

# Modèles ----------------------------------------------------------------
model = app.processingRegistry().algorithmById("gpf_validation:valider_archive")
print("      sorties du modèle :", [p.name() for p in model.destinationParameterDefinitions()])
NAMES = {p.description(): p.name() for p in model.destinationParameterDefinitions()}


def run_model(name, source_value, tag, **extra):
    definition = app.processingRegistry().algorithmById(f"gpf_validation:{name}")
    outputs = {p.name(): os.path.join(WORK, f"{tag}_{index}{os.path.splitext(p.defaultFileExtension())[0] and ''}."
                                      f"{p.defaultFileExtension()}")
               for index, p in enumerate(definition.destinationParameterDefinitions())}
    for path in outputs.values():
        if os.path.exists(path):
            os.remove(path)
    log = QgsProcessingFeedback()
    params = {"source": source_value, "referentiel": f"{ROOT}/model.json", **extra, **outputs}
    try:
        result, error = processing.run(f"gpf_validation:{name}", params, feedback=log), ""
    except Exception as exc:  # noqa: BLE001
        result, error = {}, str(exc)
    written = sorted(os.path.splitext(p)[1] for p in outputs.values() if os.path.exists(p))
    return result, error + " " + log.textLog(), written


STATE["status"] = "success"
for name, value, extra in (("valider_archive", archive_path, {}), ("valider_couche", layer.id(), {"format": 0}),
                           ("valider_fichier", source, {"format": 1})):
    result, log, written = run_model(name, value, name, **extra)
    check(f"modèle {name} : journal, rapport et donnée normalisée",
          written == [".csv", ".txt", ".zip"] and "validationID=v1" in log, (written, log[-600:]))
    check(f"modèle {name} : avertit des erreurs", "a relevé 1 erreur(s)" in log, log[-600:])

# Sans référentiel (appel par script) : celui par défaut du modèle doit partir.
for tag, extra in (("par défaut", None),):
    REQUESTS.clear()
    log = QgsProcessingFeedback()
    params = {"source": archive_path, **({} if extra is None else {"referentiel": extra}),
              **{p.name(): os.path.join(WORK, f"{tag}_{p.name()}.{p.defaultFileExtension()}")
                 for p in model.destinationParameterDefinitions()}}
    try:
        processing.run("gpf_validation:valider_archive", params, feedback=log)
    except Exception as exc:  # noqa: BLE001
        log.pushInfo(str(exc))
    sent = [json.loads(r[3]) for r in REQUESTS if r[0] == "PATCH"]
    check(f"modèle : référentiel {tag}, PCRS envoyé",
          len(sent) == 1 and sent[0]["model"].endswith("CNIG_PCRS_v2.0/document.json"), (sent, log.textLog()[-400:]))
STATE["status"] = "failure"
result, log, written = run_model("valider_archive", archive_path, "echec")
check("modèle : échec du traitement signalé, journal conservé",
      "La validation v1 n'a pas abouti (FAILURE)" in log and written == [".txt"], (written, log[-600:]))
STATE["status"] = "progress"
result, log, written = run_model("valider_archive", archive_path, "delai", attente=60)
check("modèle : délai dépassé signalé", "suivez la validation v1" in log and written == [], (written, log[-600:]))
STATE["status"] = "success"
export.cleanup_temp_zip(archive_path)

server.shutdown()
print("ECHECS :", FAILURES if FAILURES else "aucun")
sys.stdout.flush()
os._exit(1 if FAILURES else 0)
