"""Réponses HTTP et leur interprétation (sans Qt ni QGIS)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field


@dataclass
class HttpResponse:
    status_code: int
    body: bytes = b""
    headers: dict = field(default_factory=dict)
    error_string: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300

    def header(self, name: str) -> str:
        wanted = name.lower()
        return next((value for key, value in self.headers.items() if key.lower() == wanted), "")


def error_detail(body: bytes) -> str:
    """Message lisible à partir d'un corps d'erreur (`application/problem+json`)."""
    if not body:
        return ""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        data = None
    if isinstance(data, dict):
        text = data.get("detail") or data.get("title") or data.get("message")
        if text:
            return str(text)
    return body[:300].decode("utf-8", "ignore")


def unwrap_multipart(body: bytes, content_type: str) -> bytes:
    """Extrait le fichier d'une réponse réellement encodée en multipart.

    La spécification annonce `multipart/form-data` pour les téléchargements.
    Le corps n'est découpé que s'il commence bien par le séparateur annoncé ;
    sinon il est déjà le fichier et il est rendu tel quel.
    """
    match = re.search(r'boundary="?([^";]+)"?', content_type or "", re.IGNORECASE)
    if not content_type.lower().startswith("multipart/") or not match:
        return body
    delimiter = b"--" + match.group(1).encode("latin-1", "ignore")
    if not body.startswith(delimiter):
        return body
    start = body.find(b"\r\n\r\n")
    end = body.find(b"\r\n" + delimiter, start + 4)
    if start < 0 or end < 0:
        return body
    return body[start + 4 : end]
