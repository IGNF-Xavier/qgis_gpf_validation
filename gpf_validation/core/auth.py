"""Choix de la configuration d'authentification (sans Qt ni QGIS)."""

from __future__ import annotations


def resolve_authcfg(chosen: str, official: str, available) -> str:
    """Identifiant `authcfg` à utiliser, ou chaîne vide.

    `chosen` est celui enregistré par ce plugin, `official` celui de
    l'extension « Géoplateforme ». Cette dernière recrée sa configuration à
    chaque connexion : un identifiant mémorisé qui n'est plus dans
    `available` est ignoré.
    """
    for candidate in (chosen, official):
        if candidate and candidate in available:
            return candidate
    return ""
