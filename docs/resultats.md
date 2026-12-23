# Comprendre les résultats

## Les statuts

| Statut | Ce qu'il veut dire |
| --- | --- |
| Créée (`CREATED`) | Archive reçue, validation pas encore lancée |
| En cours (`PROGRESS`) | Traitement en cours |
| Terminée (`SUCCESS`) | Le contrôle est allé à son terme |
| Échec du traitement (`FAILURE`) | Le contrôle n'a pas pu se faire |
| Supprimée (`DELETED`) | Ressources effacées (suppression ou fin de rétention) |

!!! warning "Terminée n'est pas conforme"
    Une validation **SUCCESS** peut contenir des centaines d'erreurs. Une validation **FAILURE**
    ne dit rien de la qualité des données : en général les paramètres ne correspondent pas au
    contenu (mauvais standard, mauvaise projection, mauvais encodage).

## Les messages

Chaque message a un niveau, un code, et selon le cas un fichier, un attribut et un objet.

| Niveau | Lecture |
| --- | --- |
| `FATAL`, `ERROR` | Non-conformité à corriger |
| `WARNING` | Point à vérifier |
| `INFO`, `DEBUG` | Déroulement du contrôle |

Le nombre d'erreurs remontées est limité par le paramètre **Erreurs max** : une valeur trop basse
donne un rapport incomplet.

!!! note "Liste de messages absente"
    Il arrive que le service ne transmette pas la liste des messages. Le plugin les lit alors dans
    le rapport CSV. Si celui-ci est indisponible aussi, il le dit explicitement (dans Processing,
    le nombre d'erreurs vaut `-1`) : cela **ne veut pas dire** qu'il n'y a pas d'erreur.

## Ce qui est disponible, et quand

| Élément | Disponible |
| --- | --- |
| Source envoyée | Pendant la rétention |
| Logs | Traitement fini, réussi ou non |
| Rapport `results.csv` | Statut SUCCESS |
| Donnée normalisée | Statut SUCCESS **et** normalisation demandée |

La **donnée normalisée** reprend vos données en ajoutant, vides, les champs prévus par le standard
et absents de votre livraison.

## Annuler ou supprimer

- **Annuler** interrompt une validation *en cours*. Ses ressources ne sont plus récupérables ; elle
  apparaît ensuite comme supprimée ou en échec.
- **Supprimer** efface la validation et toutes ses ressources. Elle reste visible avec le statut
  « Supprimée ».

Les deux actions sont définitives.
