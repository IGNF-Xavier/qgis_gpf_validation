"""Classes de base pour les algorithmes Processing du plugin.

`GpfAlgorithmBase` factorise le groupe Processing et la construction du
client API (authentification comprise). `UploadValidateAlgorithmBase`
factorise en plus tout le flux « téléverser + démarrer une validation »,
commun aux trois algorithmes d'envoi (couche, archive, fichier vecteur).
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
    EXPORT_FORMATS,
    MAX_RETENTION_DAYS,
)
from ...core.exceptions import GpfValidationError
from ...core.referentiel_catalog import builtin_referentiels, default_plugins, normalize_model_url
from ...core.settings import PluginSettings
from ...core.urls import parse_plugins_field

GROUP_VALIDATOR = "Géoplateforme – Validateur"
GROUP_ID_VALIDATOR = "geopf_validator"
#: Valeur de PLUGINS qui demande de n'en activer aucun.
NO_PLUGIN = "aucun"


class GpfAlgorithmBase(QgsProcessingAlgorithm):
    """Regroupe le groupe Processing commun et la construction du client API."""

    AUTH_CONFIG = "AUTH_CONFIG"
    VALIDATION_ID = "VALIDATION_ID"

    def group(self):
        return GROUP_VALIDATOR

    def groupId(self):
        return GROUP_ID_VALIDATOR

    def add_auth_config_parameter(self) -> None:
        self.addParameter(
            QgsProcessingParameterAuthConfig(
                self.AUTH_CONFIG, "Authentification (vide : celle du plugin ou de Géoplateforme)", optional=True
            )
        )

    def add_validation_id_parameter(self) -> None:
        self.addParameter(QgsProcessingParameterString(self.VALIDATION_ID, "validationID"))

    def validation_id(self, parameters, context) -> str:
        value = self.parameterAsString(parameters, self.VALIDATION_ID, context).strip()
        if not value:
            raise QgsProcessingException("validationID manquant.")
        return value

    def build_client(self, parameters, context) -> ValidationApiClient:
        authcfg = self.parameterAsString(parameters, self.AUTH_CONFIG, context).strip()
        authcfg = authcfg or PluginSettings.default_authcfg()
        if not authcfg:
            raise QgsProcessingException(
                "Aucune configuration d'authentification utilisable. Connectez-vous avec l'extension "
                "« Géoplateforme », ou choisissez-en une dans l'onglet Paramètres du plugin."
            )
        return ValidationApiClient(api_base=PluginSettings.api_base(), authcfg=authcfg)


class UploadValidateAlgorithmBase(GpfAlgorithmBase):
    """Base commune aux algorithmes « téléverser + valider ».

    Les sous-classes n'implémentent que deux points d'extension :
    - `_init_source_parameter` : ajoute le paramètre décrivant la source ;
    - `_resolve_zip_path` : produit le chemin d'une archive prête à l'envoi.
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
    FORMAT = "FORMAT"

    OUT_VALIDATION_ID = "OUT_VALIDATION_ID"
    OUT_UPLOAD_JSON = "OUT_UPLOAD_JSON"
    OUT_START_JSON = "OUT_START_JSON"

    _MODEL_SOURCE_OPTIONS = ("Exemple : CNIG PCRS v2.0", "Modèle saisi ci-dessous (nom ou URL)")

    def initAlgorithm(self, config=None):
        self._init_source_parameter(config)
        integer = QgsProcessingParameterNumber.Type.Integer

        self.addParameter(
            QgsProcessingParameterNumber(
                self.RETENTION, "Rétention (jours)", integer,
                defaultValue=DEFAULT_RETENTION_DAYS, minValue=1, maxValue=MAX_RETENTION_DAYS,
            )
        )
        self.addParameter(
            QgsProcessingParameterEnum(
                self.MODEL_SOURCE, "Référentiel", options=list(self._MODEL_SOURCE_OPTIONS), defaultValue=0
            )
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.MODEL_URL, "Nom de modèle (ex. cnig_PLU_2024) ou URL du JSON", optional=True
            )
        )
        self.addParameter(QgsProcessingParameterString(self.SRS, "SRS des données", defaultValue=DEFAULT_SRS))
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAX_ERRORS, "Nombre maximal d'erreurs", integer, defaultValue=DEFAULT_MAX_ERRORS, minValue=0
            )
        )
        self.addParameter(
            QgsProcessingParameterBoolean(self.NORMALIZE, "Produire aussi la donnée normalisée", defaultValue=True)
        )
        self.addParameter(
            QgsProcessingParameterString(
                self.PLUGINS, "Plugins (vide : CNIG pour les modèles CNIG d'urbanisme ; « aucun » : aucun)", defaultValue="", optional=True
            )
        )
        self.addParameter(QgsProcessingParameterString(self.ENCODING, "Encodage", defaultValue=DEFAULT_ENCODING))
        self.addParameter(QgsProcessingParameterString(self.EXTRA, "extra (objet JSON, facultatif)", optional=True))
        self.add_auth_config_parameter()

        self.addOutput(QgsProcessingOutputString(self.OUT_VALIDATION_ID, "validationID"))
        self.addOutput(QgsProcessingOutputString(self.OUT_UPLOAD_JSON, "Réponse au téléversement (JSON)"))
        self.addOutput(QgsProcessingOutputString(self.OUT_START_JSON, "Réponse au lancement (JSON)"))

    # --- Points d'extension pour les sous-classes -------------------------
    def _init_source_parameter(self, config) -> None:
        raise NotImplementedError

    def _resolve_zip_path(self, parameters, context, feedback) -> str:
        raise NotImplementedError

    def add_format_parameter(self) -> None:
        self.addParameter(
            QgsProcessingParameterEnum(self.FORMAT, "Format d'envoi", options=list(EXPORT_FORMATS), defaultValue=0)
        )

    def export_format(self, parameters, context) -> str:
        return list(EXPORT_FORMATS)[self.parameterAsEnum(parameters, self.FORMAT, context)]

    def _cleanup(self, zip_path: str) -> None:
        """Optionnel : supprimer un fichier temporaire créé par `_resolve_zip_path`."""

    # --- Flux commun --------------------------------------------------
    def _model(self, parameters, context) -> tuple:
        """(URL du modèle, plugins par défaut de ce modèle)."""
        if self.parameterAsEnum(parameters, self.MODEL_SOURCE, context) == 0:
            referentiel = builtin_referentiels([])[0]
            return referentiel.url_doc, referentiel.plugins
        value = self.parameterAsString(parameters, self.MODEL_URL, context).strip()
        if not value:
            raise QgsProcessingException("Renseignez le nom ou l'URL du modèle.")
        url = normalize_model_url(value)
        is_gpu = "/validator-config-gpu/config/" in url
        return url, default_plugins(url.rstrip("/").split("/")[-2]) if is_gpu else ""

    def processAlgorithm(self, parameters, context, feedback):
        def _on_progress(sent: int, total: int) -> None:
            if total > 0:
                feedback.setProgress(int(max(0, min(100, sent * 100 / total))))

        zip_path = ""
        try:
            client = self.build_client(parameters, context)
            model_url, model_plugins = self._model(parameters, context)
            wanted = self.parameterAsString(parameters, self.PLUGINS, context).strip()
            plugins = [] if wanted.lower() == NO_PLUGIN else parse_plugins_field(wanted or model_plugins)
            extra_raw = self.parameterAsString(parameters, self.EXTRA, context).strip()
            try:
                extra = json.loads(extra_raw) if extra_raw else {}
            except ValueError as exc:
                raise QgsProcessingException(f"Champ « extra » : JSON invalide ({exc}).") from exc

            zip_path = self._resolve_zip_path(parameters, context, feedback)
            result = client.upload_and_start(
                archive_path=zip_path,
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

        feedback.pushInfo(f"Validation lancée : validationID={result.validation_id}")

        return {
            self.OUT_VALIDATION_ID: result.validation_id,
            self.OUT_UPLOAD_JSON: json.dumps(result.upload_response, ensure_ascii=False, indent=2),
            self.OUT_START_JSON: json.dumps(result.start_response, ensure_ascii=False, indent=2),
        }
