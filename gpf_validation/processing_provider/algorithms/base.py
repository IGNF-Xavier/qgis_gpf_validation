"""Classes de base pour les algorithmes Processing du plugin.

`GpfAlgorithmBase` factorise le groupe Processing et la construction du
client API (authentification comprise). `UploadValidateAlgorithmBase`
factorise en plus tout le flux « téléverser + démarrer une validation »,
commun aux trois algorithmes d'envoi (couche, ZIP, fichier vecteur) : dans
le plugin d'origine, ce flux était recopié presque à l'identique dans
trois fichiers de ~250 lignes chacun.
"""

from __future__ import annotations

import json

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterAuthConfig,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
)

from ...core.api_client import ValidationApiClient
from ...core.constants import (
    DEFAULT_ENCODING,
    DEFAULT_MAX_ERRORS,
    DEFAULT_RETENTION_DAYS,
    DEFAULT_SRS,
)
from ...core.exceptions import GpfValidationError
from ...core.referentiel_catalog import builtin_referentiels
from ...core.settings import PluginSettings
from ...core.urls import parse_plugins_field

GROUP_VALIDATOR = "Géoplateforme – Validateur"
GROUP_ID_VALIDATOR = "geopf_validator"


class GpfAlgorithmBase(QgsProcessingAlgorithm):
    """Regroupe le groupe Processing commun et la construction du client API."""

    AUTH_CONFIG = "AUTH_CONFIG"

    def group(self):
        return GROUP_VALIDATOR

    def groupId(self):
        return GROUP_ID_VALIDATOR

    def add_auth_config_parameter(self) -> None:
        self.addParameter(
            QgsProcessingParameterAuthConfig(self.AUTH_CONFIG, "Authentification (authcfg)", optional=False)
        )

    def build_client(self, parameters, context) -> ValidationApiClient:
        authcfg = self.parameterAsString(parameters, self.AUTH_CONFIG, context).strip()
        if not authcfg:
            raise QgsProcessingException(
                "Aucune configuration d'authentification (authcfg) sélectionnée. "
                "Créez-en une dans QGIS > Préférences > Authentification, puis "
                "sélectionnez-la dans l'onglet Paramètres du plugin."
            )
        return ValidationApiClient(api_base=PluginSettings.api_base(), authcfg=authcfg)


