# Changelog

Toutes les modifications notables de ce projet sont documentées ici.
Le format suit approximativement [Keep a Changelog](https://keepachangelog.com/fr/).

## [1.0.1] - 2026-08-15

### Corrigé
- `qgisMaximumVersion` était plafonné à `3.99` dans `metadata.txt`, ce qui excluait explicitement QGIS 4.0 et ultérieur du gestionnaire d'extensions, alors que `supportsQt6=True` était déclaré juste à côté (incohérent). Relevé à `4.99`.
- Plusieurs accès à des enums Qt utilisaient encore la syntaxe non qualifiée héritée de PyQt5 (`Qt.Checked`, `QDialog.Accepted`, `QAbstractItemView.SelectRows`, `QMessageBox.Yes`, `QNetworkRequest.ContentTypeHeader`, `QHttpMultiPart.FormDataType`, `QIODevice.ReadOnly`...). PyQt6 (utilisé par QGIS 4) exige la forme qualifiée (`Qt.CheckState.Checked`, etc.) ; la syntaxe qualifiée fonctionne aussi sous PyQt5, donc c'est désormais la seule utilisée. Fichiers concernés : `network/http_client.py`, `gui/tabs/validate_tab.py`, `gui/tabs/validations_tab.py`, `gui/tabs/referentiels_tab.py`.

## [1.0.0] - 2026-08-11

Réécriture complète du plugin (précédemment un fichier unique de ~1700
lignes, `gpf_validation_plugin.py`, avec du code réseau dupliqué dans
cinq fichiers différents). Voir [README.md](README.md#pourquoi-une-réécriture)
pour le détail des motivations.

### Ajouté
- Client API unique (`core/api_client.py`) et couche réseau unique (`network/http_client.py`).
- Exécution asynchrone via `QgsTask` (`gui/tasks.py`) : l'interface ne se fige plus pendant un envoi.
- Enregistrement explicite des algorithmes Processing (`processing_provider/provider.py`).
- Séparation stricte entre téléchargement des résultats (SUCCESS uniquement) et des logs (tout statut).
- Catalogue de référentiels combinant modèle intégré, entrées personnalisées et catalogue distant (schema.data.gouv.fr).
- Suite de tests unitaires exécutables sans QGIS (`tests/`).
- Intégration continue (lint + tests) via GitHub Actions.
- Script de packaging (`scripts/build_package.py`).

### Changé
- Architecture en couches : `core/` (logique métier pure), `network/` (accès HTTP), `processing_provider/` (algorithmes), `gui/` (interface).
- Les trois algorithmes de téléversement (couche / ZIP / fichier vecteur) partagent désormais une base commune (`UploadValidateAlgorithmBase`) au lieu d'être dupliqués intégralement.
