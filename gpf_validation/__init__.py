"""Point d'entrée requis par QGIS pour charger le plugin."""


def classFactory(iface):
    from .plugin import GpfValidationPlugin

    return GpfValidationPlugin(iface)
