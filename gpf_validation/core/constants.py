"""Constantes partagées par l'ensemble du plugin.

Centraliser ces valeurs ici évite qu'elles ne soient recopiées (et
désynchronisées) dans chaque algorithme ou widget.
"""

PLUGIN_NAMESPACE = "gpf_validation"

#: URL par défaut de l'API Validation de la Géoplateforme.
DEFAULT_API_BASE = "https://data.geopf.fr/validation/api"

#: Index des schémas publié par schema.data.gouv.fr. C'est la source
#: officielle des "référentiels" (modèles de validation) proposés dans le
#: catalogue du plugin.
SCHEMA_DATA_GOUV_CATALOG_URL = "https://schema.data.gouv.fr/schemas/schemas.json"

#: Référentiel(s) fourni(s) "en dur" pour permettre un premier essai sans
#: dépendre de la disponibilité du catalogue distant.
BUILTIN_REFERENTIELS = (
    (
        "CNIG PCRS v2.0",
        "https://ignf.github.io/validator/validator-core/src/test/resources/"
        "config-json/CNIG_PCRS_v2.0/document.json",
    ),
)

#: Statuts possibles d'une validation, dans l'ordre du cycle de vie.
VALIDATION_STATUSES = ("CREATED", "PROGRESS", "SUCCESS", "FAILURE", "ABORTED")

#: Types de schémas exposés par schema.data.gouv.fr.
SCHEMA_TYPES = ("tableschema", "jsonschema", "datapackage")

#: Clés utilisées pour la persistance QgsSettings (préfixées par le namespace).
SETTINGS_KEY_API_BASE = f"{PLUGIN_NAMESPACE}/api_base"
SETTINGS_KEY_DEFAULT_AUTHCFG = f"{PLUGIN_NAMESPACE}/default_authcfg"
SETTINGS_KEY_LAST_SAVE_DIR = f"{PLUGIN_NAMESPACE}/last_save_dir"
SETTINGS_KEY_CUSTOM_CATALOG = f"{PLUGIN_NAMESPACE}/custom_catalog"

#: Rétention par défaut (jours) demandée à l'API lors d'un envoi.
DEFAULT_RETENTION_DAYS = 15
DEFAULT_MAX_ERRORS = 30
DEFAULT_ENCODING = "UTF-8"
DEFAULT_SRS = "EPSG:2154"
