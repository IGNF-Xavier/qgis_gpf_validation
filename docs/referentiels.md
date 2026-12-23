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

### Et schema.data.gouv.fr ?

Ses schémas (Table Schema, JSON Schema, Data Package) ne sont pas des modèles de ce validateur.
Le service les accepte et répond « succès » **sans contrôler les données** ; ses fiches CNIG ne
contiennent, elles, qu'un titre et un lien. Le plugin refuse donc tout fichier sans liste `files`
avant l'envoi. Pour valider un jeu au format Table Schema, utilisez l'outil
[Validata](https://validata.fr/).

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

### Format d'envoi

Les couches du projet et les fichiers vecteur sont convertis au format choisi dans la liste
**Envoyer en**, puis zippés. Les archives sont envoyées telles quelles.

| Format | À savoir |
| --- | --- |
| **GML** (par défaut) | Volumineux sur disque, mais une fois zippé son poids est proche de celui du GeoPackage |
| GeoPackage | **En échec sur le service** lors des essais de décembre 2026 (validateur 4.4.12) : préférez le GML |
| Shapefile | Pas pour le PCRS, qui n'accepte que GML et GeoPackage. Noms de champs limités à 10 caractères |

Ordre de grandeur sur des jeux d'essai, taille réellement transférée :

| Jeu | GML | GeoPackage | Shapefile |
| --- | --- | --- | --- |
| 50 000 points | 2,1 Mo | 2,4 Mo | 1,6 Mo |
| 20 000 polygones | 2,8 Mo | 2,5 Mo | 2,1 Mo |

Un fichier déjà au format choisi est envoyé sans conversion, avec toutes ses tables.
