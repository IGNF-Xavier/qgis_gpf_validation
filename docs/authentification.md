# Authentification

L'API Validation exige une connexion **OAuth2** à votre compte Géoplateforme. Le plugin ne voit
jamais votre mot de passe : il utilise une configuration du **gestionnaire d'authentification de
QGIS**, désignée par son identifiant (`authcfg`).

## Avec l'extension officielle Géoplateforme (recommandé)

1. Installez l'extension [**Géoplateforme**](https://plugins.qgis.org/plugins/geoplateforme/)
   depuis le gestionnaire d'extensions de QGIS
   ([sa documentation](https://geoplateforme.github.io/plugin-qgis-geoplateforme/)).
2. Connectez-vous avec son bouton de connexion : une page s'ouvre dans votre navigateur.
3. Ouvrez **Géoplateforme – Validation**, onglet **Paramètres**.
4. Choisissez la configuration OAuth2 qu'elle a créée (son nom commence par `geoplateforme`).
5. **Enregistrer les paramètres**.

![Onglet Paramètres](images/parametres.png)

!!! warning "Après une reconnexion"
    L'extension officielle recrée sa configuration à chaque nouvelle connexion. Si le plugin de
    validation signale que la configuration ne peut pas être appliquée, resélectionnez-la dans
    l'onglet Paramètres.

## Configuration manuelle

Vous pouvez créer vous-même une configuration OAuth2 (**Préférences ▸ Options ▸
Authentification**), flux « code d'autorisation » :

| Champ | Valeur |
| --- | --- |
| URL de requête | `https://sso.geopf.fr/realms/geoplateforme/protocol/openid-connect/auth` |
| URL du jeton | `https://sso.geopf.fr/realms/geoplateforme/protocol/openid-connect/token` |

L'identifiant client à utiliser est à demander au support de la Géoplateforme
(<geoplateforme@ign.fr>).

## Vérifier que tout fonctionne

Onglet **Validations**, bouton **Lister** : si la liste s'affiche (même vide), l'authentification
est bonne.
