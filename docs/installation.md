# Installation

## Depuis l'archive ZIP

1. Téléchargez `gpf_validation-<version>.zip` sur la
   [page des versions](https://github.com/IGNF-Xavier/qgis_gpf_validation/releases).
2. Dans QGIS : **Extensions ▸ Installer/Gérer les extensions ▸ Installer depuis un ZIP**.
3. Choisissez l'archive, puis **Installer le plugin**.

Le plugin apparaît dans le menu **Extensions ▸ Géoplateforme**, dans la barre d'outils, et ses
algorithmes dans la **boîte à outils Processing**, sous « Géoplateforme – Validation ».

## Mise à jour depuis la version 1.0

Installez la nouvelle archive par-dessus, puis redémarrez QGIS.

- **QGIS 4** : la version 1.0.x ne pouvait effectuer aucune requête sous QGIS 4. La mise à jour
  est indispensable.
- Vos référentiels personnalisés et vos paramètres sont conservés.
- Le catalogue schema.data.gouv.fr est remplacé par les modèles IGNF : les schémas qu'il publie
  ne sont pas au format attendu par le validateur.

## Depuis les sources

```bash
git clone https://github.com/IGNF-Xavier/qgis_gpf_validation.git
cd qgis_gpf_validation
python scripts/build_package.py
```

L'archive est créée dans `dist/`.
