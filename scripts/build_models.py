#!/usr/bin/env python3
"""Génère les modèles Processing (`.model3`) livrés avec le plugin.

À lancer avec le Python de QGIS, depuis la racine du dépôt :

    python-qgis scripts/build_models.py

Les modèles sont écrits dans `gpf_validation/models/` ; le plugin les ajoute à son
fournisseur Processing. Modifier ce script plutôt que les fichiers, puis régénérer.
Avec `--images`, dessine aussi le schéma de chaque modèle dans `docs/images/`.
"""

from __future__ import annotations

import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qgis.analysis import QgsNativeAlgorithms  # noqa: E402
from qgis.core import (  # noqa: E402
    QgsApplication,
    QgsProcessingModelAlgorithm,
    QgsProcessingModelChildAlgorithm,
    QgsProcessingModelChildDependency,
    QgsProcessingModelChildParameterSource,
    QgsProcessingModelOutput,
    QgsProcessingModelParameter,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFile,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
    QgsProcessingParameterVectorLayer,
)
from qgis.PyQt.QtCore import QPointF  # noqa: E402

MODELS_DIR = os.path.join(REPO_ROOT, "gpf_validation", "models")
GROUP = "Géoplateforme – Modèles"
PREFIX = "gpf_validation:"
PCRS_URL = (
    "https://ignf.github.io/validator/validator-core/src/test/resources/config-json/CNIG_PCRS_v2.0/document.json"
)
TIMEOUT_DEFAULT = 1800

static = QgsProcessingModelChildParameterSource.fromStaticValue
from_param = QgsProcessingModelChildParameterSource.fromModelParameter
from_child = QgsProcessingModelChildParameterSource.fromChildOutput
from_expression = QgsProcessingModelChildParameterSource.fromExpression

SOURCES = {
    "valider_archive": {
        "title": "Valider une archive et récupérer les résultats",
        "algorithm": "geopf_upload_validate_from_zip",
        "key": "ZIP_FILE",
        "input": lambda: QgsProcessingParameterFile(
            "source", "Archive à valider", fileFilter="Archives (*.zip *.7z *.tar *.tar.gz)"
        ),
        "what": "une archive prête à l'envoi (document complet : tables et pièces)",
        "format": False,
    },
    "valider_couche": {
        "title": "Valider une couche du projet et récupérer les résultats",
        "algorithm": "geopf_upload_validate_from_layer",
        "key": "LAYER",
        "input": lambda: QgsProcessingParameterVectorLayer("source", "Couche à valider"),
        "what": "une couche vecteur du projet (la table envoyée porte le nom de la couche)",
        "format": True,
    },
    "valider_fichier": {
        "title": "Valider un fichier vecteur et récupérer les résultats",
        "algorithm": "geopf_upload_validate_from_vectorfile",
        "key": "VECTOR_FILE",
        "input": lambda: QgsProcessingParameterFile("source", "Fichier vecteur à valider"),
        "what": "un fichier vecteur lisible par GDAL/OGR, avec toutes ses tables",
        "format": True,
    },
}


