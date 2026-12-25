# Processing et scripts

Tous les traitements sont dans la boîte à outils, fournisseur « Géoplateforme – Validation ».
La fenêtre du plugin les utilise aussi : un bouton lance le même algorithme que la boîte à outils.

Pour un enchaînement tout prêt, voir les [modèles](modeles.md).

| Algorithme (`gpf_validation:…`) | Rôle |
| --- | --- |
| `geopf_upload_validate_from_layer` | Envoyer une couche et lancer |
| `geopf_upload_validate_from_zip` | Envoyer une archive et lancer |
| `geopf_upload_validate_from_vectorfile` | Envoyer un fichier vecteur et lancer |
| `geopf_get_validation` | Consulter, en attendant la fin |
| `geopf_list_validations` | Lister, avec export CSV |
| `geopf_download_validation_outputs` | Rapport, source, donnée normalisée |
| `geopf_download_validation_logs` | Logs |
| `geopf_abort_validation` | Annuler |
| `geopf_delete_validation_data` | Supprimer |
| `geopf_fetch_referentiels_catalog` | Exporter le catalogue des modèles |

L'envoi d'une couche ou d'un fichier vecteur a un paramètre **Format d'envoi** (`FORMAT`) :
`0` GML, `1` GeoPackage, `2` Shapefile.

Le paramètre **Plugins** laissé vide active `CNIG` pour les modèles CNIG d'urbanisme ; la valeur
`aucun` n'en active aucun.

Le paramètre d'authentification peut rester vide : la
[connexion du plugin](authentification.md) est alors utilisée.

## Dans vos propres modèles

Enchaînez **envoi** → **consultation** (« Attendre la fin ») → **téléchargement**, en reliant la
sortie `validationID`. La consultation fournit le nombre d'erreurs, utilisable comme condition ; il vaut `-1` quand le
service ne l'a pas transmis.

## En Python

Depuis la console Python de QGIS, en remplaçant le chemin :

```python
import processing

envoi = processing.run("gpf_validation:geopf_upload_validate_from_zip", {
    "ZIP_FILE": "C:/donnees/mon_document.zip",
    "MODEL_SOURCE": 1,
    "MODEL_URL": "cnig_PLU_2024",   # nom de modèle ou URL
    "SRS": "EPSG:2154",
})

etat = processing.run("gpf_validation:geopf_get_validation", {
    "VALIDATION_ID": envoi["OUT_VALIDATION_ID"],
    "WAIT": True,
    "TIMEOUT": 1800,
})

print(etat["OUT_STATUS"], int(etat["OUT_ERROR_COUNT"]), "erreur(s)")
```
