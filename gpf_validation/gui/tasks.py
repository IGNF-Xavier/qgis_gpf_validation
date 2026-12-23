"""Exécution asynchrone des appels à l'API depuis l'interface graphique.

`QgsTask` est le mécanisme documenté par QGIS pour ce cas : le travail
s'exécute dans un thread géré par `QgsApplication.taskManager()`, et seul le
callback `on_finished` revient toucher aux widgets, sur le thread GUI.

Référence :
https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/tasks.html
"""

from __future__ import annotations

from typing import Callable

from qgis.core import QgsApplication, QgsTask

WorkFunction = Callable[[Callable[[], bool], Callable[[float], None]], object]

# Le gestionnaire de tâches ne garde pas l'objet Python : sans référence, il
# peut être ramassé avant que `on_finished` ne soit appelé.
_running: set = set()


def run_in_background(
    description: str,
    work: WorkFunction,
    on_success: Callable[[object], None],
    on_error: Callable[[BaseException], None],
    on_progress: Callable[[float], None] | None = None,
) -> QgsTask:
    """Exécute `work(is_canceled, set_progress)` dans un `QgsTask`.

    `on_success`/`on_error`/`on_progress` sont rappelés sur le thread GUI :
    il est donc sûr d'y manipuler des widgets Qt.
    """
    holder: list = []

    def _run(task: QgsTask):
        return work(task.isCanceled, task.setProgress)

    def _finished(exception: BaseException | None, result: object = None) -> None:
        _running.discard(holder[0])
        if exception is None:
            on_success(result)
        else:
            on_error(exception)

    task = QgsTask.fromFunction(description, _run, on_finished=_finished)
    holder.append(task)
    _running.add(task)
    if on_progress is not None:
        task.progressChanged.connect(on_progress)
    QgsApplication.taskManager().addTask(task)
    return task
