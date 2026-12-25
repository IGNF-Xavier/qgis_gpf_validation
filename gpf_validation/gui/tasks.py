"""Exécution, depuis la fenêtre, des algorithmes Processing du plugin.

La fenêtre ne parle pas à l'API : chaque action lance l'algorithme correspondant, le même que dans la
boîte à outils et les modèles. `QgsProcessingAlgRunnerTask` l'exécute en arrière-plan ; les rappels
reviennent sur le thread GUI, où l'on peut toucher aux widgets.

Référence :
https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/tasks.html
"""

from __future__ import annotations

from typing import Callable

from qgis.core import (
    QgsApplication,
    QgsProcessingAlgRunnerTask,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProject,
)

PROVIDER_PREFIX = "gpf_validation:"

# Le gestionnaire de tâches ne garde pas les objets Python : sans référence, ils
# peuvent être ramassés avant la fin de l'algorithme.
_running: set = set()


class CollectingFeedback(QgsProcessingFeedback):
    """Retient les messages d'un algorithme pour les montrer dans la fenêtre."""

    def __init__(self):
        super().__init__(False)
        self.infos: list = []
        self.errors: list = []

    def pushInfo(self, info):  # noqa: N802 - imposé par l'API QGIS
        self.infos.append(info)
        super().pushInfo(info)

    def reportError(self, error, fatalError=False):  # noqa: N802, N803 - imposé par l'API QGIS
        self.errors.append(error)
        super().reportError(error, fatalError)


def run_algorithm(
    name: str,
    parameters: dict,
    on_success: Callable[[dict, CollectingFeedback], None],
    on_error: Callable[[str, CollectingFeedback], None],
    on_progress: Callable[[float], None] | None = None,
):
    """Lance `gpf_validation:<name>` en arrière-plan."""
    feedback = CollectingFeedback()
    algorithm = QgsApplication.processingRegistry().algorithmById(PROVIDER_PREFIX + name)
    if algorithm is None:
        on_error("Algorithmes Processing introuvables : vérifiez que l'extension est bien activée.", feedback)
        return None

    context = QgsProcessingContext()
    context.setProject(QgsProject.instance())
    task = QgsProcessingAlgRunnerTask(algorithm, parameters, context, feedback)
    holder = (task, context, feedback)

    def _executed(successful: bool, results: dict) -> None:
        _running.discard(holder)
        if successful:
            on_success(results, feedback)
        else:
            on_error(" ".join(feedback.errors) or "Traitement interrompu.", feedback)

    _running.add(holder)
    task.executed.connect(_executed)
    if on_progress is not None:
        task.progressChanged.connect(on_progress)
    QgsApplication.taskManager().addTask(task)
    return task
