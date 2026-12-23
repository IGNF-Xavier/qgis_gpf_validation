# Dépannage

| Message ou symptôme | Cause probable et remède |
| --- | --- |
| « Authentification requise » ou « … n'a pas pu être appliquée » | Reconnectez-vous avec l'extension Géoplateforme, ou [choisissez une configuration](authentification.md) |
| HTTP 401 | Jeton expiré ou mauvaise configuration : reconnectez-vous |
| HTTP 400 à l'envoi | Format d'archive non reconnu |
| HTTP 409 à l'envoi | Trop de validations en cours (60 au maximum) |
| HTTP 409 au téléchargement | Le statut ne permet pas encore (ou pas) ce fichier : voir [le tableau](resultats.md) |
| HTTP 500 « Erreur lors de la conversion des résultats » | Le service ne parvient pas à produire le rapport CSV. La source, la donnée normalisée et les logs restent téléchargeables |
| « Le service n'a pas transmis la liste des messages » | Voir [Les messages](resultats.md#les-messages) |
| « Impossible de récupérer le modèle » | URL du modèle fausse ou inaccessible |
| Statut « Échec du traitement » | Avec un GeoPackage : renvoyez en GML. Sinon, standard, projection ou encodage incohérents avec les données : lisez les logs |
| « Ce fichier n'est pas un modèle du validateur » | L'adresse désigne un autre type de schéma : voir [les référentiels](referentiels.md) |
| Table « non prévue dans le modèle » | Nom de couche ou de fichier différent de celui du standard |
| Une validation reste « En cours » | Le service peut être chargé ; vous pouvez l'annuler et la relancer |

## Signaler un problème

Ouvrez un [ticket](https://github.com/IGNF-Xavier/qgis_gpf_validation/issues) en précisant la
version de QGIS, celle du plugin et le message affiché. Ne joignez ni jeton d'authentification ni
données non publiques.

Pour le service lui-même : <geoplateforme@ign.fr>.
