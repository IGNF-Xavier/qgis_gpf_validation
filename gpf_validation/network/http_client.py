"""Client HTTP synchrone unique, partagé par tout le plugin.

Avant cette refonte, chaque algorithme Processing réimplémentait sa propre
copie de `_wait_for_reply` / `_inject_auth` / `http_get` / ... Cette classe
est l'unique point d'entrée réseau : un bug corrigé ici l'est partout.

Notes d'implémentation :
- `QgsNetworkAccessManager.instance()` renvoie une instance par thread
  depuis QGIS >= 3.6 ; il est donc sûr d'appeler ce client aussi bien
  depuis le thread GUI que depuis une tâche d'arrière-plan (`QgsTask`).
- Les appels restent synchrones (boucle d'événements locale) : c'est le
  modèle attendu par `QgsProcessingAlgorithm.processAlgorithm`, qui est
  lui-même déjà exécuté hors du thread GUI par le framework Processing.
  Pour un usage direct depuis l'interface, voir `gui/tasks.py` qui délègue
  l'appel à un `QgsTask` afin de ne jamais bloquer l'UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from qgis.core import QgsApplication, QgsNetworkAccessManager
from qgis.PyQt.QtCore import QByteArray, QEventLoop, QFile, QIODevice, QUrl
from qgis.PyQt.QtNetwork import QHttpMultiPart, QHttpPart, QNetworkReply, QNetworkRequest


@dataclass
class HttpResponse:
    status_code: int
    body: bytes = b""
    headers: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


ProgressCallback = Optional[Callable[[int, int], None]]
IsCanceledCallback = Optional[Callable[[], bool]]


class NetworkClient:
    """Enveloppe fine autour de `QgsNetworkAccessManager` + `QgsAuthManager`."""

    def __init__(self, authcfg: str = ""):
        self._authcfg = authcfg or ""

    # ------------------------------------------------------------------
    # Helpers internes
    # ------------------------------------------------------------------
    def _inject_auth(self, request: QNetworkRequest) -> None:
        if self._authcfg:
            QgsApplication.authManager().updateNetworkRequest(request, self._authcfg)

    @staticmethod
    def _wait(reply: QNetworkReply) -> QNetworkReply:
        loop = QEventLoop()
        reply.finished.connect(loop.quit)
        loop.exec_()
        return reply

    @staticmethod
    def _to_response(reply: QNetworkReply) -> HttpResponse:
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        body = bytes(reply.readAll().data())
        headers = {}
        try:
            for key, value in reply.rawHeaderPairs():
                headers[bytes(key).decode("utf-8", "ignore")] = bytes(value).decode("utf-8", "ignore")
        except Exception:
            pass
        reply.deleteLater()
        return HttpResponse(status_code=int(status) if status is not None else 0, body=body, headers=headers)

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------
    def get(self, url: str) -> HttpResponse:
        request = QNetworkRequest(QUrl(url))
        self._inject_auth(request)
        nam = QgsNetworkAccessManager.instance()
        reply = self._wait(nam.get(request))
        return self._to_response(reply)

    def delete(self, url: str) -> HttpResponse:
        request = QNetworkRequest(QUrl(url))
        self._inject_auth(request)
        nam = QgsNetworkAccessManager.instance()
        reply = self._wait(nam.sendCustomRequest(request, b"DELETE", QByteArray()))
        return self._to_response(reply)

    def request_json(self, method: str, url: str, payload: dict) -> HttpResponse:
        request = QNetworkRequest(QUrl(url))
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        self._inject_auth(request)

        import json

        body = QByteArray(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        nam = QgsNetworkAccessManager.instance()
        method_up = method.upper()
        if method_up == "POST":
            reply = nam.post(request, body)
        elif method_up == "PUT":
            reply = nam.put(request, body)
        elif method_up == "PATCH":
            reply = nam.sendCustomRequest(request, b"PATCH", body)
        else:
            raise ValueError(f"Méthode HTTP JSON non supportée : {method}")
        return self._to_response(self._wait(reply))

    def upload_multipart_file(
        self,
        url: str,
        file_path: str,
        file_field_name: str = "file",
        content_type: str = "application/zip",
        extra_fields: dict | None = None,
        progress_cb: ProgressCallback = None,
        is_canceled_cb: IsCanceledCallback = None,
    ) -> HttpResponse:
        """Envoie un fichier en `multipart/form-data`, en streaming (pas de
        chargement intégral en mémoire), avec suivi de progression et
        annulation coopérative optionnels.
        """
        multipart = QHttpMultiPart(QHttpMultiPart.ContentType.FormDataType)

        for name, value in (extra_fields or {}).items():
            part = QHttpPart()
            part.setHeader(QNetworkRequest.KnownHeaders.ContentDispositionHeader, f'form-data; name="{name}"')
            part.setBody(str(value).encode("utf-8"))
            multipart.append(part)

        file_device = QFile(file_path)
        if not file_device.open(QIODevice.OpenModeFlag.ReadOnly):
            raise OSError(f"Impossible d'ouvrir le fichier à envoyer : {file_path}")

        import os

        file_part = QHttpPart()
        file_part.setHeader(
            QNetworkRequest.KnownHeaders.ContentDispositionHeader,
            f'form-data; name="{file_field_name}"; filename="{os.path.basename(file_path)}"',
        )
        file_part.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, content_type)
        file_part.setBodyDevice(file_device)
        file_device.setParent(multipart)
        multipart.append(file_part)

        request = QNetworkRequest(QUrl(url))
        try:
            request.setAttribute(QNetworkRequest.Attribute.DoNotBufferUploadDataAttribute, True)
        except Exception:
            pass
        self._inject_auth(request)

        nam = QgsNetworkAccessManager.instance()
        reply = nam.post(request, multipart)
        multipart.setParent(reply)

        if progress_cb is not None:
            reply.uploadProgress.connect(lambda sent, total: progress_cb(int(sent), int(total)))

        if is_canceled_cb is not None:
            from qgis.PyQt.QtCore import QTimer

            watchdog = QTimer()
            watchdog.setInterval(200)

            def _check_cancel():
                if is_canceled_cb():
                    try:
                        reply.abort()
                    except Exception:
                        pass

            watchdog.timeout.connect(_check_cancel)
            watchdog.start()
            self._wait(reply)
            watchdog.stop()
        else:
            self._wait(reply)

        return self._to_response(reply)
