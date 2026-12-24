# Tutoriel : valider un plan PCRS

Ce tutoriel reprend le jeu d'essai du
[tutoriel officiel de l'API](https://geoplateforme.github.io/tutoriels/production/hautniveau/validation/api/).
Comptez quelques minutes, le temps de traitement dépendant du service.

## En vidéo

Le parcours complet en une minute et demie, sans son. L'attente du traitement, une dizaine de
minutes le jour du tournage, est coupée.

<video controls preload="none" width="675" style="max-width: 100%; height: auto"
       poster="../images/demonstration.jpg">
  <source src="../videos/demonstration.mp4" type="video/mp4">
  Votre navigateur ne lit pas cette vidéo :
  <a href="../videos/demonstration.mp4">la télécharger</a>.
</video>

!!! info "Avant de commencer"
    Le plugin est [installé](installation.md) et vous êtes
    [connecté à la Géoplateforme](authentification.md).

## 1. Récupérer le jeu d'essai

Téléchargez
[BrestMetropole_20220216-2154.zip](https://geoplateforme.github.io/tutoriels/production/assets/data/BrestMetropole_20220216-2154.zip)
(environ 250 Ko). C'est une archive contenant un fichier GML en Lambert-93. Ne la décompressez pas.

## 2. Préparer l'envoi

Ouvrez **Extensions ▸ Géoplateforme – Validation**, onglet **Validation** :

| Réglage | Valeur |
| --- | --- |
| Source | Fichiers locaux (archive ou vecteur) |
| Fichiers | **Ajouter des fichiers…** → l'archive téléchargée |
| Référentiel | CNIG PCRS v2.0 |
| SRS des données | `EPSG:2154` |
| Encodage | `UTF-8` |
| Erreurs max | 30 |
| Rétention (jours) | 1 suffit pour un essai |
| Produire aussi la donnée normalisée | coché |

## 3. Lancer

Cliquez sur **Téléverser et lancer la validation**. QGIS reste utilisable pendant le transfert.
Le compte rendu affiche l'identifiant de la validation (`validationID`), ou la raison de l'échec.

![Envoi terminé](images/validation.png)

*Captures réalisées avec des données d'exemple ; ici la source est une couche du projet.*

## 4. Suivre

Onglet **Validations**, bouton **Lister**. Tant que le statut est « En cours », relancez la liste de
temps en temps.

![Liste des validations](images/validations.png)

## 5. Lire les messages

Sélectionnez la ligne puis **Détails…** (ou double-cliquez). La fenêtre liste les messages du
validateur, filtrables par niveau.

![Détail d'une validation](images/details.png)

Avec ce jeu d'essai, attendez-vous à une validation « Terminée » **sans erreur**, avec deux
avertissements `MULTITABLE_UNEXPECTED` (les tables conteneurs `plancorpsruesimplifie…` du GML ne
font pas partie du modèle) et quelques messages d'information.

« Terminée » signifie que le contrôle est allé au bout, **pas** que les données sont conformes :
regardez les lignes `ERROR`. Voir [Comprendre les résultats](resultats.md).

## 6. Récupérer les fichiers

Cochez **Rapport (CSV)** et, au besoin, **Source** et **Données normalisées**, puis
**Télécharger…**. Les fichiers sont nommés d'après le `validationID`. Le bouton **Logs (.txt)…**
enregistre le journal du traitement.

## 7. Faire le ménage

**Supprimer…** efface la validation et ses fichiers de la plateforme. Sinon, ils disparaissent à la
fin de la durée de rétention.

## Valider vos propres couches

Choisissez la source **Couches du projet** et cochez les couches : chacune fait l'objet d'une
validation distincte. La liste **Envoyer en** fixe le [format d'envoi](referentiels.md#format-denvoi)
(GML par défaut). La table envoyée porte le nom de la couche, qui doit donc être celui attendu
par le standard. Pour un document complet, envoyez plutôt une archive : voir
[Préparer les données](referentiels.md#preparer-les-donnees).
