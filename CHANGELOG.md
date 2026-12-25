# Changelog

Toutes les modifications notables de ce projet sont documentées ici.
Le format suit approximativement [Keep a Changelog](https://keepachangelog.com/fr/).

## [1.2.0] - 2026-12-25

### Ajouté
- Trois modèles Processing, chargés avec le plugin et fournis en `.model3` : `valider_archive`,
  `valider_couche`, `valider_fichier`. Envoi, attente, journal, rapport et donnée normalisée ;
  arrêt si le traitement échoue ou dépasse le délai, avertissement s'il y a des erreurs.
- Valeur `aucun` du paramètre `PLUGINS` pour n'en activer aucun.
- Sortie « page suivante » de la liste, et noms des modèles actualisés du catalogue.

### Modifié
- La fenêtre passe par les algorithmes Processing : un bouton exécute le même traitement que la
  boîte à outils et les modèles.
- Attente maximale par défaut de la consultation : 1800 s au lieu de 600.

### Corrigé
- Les fichiers temporaires proposés par Processing ont la bonne extension (CSV, ZIP, TXT).

## [1.1.0] - 2026-12-23

Mise à jour pour l'API Validation actuelle.

### Corrigé
- **QGIS 4 : aucune requête n'aboutissait** (`exec_()` n'existe plus sous PyQt6).
- Le jeton d'authentification était envoyé au serveur hébergeant le modèle de validation.
- Sur une erreur 5xx, la copie en cache était rendue comme une réponse réussie ; les réponses de
  l'API ne sont plus mises en cache.
- Un rapport indisponible n'empêche plus de télécharger la source et la donnée normalisée.
- Liste de messages inexploitable renvoyée par le service : les messages sont lus dans le rapport
  CSV ; à défaut, le nombre d'erreurs est annoncé inconnu, pas nul.
- Un fichier qui n'est pas un modèle du validateur (Table Schema...) est refusé avant l'envoi :
  le service répondait « succès » sans rien contrôler.
- Téléchargement de la donnée normalisée : la route est `/files/normalized`.
- Paramètre `plugins` envoyé comme chaîne et `extra` comme objet ; rétention passée dans l'URL.
- Logs demandés en une fois (l'API ne les pagine pas).
- Statut `ABORTED` inexistant remplacé par `DELETED` ; 50 résultats par page au maximum.
- Dans la fenêtre, l'erreur d'un envoi était aussitôt remplacée par « Terminé ».
- La table exportée s'appelait `dataset` au lieu du nom de la couche ; un GeoPackage à plusieurs
  tables ne conservait que la première.

### Ajouté
- La connexion de l'extension officielle « Géoplateforme » est utilisée automatiquement, sans
  réglage, y compris après une reconnexion.
- Annulation d'une validation en cours.
- Détail d'une validation avec la liste des messages du validateur.
- Algorithmes « Consulter une validation (attendre la fin) » et « Annuler une validation ».
- Envoi des archives `.7z`, `.tar`, `.tar.gz`.
- Choix du format d'envoi des couches et fichiers vecteur : GML (par défaut), GeoPackage ou
  Shapefile, toujours zippé.
- Documentation et tutoriel sur GitHub Pages.

### Changé
- Référentiels : modèles IGNF désignés par le guide du service, à la place du catalogue
  schema.data.gouv.fr dont les schémas ne sont pas au format du validateur.
- Envoi en GeoPackage : en échec sur le service lors des essais, GML par défaut.
- Supprimer une validation efface toutes ses ressources, rapport compris.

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
