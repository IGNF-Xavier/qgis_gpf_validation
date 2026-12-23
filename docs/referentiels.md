# Référentiels et préparation des données

## Les modèles proposés

Le validateur compare vos données à un **modèle** au format
[IGNF/validator](https://github.com/IGNF/validator) (fichier JSON accessible par une URL publique).

| Source | Contenu |
| --- | --- |
| [validator-config-gpu](https://ignf.github.io/validator-config-gpu/) | Standards d'urbanisme CNIG : PLU, PLUi, POS, CC, PSMV, SCoT, servitudes (SUP) |
| [validator](https://github.com/IGNF/validator) | CNIG PCRS v2.0, CNIG PPR 2023 |

![Catalogue des référentiels](images/referentiels.png)

La liste est embarquée dans le plugin : l'afficher ne nécessite aucun réseau.
**Actualiser depuis GitHub** récupère les modèles d'urbanisme publiés depuis.

!!! note "Géoportail de l'urbanisme"
    Le GpU utilise une version figée des modèles, qui peut être antérieure à celle publiée en ligne.

### Plugin CNIG

Les standards d'urbanisme doivent être contrôlés avec le plugin `CNIG` du validateur. Le champ
**Plugins** est rempli automatiquement quand vous choisissez un de ces modèles.

### Ajouter un modèle

**Référentiels ▸ Ajouter…**, ou choisissez « URL personnalisée » dans l'onglet Validation.
L'adresse d'une page `github.com/…/blob/…` est convertie vers le fichier brut.

## Préparer les données { #preparer-les-donnees }

- **Formats d'archive** : `.zip`, `.7z`, `.tar`, `.tar.gz`.
- **Noms des tables** : le validateur les reconnaît par leur nom. Une table non prévue par le modèle
  est signalée.
- **Projection** : indiquez dans **SRS des données** la projection réelle des données ; le plugin
  ne les reprojette pas.
- **Document d'urbanisme** : envoyez une archive du dossier complet, nommé et organisé comme le
  prévoit le standard (tables et pièces écrites), et non des couches isolées.

Selon la source choisie, le plugin envoie :

| Source | Contenu envoyé |
| --- | --- |
| Couche du projet | Un GeoPackage au nom de la couche, zippé |
| Fichier GeoPackage | Le fichier tel quel (toutes ses tables), zippé |
| Autre fichier vecteur | Conversion en GeoPackage, zippé |
| Archive | L'archive telle quelle |
