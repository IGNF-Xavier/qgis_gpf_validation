"""Client HTTP synchrone unique, partagé par tout le plugin.

Cette classe est l'unique point d'entrée réseau : un bug corrigé ici l'est
partout.

Notes d'implémentation :
- `QgsNetworkAccessManager.instance()` renvoie une instance par thread ; il
  est donc sûr d'appeler ce client aussi bien depuis le thread GUI que depuis
  une tâche d'arrière-plan (`QgsTask`).
- Les appels restent synchrones (boucle d'événements locale) : c'est le
  modèle attendu par `QgsProcessingAlgorithm.processAlgorithm`. Pour un usage
  depuis l'interface, `gui/tasks.py` délègue l'appel à un `QgsTask` afin de ne
  jamais bloquer l'UI.
- `exec()` et non `exec_()` : ce dernier n'existe plus sous PyQt6 (QGIS 4).
"""

from __future__ import annotations

import json
import os
from typing import Callable, Optional

from qgis.core import QgsApplication, QgsNetworkAccessManager
from qgis.PyQt.QtCore import QByteArray, QEventLoop, QFile, QIODevice, QTimer, QUrl
from qgis.PyQt.QtNetwork import QHttpMultiPart, QHttpPart, QNetworkReply, QNetworkRequest

from ..core.exceptions import AuthConfigMissingError, GpfValidationError
from ..core.files import archive_content_type
from ..core.responses import HttpResponse

ProgressCallback = Optional[Callable[[int, int], None]]
IsCanceledCallback = Optional[Callable[[], bool]]


class NetworkClient:
    """Enveloppe fine autour de `QgsNetworkAccessManager` + `QgsAuthManager`."""

    def __init__(self, authcfg: str = ""):
        self._authcfg = authcfg or ""

    # ------------------------------------------------------------------
    # Helpers internes
    # ------------------------------------------------------------------
    def _request(self, url: str, authenticated: bool = True) -> QNetworkRequest:
        request = QNetworkRequest(QUrl(url))
        # Jamais de cache : sur une erreur 5xx, Qt ressert sinon la copie en
        # cache comme une réponse réussie (états périmés, fichiers corrompus).
        request.setAttribute(
            QNetworkRequest.Attribute.CacheLoadControlAttribute, QNetworkRequest.CacheLoadControl.AlwaysNetwork
        )
        request.setAttribute(QNetworkRequest.Attribute.CacheSaveControlAttribute, False)
        if authenticated and self._authcfg:
            result = QgsApplication.authManager().updateNetworkRequest(request, self._authcfg)
            applied = result[0] if isinstance(result, tuple) else result
            if not applied:
                raise AuthConfigMissingError(
                    f"La configuration d'authentification « {self._authcfg} » n'a pas pu être appliquée."
                )
        return request

    @staticmethod
    def _wait(reply: QNetworkReply) -> QNetworkReply:
        loop = QEventLoop()
        reply.finished.connect(loop.quit)
        if not reply.isFinished():
            loop.exec()
        return reply

    @staticmethod
    def _to_response(reply: QNetworkReply) -> HttpResponse:
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        body = bytes(reply.readAll().data())
        headers = {
            bytes(key).decode("latin-1"): bytes(value).decode("latin-1") for key, value in reply.rawHeaderPairs()
        }
        error = "" if reply.error() == QNetworkReply.NetworkError.NoError else reply.errorString()
        reply.deleteLater()
        return HttpResponse(int(status) if status is not None else 0, body, headers, error)

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------
    def get(self, url: str, authenticated: bool = True) -> HttpResponse:
        request = self._request(url, authenticated)
        nam = QgsNetworkAccessManager.instance()
        return self._to_response(self._wait(nam.get(request)))

    def post(self, url: str) -> HttpResponse:
        """POST sans corps (ex. annulation d'une validation)."""
        request = self._request(url)
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        nam = QgsNetworkAccessManager.instance()
        return self._to_response(self._wait(nam.post(request, QByteArray())))

    def delete(self, url: str) -> HttpResponse:
        request = self._request(url)
        nam = QgsNetworkAccessManager.instance()
        return self._to_response(self._wait(nam.sendCustomRequest(request, b"DELETE", QByteArray())))

    def request_json(self, method: str, url: str, payload: dict) -> HttpResponse:
        request = self._request(url)
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        body = QByteArray(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        nam = QgsNetworkAccessManager.instance()
        reply = nam.sendCustomRequest(request, method.upper().encode("ascii"), body)
        return self._to_response(self._wait(reply))

    def upload_multipart_file(
        self,
        url: str,
        file_path: str,
        file_field_name: str = "file",
        progress_cb: ProgressCallback = None,
        is_canceled_cb: IsCanceledCallback = None,
    ) -> HttpResponse:
        """Envoie un fichier en `multipart/form-data`, en streaming (pas de
        chargement intégral en mémoire), avec suivi de progression et
        annulation coopérative optionnels.
        """
        request = self._request(url)
        multipart = QHttpMultiPart(QHttpMultiPart.ContentType.FormDataType)

        file_device = QFile(file_path)
        if not file_device.open(QIODevice.OpenModeFlag.ReadOnly):
            raise GpfValidationError(f"Impossible d'ouvrir le fichier à envoyer : {file_path}")

        filename = os.path.basename(file_path).replace('"', "_")
        disposition = f'form-data; name="{file_field_name}"; filename="{filename}"'
        file_part = QHttpPart()
        # En-tête brut : `setHeader` abîmerait les accents du nom de fichier.
        file_part.setRawHeader(b"Content-Disposition", disposition.encode("utf-8"))
        file_part.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, archive_content_type(file_path))
        file_part.setBodyDevice(file_device)
        file_device.setParent(multipart)
        multipart.append(file_part)

        nam = QgsNetworkAccessManager.instance()
        reply = nam.post(request, multipart)
        multipart.setParent(reply)

        if progress_cb is not None:
            reply.uploadProgress.connect(lambda sent, total: progress_cb(int(sent), int(total)))

        watchdog = None
        if is_canceled_cb is not None:
            watchdog = QTimer()
            watchdog.setInterval(200)
            watchdog.timeout.connect(lambda: reply.abort() if is_canceled_cb() and reply.isRunning() else None)
            watchdog.start()

        self._wait(reply)
        if watchdog is not None:
            watchdog.stop()
        return self._to_response(reply)
