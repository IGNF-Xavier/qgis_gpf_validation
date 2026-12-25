"""Structures de données pures (aucune dépendance à QGIS ou Qt).

Garder ces classes indépendantes du binding Qt permet de les tester avec un
simple `pytest`, sans installation de QGIS.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .constants import ISSUE_LEVELS, STATUS_LABELS


@dataclass(frozen=True)
class Referentiel:
    """Un référentiel (modèle de validation) proposé dans le catalogue."""

    nom: str
    url_doc: str
    titre: str = ""
    famille: str = ""
    source: str = ""
    plugins: str = ""

    @property
    def display_label(self) -> str:
        return self.titre or self.nom or self.url_doc

    def to_row(self) -> tuple:
        """Représentation tabulaire, dans l'ordre des colonnes du catalogue."""
        return (self.nom, self.titre, self.famille, self.source, self.plugins, self.url_doc)

    def to_dict(self) -> dict:
        return {
            "nom": self.nom,
            "titre": self.titre,
            "famille": self.famille,
            "source": self.source,
            "plugins": self.plugins,
            "url_doc": self.url_doc,
        }

    @classmethod
    def from_row(cls, row: dict) -> Referentiel:
        def text(*keys: str) -> str:
            return next((str(row[k]).strip() for k in keys if row.get(k)), "")

        # "type" / "mandataire" : clés des entrées enregistrées par la v1.0.
        return cls(
            nom=text("nom"),
            titre=text("titre"),
            famille=text("famille", "type"),
            source=text("source", "mandataire"),
            plugins=text("plugins"),
            url_doc=text("url_doc"),
        )


@dataclass(frozen=True)
class ValidationIssue:
    """Un message du rapport renvoyé par `GET /validations/{id}` (`results`)."""

    code: str = ""
    level: str = ""
    message: str = ""
    file: str = ""
    file_model: str = ""
    attribute: str = ""
    feature_id: str = ""

    @classmethod
    def from_json(cls, data: dict) -> ValidationIssue:
        def text(key: str) -> str:
            return str(data.get(key) or "")

        return cls(
            code=text("code"),
            level=text("level").upper(),
            message=text("message"),
            file=text("file"),
            file_model=text("fileModel"),
            attribute=text("attribute"),
            feature_id=text("featureId"),
        )


@dataclass
class ValidationSummary:
    """Une validation, telle que renvoyée par la liste ou le détail."""

    validation_id: str
    status: str = ""
    dataset_name: str = ""
    created: str = ""
    started: str = ""
    finished: str = ""
    model: str | None = None
    srs: str | None = None
    normalize: bool | None = None
    max_errors: int | None = None
    plugins: Any | None = None
    encoding: str | None = None
    message: str | None = None
    issues: list = field(default_factory=list)
    #: Faux quand l'API renvoie un champ `results` qui n'est pas une liste :
    #: l'absence de messages ne signifie alors pas l'absence d'erreurs.
    issues_readable: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> ValidationSummary:
        """Relit la sortie `OUT_JSON` de `geopf_get_validation` (`dataclasses.asdict`)."""
        issues = [ValidationIssue(**issue) for issue in data.get("issues") or []]
        return cls(**{**data, "issues": issues})

    @classmethod
    def from_listing(cls, item: dict) -> ValidationSummary:
        """Relit une entrée de la sortie `OUT_LIST_JSON` de `geopf_list_validations`."""
        arguments = {key: item.get(key) for key in ("model", "srs", "normalize", "max-errors", "plugins", "encoding")}
        return cls.from_json({**item, "arguments": arguments})

    @property
    def status_code(self) -> str:
        return (self.status or "").upper()

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status_code, self.status or "?")

    @property
    def is_success(self) -> bool:
        """Le traitement est allé à son terme (les données peuvent contenir des erreurs)."""
        return self.status_code == "SUCCESS"

    @property
    def is_finished(self) -> bool:
        return bool(self.finished) or self.status_code in ("SUCCESS", "FAILURE", "DELETED")

    @property
    def is_deleted(self) -> bool:
        return self.status_code == "DELETED"

    @property
    def can_abort(self) -> bool:
        # L'API répond 409 pour toute validation qui n'est pas en cours.
        return self.status_code == "PROGRESS"

    @property
    def has_normalized_output(self) -> bool:
        return self.is_success and bool(self.normalize)

    def level_counts(self) -> dict:
        """Nombre de messages par niveau, du plus grave au moins grave."""
        counts = Counter(issue.level for issue in self.issues)
        return {level: counts[level] for level in ISSUE_LEVELS if counts[level]}

    @classmethod
    def from_json(cls, data: dict) -> ValidationSummary:
        args = data.get("arguments") or {}
        results = data.get("results")
        issues = [ValidationIssue.from_json(r) for r in results if isinstance(r, dict)] if isinstance(results, list) else []
        return cls(
            validation_id=str(data.get("validationID") or ""),
            status=str(data.get("status") or ""),
            dataset_name=str(data.get("dataset_name") or ""),
            created=str(data.get("created") or ""),
            started=str(data.get("started") or ""),
            finished=str(data.get("finished") or ""),
            model=args.get("model"),
            srs=args.get("srs"),
            normalize=args.get("normalize"),
            max_errors=args.get("max-errors"),
            plugins=args.get("plugins"),
            encoding=args.get("encoding"),
            message=data.get("message"),
            issues=issues,
            issues_readable=results is None or isinstance(results, list),
        )


def format_date(value: str) -> str:
    """`2026-01-12T15:19:10.03Z` -> `2026-01-12 15:19` (heure UTC de l'API)."""
    return (value or "")[:16].replace("T", " ")
