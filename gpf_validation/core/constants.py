"""Constantes partagées par l'ensemble du plugin.

Centraliser ces valeurs ici évite qu'elles ne soient recopiées (et
désynchronisées) dans chaque algorithme ou widget.
"""

PLUGIN_NAMESPACE = "gpf_validation"

#: URL par défaut de l'API Validation de la Géoplateforme.
DEFAULT_API_BASE = "https://data.geopf.fr/validation/api"

#: Documentation en ligne du plugin.
DOCUMENTATION_URL = "https://ignf-xavier.github.io/qgis_gpf_validation/"

#: Modèles de validation des documents d'urbanisme (CNIG / GpU), désignés
#: par le guide officiel du service de validation.
GPU_MODEL_URL_TEMPLATE = "https://ignf.github.io/validator-config-gpu/config/{name}/files.json"
GPU_MODELS_LISTING_URL = "https://api.github.com/repos/IGNF/validator-config-gpu/contents/config"
GPU_MODELS_BROWSER_URL = "https://ignf.github.io/validator-config-gpu/"

#: Autres standards publiés par IGNF/validator : (nom, titre, famille, URL).
VALIDATOR_MODELS = (
    (
        "CNIG_PCRS_v2.0",
        "CNIG PCRS v2.0",
        "PCRS",
        "https://ignf.github.io/validator/validator-core/src/test/resources/config-json/CNIG_PCRS_v2.0/document.json",
    ),
    (
        "cnig_PPR_2023",
        "CNIG PPR 2023",
        "PPR",
        "https://ignf.github.io/validator/validator-core/src/test/resources/config-json/cnig_PPR_2023/document.json",
    ),
)

#: Statuts d'une validation (l'API les attend en majuscules dans les filtres
#: et les renvoie en minuscules dans les réponses).
VALIDATION_STATUSES = ("CREATED", "PROGRESS", "SUCCESS", "FAILURE", "DELETED")

STATUS_LABELS = {
    "CREATED": "Créée",
    "PROGRESS": "En cours",
    "SUCCESS": "Terminée",
    "FAILURE": "Échec du traitement",
    "DELETED": "Supprimée",
}

#: Niveaux des messages renvoyés par le validateur, du plus au moins grave.
ISSUE_LEVELS = ("FATAL", "ERROR", "WARNING", "INFO", "DEBUG")

#: Nombre maximal de validations par page accepté par l'API.
LIST_MAX_LIMIT = 50

#: Formats d'archive acceptés par l'API et type MIME associé.
ARCHIVE_TYPES = {
    ".zip": "application/zip",
    ".7z": "application/x-7z-compressed",
    ".tar": "application/x-tar",
    ".tar.gz": "application/gzip",
}

#: Formats dans lesquels une couche ou un fichier vecteur peut être envoyé :
#: libellé -> (pilote GDAL, extension). GML en premier : c'est celui avec
#: lequel l'envoi a été vérifié sur le service.
EXPORT_FORMATS = {
    "GML": ("GML", ".gml"),
    "GeoPackage": ("GPKG", ".gpkg"),
    "Shapefile": ("ESRI Shapefile", ".shp"),
}
DEFAULT_EXPORT_FORMAT = "GML"

#: Clés utilisées pour la persistance QgsSettings (préfixées par le namespace).
SETTINGS_KEY_API_BASE = f"{PLUGIN_NAMESPACE}/api_base"
SETTINGS_KEY_DEFAULT_AUTHCFG = f"{PLUGIN_NAMESPACE}/default_authcfg"
#: Réglage écrit par l'extension officielle « Géoplateforme » à chaque connexion.
SETTINGS_KEY_OFFICIAL_AUTHCFG = "Géoplateforme/qgis_auth_id"
SETTINGS_KEY_LAST_SAVE_DIR = f"{PLUGIN_NAMESPACE}/last_save_dir"
SETTINGS_KEY_CUSTOM_CATALOG = f"{PLUGIN_NAMESPACE}/custom_catalog"

#: Rétention par défaut (jours) demandée à l'API lors d'un envoi.
DEFAULT_RETENTION_DAYS = 15
MAX_RETENTION_DAYS = 30
DEFAULT_MAX_ERRORS = 30
DEFAULT_ENCODING = "UTF-8"
DEFAULT_SRS = "EPSG:2154"