class UploadValidateAlgorithmBase(GpfAlgorithmBase):
    """Base commune aux algorithmes « téléverser + valider ».

    Les sous-classes n'implémentent que deux points d'extension :
    - `_init_source_parameter` : ajoute le paramètre décrivant la source
      (couche, chemin de ZIP, chemin de fichier vecteur...) ;
    - `_resolve_zip_path` : produit le chemin d'un ZIP prêt à l'envoi,
      à partir des `parameters` fournis par l'utilisateur.
    """

    RETENTION = "RETENTION"
    MODEL_SOURCE = "MODEL_SOURCE"
    MODEL_URL = "MODEL_URL"
    SRS = "SRS"
    MAX_ERRORS = "MAX_ERRORS"
    NORMALIZE = "NORMALIZE"
    PLUGINS = "PLUGINS"
    ENCODING = "ENCODING"
    EXTRA = "EXTRA"

    OUT_VALIDATION_ID = "OUT_VALIDATION_ID"
    OUT_UPLOAD_JSON = "OUT_UPLOAD_JSON"
    OUT_START_JSON = "OUT_START_JSON"

    _MODEL_SOURCE_OPTIONS = ("Référentiel intégré (exemple)", "URL de référentiel JSON")

    def initAlgorithm(self, config=None):
        self._init_source_parameter(config)

        self.addParameter(
            QgsProcessingParameterNumber(
                self.RETENTION, "Rétention (jours)", QgsProcessingParameterNumber.Integer,
                defaultValue=DEFAULT_RETENTION_DAYS, minValue=1, maxValue=30,
            )
        )
        self.addParameter(
            QgsProcessingParameterEnum(
                self.MODEL_SOURCE, "Référentiel", options=list(self._MODEL_SOURCE_OPTIONS), defaultValue=0
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.MODEL_URL, "URL du référentiel JSON (si sélectionné ci-dessus)", optional=True
            )
        )
        self.addParameter(QgsProcessingParameterString(self.SRS, "SRS", defaultValue=DEFAULT_SRS))
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAX_ERRORS, "max-errors", QgsProcessingParameterNumber.Integer,
                defaultValue=DEFAULT_MAX_ERRORS, minValue=0,
            )
        )
        self.addParameter(QgsProcessingParameterBoolean(self.NORMALIZE, "normalize", defaultValue=True))
        self.addParameter(
            QgsProcessingParameterString(
                self.PLUGINS, "plugins (séparés par des virgules)", defaultValue="", optional=True
            )
        )
        self.addParameter(QgsProcessingParameterString(self.ENCODING, "encoding", defaultValue=DEFAULT_ENCODING))
        self.addParameter(QgsProcessingParameterString(self.EXTRA, "extra (JSON libre, optionnel)", optional=True))
        self.add_auth_config_parameter()

        self.addOutput(QgsProcessingOutputString(self.OUT_VALIDATION_ID, "validationID"))
        self.addOutput(QgsProcessingOutputString(self.OUT_UPLOAD_JSON, "Réponse upload (JSON)"))
        self.addOutput(QgsProcessingOutputString(self.OUT_START_JSON, "Réponse démarrage (JSON)"))

    # --- Points d'extension pour les sous-classes -------------------------
    def _init_source_parameter(self, config) -> None:
        raise NotImplementedError

    def _resolve_zip_path(self, parameters, context, feedback) -> str:
        raise NotImplementedError

    def _cleanup(self, zip_path: str) -> None:
        """Optionnel : supprimer un fichier temporaire créé par `_resolve_zip_path`."""

    # --- Flux commun --------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        client = self.build_client(parameters, context)
        zip_path = self._resolve_zip_path(parameters, context, feedback)

        model_source = self.parameterAsEnum(parameters, self.MODEL_SOURCE, context)
        if model_source == 0:
            model_url = builtin_referentiels()[0].url_doc
        else:
            model_url = self.parameterAsString(parameters, self.MODEL_URL, context).strip()
        if not model_url:
            raise QgsProcessingException(
                "URL de référentiel manquante : choisissez « URL de référentiel JSON » et renseignez-la."
            )

        plugins = parse_plugins_field(self.parameterAsString(parameters, self.PLUGINS, context))

        extra: dict = {}
        extra_raw = self.parameterAsString(parameters, self.EXTRA, context).strip()
        if extra_raw:
            try:
                extra = json.loads(extra_raw)
            except json.JSONDecodeError as exc:
                feedback.reportError(f"Champ « extra » ignoré (JSON invalide) : {exc}")

        def _on_progress(sent: int, total: int) -> None:
            if total > 0:
                feedback.setProgress(int(max(0, min(100, sent * 100 / total))))

        try:
            result = client.upload_and_start(
                zip_path=zip_path,
                model_url=model_url,
                retention_days=self.parameterAsInt(parameters, self.RETENTION, context),
                srs=self.parameterAsString(parameters, self.SRS, context).strip(),
                max_errors=self.parameterAsInt(parameters, self.MAX_ERRORS, context),
                normalize=self.parameterAsBool(parameters, self.NORMALIZE, context),
                encoding=self.parameterAsString(parameters, self.ENCODING, context).strip(),
                plugins=plugins,
                extra=extra,
                progress_cb=_on_progress,
                is_canceled_cb=feedback.isCanceled,
            )
        except GpfValidationError as exc:
            raise QgsProcessingException(str(exc)) from exc
        finally:
            self._cleanup(zip_path)

        feedback.pushInfo(f"Validation démarrée : validationID={result.validation_id}")

        return {
            self.OUT_VALIDATION_ID: result.validation_id,
            self.OUT_UPLOAD_JSON: json.dumps(result.upload_response, ensure_ascii=False, indent=2),
            self.OUT_START_JSON: json.dumps(result.start_response, ensure_ascii=False, indent=2),
        }
