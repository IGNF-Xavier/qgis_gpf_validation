"""Exécution asynchrone des appels à l'API depuis l'interface graphique.

Le plugin d'origine exécutait `processing.run(...)` directement dans le
thread GUI, avec ce commentaire explicite : « EXÉCUTION DES ALGOS DANS LE
THREAD GUI (pas de QgsTask) pour éviter les crashs Qt/Windows ». En
pratique cela gèle l'interface pendant tout le téléversement (l'utilisateur
ne peut plus rien faire d'autre dans QGIS).

`QgsTask` est le mécanisme documenté par QGIS pour ce cas précis : le
travail s'exécute dans un thread dédié géré par
`QgsApplication.taskManager()`, et seul le callback `on_finished` doit
revenir toucher aux widgets — ce que `QgsTask.fromFunction` garantit en
l'exécutant sur le thread GUI.

Référence :
https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/tasks.html
"""

from __future__ import annotations

from typing import Callable

from qgis.core import QgsApplication, QgsTask

WorkFunction = Callable[[Callable[[], bool], Callable[[float], None]], object]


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

    def _run(task: QgsTask):
        return work(task.isCanceled, task.setProgress)

    def _finished(exception: BaseException | None, result: object = None) -> None:
        if exception is None:
            on_success(result)
        else:
            on_error(exception)

    task = QgsTask.fromFunction(description, _run, on_finished=_finished)
    if on_progress is not None:
        task.progressChanged.connect(on_progress)
    QgsApplication.taskManager().addTask(task)
    return task
