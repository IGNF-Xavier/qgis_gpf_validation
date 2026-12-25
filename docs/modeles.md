# Modèles

Trois modèles Processing enchaînent l'envoi, l'attente et la récupération des résultats. Ils sont
livrés avec le plugin (version 1.2.0 et suivantes) : boîte à outils Processing ▸
**Géoplateforme – Validation** ▸ **Géoplateforme – Modèles**.

| Modèle (`gpf_validation:…`) | Ce qu'on lui donne | Fichier |
| --- | --- | --- |
| `valider_archive` | Une archive (`.zip`, `.7z`, `.tar`, `.tar.gz`) | [valider_archive.model3](https://github.com/IGNF-Xavier/qgis_gpf_validation/raw/main/gpf_validation/models/valider_archive.model3) |
| `valider_couche` | Une couche du projet | [valider_couche.model3](https://github.com/IGNF-Xavier/qgis_gpf_validation/raw/main/gpf_validation/models/valider_couche.model3) |
| `valider_fichier` | Un fichier vecteur | [valider_fichier.model3](https://github.com/IGNF-Xavier/qgis_gpf_validation/raw/main/gpf_validation/models/valider_fichier.model3) |

Avant de les lancer, soyez [connecté à la Géoplateforme](authentification.md).

## Ce que fait un modèle

![Schéma du modèle de validation d'une couche](images/modele_valider_couche.png)

1. **Envoyer et lancer** la validation.
2. **Attendre** la fin du contrôle. Si le délai est dépassé, le modèle s'arrête et donne le
   `validationID` : la validation continue sur la plateforme, à suivre dans la fenêtre du plugin.
3. **Enregistrer le journal**. Si le traitement a échoué, le modèle s'arrête ici, journal
   enregistré.
4. **Télécharger** le rapport CSV et la donnée normalisée. Un avertissement signale les erreurs
   relevées.

!!! warning "Terminé ne veut pas dire conforme"
    Un modèle qui va au bout signifie que le contrôle a été fait. Ouvrez le rapport et regardez les
    lignes `ERROR`. Voir [Comprendre les résultats](resultats.md).

## Réglages

| Paramètre | Valeur par défaut | Remarque |
| --- | --- | --- |
| Archive, couche ou fichier à valider | | |
| Référentiel | CNIG PCRS v2.0 | Nom de modèle (ex. `cnig_PLU_2024`) ou URL du fichier JSON. Pour les modèles CNIG d'urbanisme, le plugin CNIG est activé automatiquement. |
| Système de coordonnées des données | `EPSG:2154` | Les données ne sont pas reprojetées. |
| Format d'envoi (couche et fichier) | GML | Voir [les formats](referentiels.md#format-denvoi). |
| Attente maximale | 1800 s | Un contrôle peut durer plus de dix minutes. |
| Journal, rapport, donnée normalisée | fichiers temporaires | Choisissez un chemin pour les conserver. |

La validation est conservée 15 jours sur la plateforme.

## Valider plusieurs fichiers d'un coup

Clic droit sur le modèle ▸ **Exécuter comme processus de lot**, puis ajoutez une ligne par
archive, couche ou fichier. Les validations s'enchaînent ; donnez à chaque ligne ses propres
fichiers de sortie.

## Depuis Python

```python
import processing

processing.run("gpf_validation:valider_archive", {
    "source": "C:/donnees/mon_document.zip",
    "referentiel": "cnig_PLU_2024",
    "srs": "EPSG:2154",
    "attente": 1800,
    "journal_du_traitement": "C:/donnees/journal.txt",
    "rapport_de_validation_csv": "C:/donnees/rapport.csv",
    "donne_normalise_zip": "C:/donnees/normalise.zip",
})
```

## Adapter un modèle

Téléchargez le fichier `.model3`, puis dans la boîte à outils : icône **Modèles** ▸ **Ajouter un
modèle à la boîte à outils**. Ouvrez-le dans le modeleur et enregistrez-le sous un autre nom avant
de le modifier. Le plugin doit rester installé : le modèle utilise ses algorithmes.