def build(name: str, spec: dict) -> QgsProcessingModelAlgorithm:
    model = QgsProcessingModelAlgorithm()
    model.setName(name)
    model.setGroup(GROUP)

    helps = {}

    def add_input(definition, text, row):
        definition.setHelp(text)
        parameter = QgsProcessingModelParameter(definition.name())
        parameter.setPosition(QPointF(130, 70 + 80 * row))
        model.addModelParameter(definition, parameter)
        helps[definition.name()] = text

    add_input(spec["input"](), "Ce qui est envoyé : " + spec["what"] + ".", 0)
    add_input(
        QgsProcessingParameterString("referentiel", "Référentiel (nom de modèle ou URL)", PCRS_URL),
        "Nom d'un modèle du validateur (ex. cnig_PLU_2024) ou URL de son fichier JSON. Par défaut : CNIG PCRS v2.0.",
        1,
    )
    add_input(
        QgsProcessingParameterString("srs", "Système de coordonnées des données", "EPSG:2154"),
        "Doit correspondre aux données envoyées : elles ne sont pas reprojetées.",
        2,
    )
    if spec["format"]:
        add_input(
            QgsProcessingParameterEnum("format", "Format d'envoi", ["GML", "GeoPackage", "Shapefile"], defaultValue=0),
            "GML par défaut. Voir la documentation pour les limites de chaque format.",
            3,
        )
    add_input(
        QgsProcessingParameterNumber(
            "attente", "Attente maximale du traitement (secondes)",
            QgsProcessingParameterNumber.Type.Integer, TIMEOUT_DEFAULT, False, 60,
        ),
        "Le modèle attend la fin du contrôle par la Géoplateforme, qui peut durer plus de dix minutes.",
        4,
    )

    labels = {}

    def add_child(child_id, algorithm, label, sources, row, after=()):
        child = QgsProcessingModelChildAlgorithm(algorithm)
        assert child.algorithm() is not None, algorithm
        labels[child_id] = label
        child.setChildId(child_id)
        child.setDescription(label)
        for key, value in sources.items():
            child.addParameterSources(key, value if isinstance(value, list) else [value])
        child.setDependencies([QgsProcessingModelChildDependency(other) for other in after])
        child.setPosition(QPointF(480, 70 + 100 * row))
        model.addChildAlgorithm(child)

    def var(child_id, output):
        """Variable d'expression d'une sortie d'étape : QGIS la nomme d'après le libellé de l'étape."""
        name = re.sub(r"[\s'\"():.]", "_", f"{labels[child_id]}_{output}")
        return f"var('{name}')"

    upload = {
        spec["key"]: from_param("source"),
        "MODEL_SOURCE": static(1),
        # Une expression : appelé par script sans référentiel, un modèle ne reprend pas de lui-même
        # la valeur par défaut de son paramètre.
        "MODEL_URL": from_expression(f"coalesce(@referentiel, '{PCRS_URL}')"),
        "SRS": from_param("srs"),
    }
    if spec["format"]:
        upload["FORMAT"] = from_param("format")
    add_child("envoi", PREFIX + spec["algorithm"], "1. Envoyer et lancer la validation", upload, 0)
    add_child(
        "suivi", PREFIX + "geopf_get_validation", "2. Attendre la fin du contrôle",
        {"VALIDATION_ID": from_child("envoi", "OUT_VALIDATION_ID"), "WAIT": static(True), "TIMEOUT": from_param("attente")},
        1,
    )
    identifier = var("envoi", "OUT_VALIDATION_ID")
    status = var("suivi", "OUT_STATUS")
    errors = var("suivi", "OUT_ERROR_COUNT")
    add_child(
        "delai", "native:raiseexception", "Arrêt si le délai est dépassé",
        {
            "MESSAGE": from_expression(
                "concat('Le contrôle n''est pas terminé. Augmentez l''attente, ou suivez la validation ', "
                f"{identifier}, ' dans la fenêtre du plugin.')"
            ),
            "CONDITION": static(f"NOT {var('suivi', 'OUT_FINISHED')}"),
        },
        2, after=["suivi"],
    )
    add_child(
        "journal", PREFIX + "geopf_download_validation_logs", "3. Enregistrer le journal",
        {"VALIDATION_ID": from_child("envoi", "OUT_VALIDATION_ID")}, 3, after=["delai"],
    )
    add_child(
        "echec", "native:raiseexception", "Arrêt si le traitement a échoué",
        {
            "MESSAGE": from_expression(
                f"concat('La validation ', {identifier}, ' n''a pas abouti (', {status}, "
                f"'). Consultez le journal : ', {var('journal', 'OUT_LOGS_PATH')})"
            ),
            "CONDITION": static(f"{status} <> 'SUCCESS'"),
        },
        4, after=["journal"],
    )
    add_child(
        "resultats", PREFIX + "geopf_download_validation_outputs", "4. Télécharger le rapport et la donnée normalisée",
        {
            "VALIDATION_ID": from_child("envoi", "OUT_VALIDATION_ID"),
            "DOWNLOAD_REPORT": static(True),
            "DOWNLOAD_NORMALIZED": static(True),
        },
        5, after=["echec"],
    )
    add_child(
        "erreurs", "native:raisewarning", "Avertissement s'il y a des erreurs",
        {
            "MESSAGE": from_expression(
                f"concat('La validation a relevé ', to_int({errors}), ' erreur(s) : ouvrez le rapport.')"
            ),
            "CONDITION": static(f"{errors} > 0"),
        },
        6, after=["resultats"],
    )
    add_child(
        "inconnu", "native:raisewarning", "Avertissement si les erreurs sont inconnues",
        {
            "MESSAGE": static("Le service n'a pas transmis la liste des messages : ouvrez le rapport."),
            "CONDITION": static(f"{errors} < 0"),
        },
        7, after=["resultats"],
    )

    def add_output(child_id, child_output, key, title, row):
        output = QgsProcessingModelOutput(title, title)
        output.setChildId(child_id)
        output.setChildOutputName(child_output)
        output.setDescription(title)
        output.setPosition(QPointF(830, 70 + 100 * row))
        child = model.childAlgorithm(child_id)
        outputs = child.modelOutputs()
        outputs[key] = output
        child.setModelOutputs(outputs)

    add_output("journal", "SAVE_LOGS_FILE", "journal", "Journal du traitement", 3)
    add_output("resultats", "SAVE_REPORT_CSV", "rapport", "Rapport de validation (CSV)", 4)
    add_output("resultats", "SAVE_NORMALIZED_FILE", "normalise", "Donnée normalisée (ZIP)", 5)
    model.updateDestinationParameters()

    model.setHelpContent({
        **helps,
        "ALG_DESC": (
            f"{spec['title']}.\n\n"
            f"Envoie {spec['what']} à l'API Validation de la Géoplateforme, attend la fin du contrôle, puis "
            "enregistre le journal, le rapport CSV et la donnée normalisée.\n\n"
            "Le modèle s'arrête en erreur si le délai est dépassé ou si le traitement échoue ; il avertit "
            "quand le rapport contient des erreurs. « Terminée » ne veut pas dire « conforme ».\n\n"
            "Il utilise la connexion du plugin ou de l'extension « Géoplateforme »."
        ),
        "ALG_CREATOR": "IGNF-Xavier",
        "ALG_HELP_CREATOR": "IGNF-Xavier",
    })
    return model


