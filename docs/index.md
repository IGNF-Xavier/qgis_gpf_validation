# Géoplateforme – Validation pour QGIS

Vérifiez depuis QGIS qu'un jeu de données respecte un standard (PLU, PCRS, servitudes…),
grâce à [l'API Validation de la Géoplateforme](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/validation/).

**[Voir la démonstration en vidéo](tutoriel.md#en-video)** (une minute et demie).

![Onglet Validation du plugin](images/validation.png)

## Ce que fait le plugin

- **Envoyer** des couches du projet, des fichiers vecteur ou une archive, puis lancer la validation.
- **Choisir un référentiel** parmi les modèles publiés par IGNF, ou le vôtre.
- **Suivre** vos validations : statut, messages d'erreur, logs.
- **Récupérer** le rapport CSV, la source et la donnée normalisée.
- **Annuler** une validation en cours, ou **supprimer** une validation.
- **Automatiser** avec des [modèles prêts à l'emploi](modeles.md) et des algorithmes Processing.

## Démarrer en quatre étapes

1. [Installer le plugin](installation.md).
2. [Se connecter](authentification.md) avec votre compte Géoplateforme.
3. [Suivre le tutoriel](tutoriel.md) sur un jeu de données d'exemple.
4. [Lire les résultats](resultats.md) — attention, « terminée » ne veut pas dire « conforme ».

## Ce qu'il vous faut

- QGIS 3.34 ou plus récent, QGIS 4 compris.
- Un compte Géoplateforme. Aucun espace de travail (datastore) n'est nécessaire.

!!! note "Limite d'usage"
    Le service accepte au plus 60 validations en parallèle par compte.
