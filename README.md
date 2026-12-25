# Géoplateforme – Validation (plugin QGIS)

Plugin QGIS pour l'[API Validation de la Géoplateforme](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/validation/) :
envoyer des données, lancer une validation, suivre son état, lire les erreurs, récupérer le rapport,
les données normalisées et les logs.

**➜ [Documentation et tutoriel](https://ignf-xavier.github.io/qgis_gpf_validation/)**

## En bref

- Envoi de couches du projet, de fichiers vecteur (en GML, GeoPackage ou Shapefile zippé) ou
  d'archives (`.zip`, `.7z`, `.tar`, `.tar.gz`).
- Référentiels : modèles CNIG d'urbanisme ([validator-config-gpu](https://github.com/IGNF/validator-config-gpu)),
  PCRS et PPR ([validator](https://github.com/IGNF/validator)), et les vôtres.
- Suivi, détail des messages, annulation et suppression.
- Algorithmes Processing pour le modeleur et les scripts, et trois
  [modèles](https://ignf-xavier.github.io/qgis_gpf_validation/modeles/) prêts à l'emploi.
- QGIS ≥ 3.34, QGIS 4 compris. Authentification OAuth2 par le gestionnaire de QGIS.

## Installation

Téléchargez l'archive sur la [page des versions](https://github.com/IGNF-Xavier/qgis_gpf_validation/releases),
puis **Extensions ▸ Installer depuis un ZIP**. Voir la
[documentation](https://ignf-xavier.github.io/qgis_gpf_validation/installation/).

## Architecture

```
gpf_validation/
├── core/                 # logique métier (testable sans QGIS, sauf export et settings)
│   ├── api_client.py      # ValidationApiClient : point d'entrée unique vers l'API
│   ├── urls.py            # routes et corps des requêtes
│   ├── responses.py       # réponses HTTP, erreurs problem+json
│   ├── models.py          # validation, messages, référentiel
│   ├── referentiel_catalog.py
│   └── export.py          # couche / fichier → archive
├── network/http_client.py # seul accès réseau (QgsNetworkAccessManager + authcfg)
├── processing_provider/   # algorithmes Processing et chargement des modèles
├── models/                # modèles .model3 (générés par scripts/build_models.py)
├── gui/                   # fenêtre à quatre onglets, qui lance les algorithmes
└── resources/             # icône, liste embarquée des modèles
```

Les algorithmes sont les seuls à appeler `ValidationApiClient` ; la fenêtre et les modèles passent
par eux. Le jeton d'authentification n'est envoyé qu'à l'API, jamais à l'hébergeur d'un modèle.

## Développement

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
python scripts/build_package.py          # dist/gpf_validation-<version>.zip
```

Avec le Python de QGIS : test de bout en bout contre un faux serveur, et régénération des modèles.

```bash
python-qgis tests/qgis/bout_en_bout.py . <dossier de travail>
python-qgis scripts/build_models.py --images
```

Documentation (dossier `docs/`, publiée sur GitHub Pages à chaque push sur `main`) :

```bash
pip install -r requirements-docs.txt
mkdocs serve
```

Référence de l'API : spécification OpenAPI <https://data.geopf.fr/validation/v3/api-docs>.

## Licence

GPL-3.0, voir [LICENSE](LICENSE).
