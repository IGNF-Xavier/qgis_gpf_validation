"""Structures de données pures (aucune dépendance à QGIS ou Qt).

Garder ces classes indépendantes du binding Qt permet de les tester avec un
simple `pytest`, sans installation de QGIS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Referentiel:
    """Un référentiel (schéma de validation) proposé dans le catalogue."""

    nom: str
    titre: str
    type: str = ""
    mandataire: str = ""
    url_doc: str = ""
    versions: tuple = field(default_factory=tuple)
    statut: str = ""

    @property
    def latest_version(self) -> str:
        return self.versions[-1] if self.versions else "?"

    @property
    def display_label(self) -> str:
        titre = self.titre or self.nom or self.url_doc
        statut = self.statut or "?"
        return f"{titre} (v{self.latest_version} — {statut})"

    def to_row(self) -> tuple:
        """Représentation tabulaire, dans l'ordre des colonnes du catalogue."""
        return (
            self.nom,
            self.titre,
            self.type,
            self.mandataire,
            self.url_doc,
            "|".join(self.versions),
            self.statut,
        )

    @classmethod
    def from_row(cls, row: dict) -> Referentiel:
        versions_raw = (row.get("versions") or "").strip()
        versions = tuple(v.strip() for v in versions_raw.split("|") if v.strip())
        return cls(
            nom=(row.get("nom") or "").strip(),
            titre=(row.get("titre") or "").strip(),
            type=(row.get("type") or "").strip(),
            mandataire=(row.get("mandataire") or "").strip(),
            url_doc=(row.get("url_doc") or "").strip(),
            versions=versions,
            statut=(row.get("statut") or "").strip(),
        )


@dataclass
class ValidationSummary:
    """Vue synthétique d'une validation, telle que renvoyée par l'API liste."""

    validation_id: str
    status: str = ""
    dataset_name: str = ""
    created: str = ""
    model: str | None = None
    srs: str | None = None
    normalize: bool | None = None
    max_errors: int | None = None
    plugins: Any | None = None
    encoding: str | None = None
    message: str | None = None

    @property
    def is_success(self) -> bool:
        return (self.status or "").upper() == "SUCCESS"

    @property
    def has_normalized_output(self) -> bool:
        return self.is_success and bool(self.normalize)

    @classmethod
    def from_json(cls, data: dict) -> ValidationSummary:
        args = data.get("arguments") or {}
        return cls(
            validation_id=str(data.get("validationID") or ""),
            status=str(data.get("status") or ""),
            dataset_name=str(data.get("dataset_name") or ""),
            created=str(data.get("created") or ""),
            model=args.get("model"),
            srs=args.get("srs"),
            normalize=args.get("normalize"),
            max_errors=args.get("max-errors"),
            plugins=args.get("plugins"),
            encoding=args.get("encoding"),
            message=data.get("message"),
        )