def draw(model: QgsProcessingModelAlgorithm, path: str) -> None:
    """Schéma du modèle tel que le montre le modeleur graphique."""
    from processing.modeler.ModelerScene import ModelerScene
    from qgis.core import QgsProcessingContext
    from qgis.PyQt.QtCore import QRectF
    from qgis.PyQt.QtGui import QColor, QImage, QPainter

    scene = ModelerScene()
    scene.setModel(model)
    scene.createItems(model, QgsProcessingContext())
    area = scene.itemsBoundingRect().adjusted(-20, -20, 20, 20)
    image = QImage(int(area.width()), int(area.height()), QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scene.render(painter, QRectF(image.rect()), area)
    painter.end()
    image.save(path)


def main() -> int:
    app = QgsApplication([], True)
    app.initQgis()
    registry = QgsApplication.processingRegistry()
    native = QgsNativeAlgorithms()
    registry.addProvider(native)
    from gpf_validation.processing_provider.provider import GpfValidationProvider

    provider = GpfValidationProvider()
    registry.addProvider(provider)

    os.makedirs(MODELS_DIR, exist_ok=True)
    for name, spec in SOURCES.items():
        model = build(name, spec)
        ok, issues = model.validate()
        if not ok:
            print(name, "invalide :", issues)
            return 1
        path = os.path.join(MODELS_DIR, f"{name}.model3")
        assert model.toFile(path), path
        print("écrit", os.path.relpath(path, REPO_ROOT))
        if "--images" in sys.argv:
            sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
            draw(model, os.path.join(REPO_ROOT, "docs", "images", f"modele_{name}.png"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
