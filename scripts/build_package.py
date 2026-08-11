#!/usr/bin/env python3
"""Construit l'archive ZIP du plugin, prête pour l'installation dans QGIS.

Usage :
    python scripts/build_package.py

Produit `dist/gpf_validation-<version>.zip`. Le contenu du ZIP est un
unique dossier racine `gpf_validation/` : décompresser directement dans
le dossier des plugins QGIS installe le plugin.
"""

from __future__ import annotations

import configparser
import fnmatch
import os
import sys
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_DIR = os.path.join(REPO_ROOT, "gpf_validation")
DIST_DIR = os.path.join(REPO_ROOT, "dist")

EXCLUDE_PATTERNS = ("__pycache__", "*.pyc", "*.pyo", ".pytest_cache", "*.zip", "*~")


def read_version() -> str:
    parser = configparser.ConfigParser()
    parser.read(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8")
    return parser.get("general", "version", fallback="0.0.0")


def is_excluded(name: str) -> bool:
    return any(fnmatch.fnmatch(name, pattern) for pattern in EXCLUDE_PATTERNS)


def build_zip(output_path: str) -> int:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    file_count = 0
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for root, dirs, files in os.walk(PLUGIN_DIR):
            dirs[:] = sorted(d for d in dirs if not is_excluded(d))
            for file_name in sorted(files):
                if is_excluded(file_name):
                    continue
                full_path = os.path.join(root, file_name)
                arcname = os.path.join("gpf_validation", os.path.relpath(full_path, PLUGIN_DIR))
                archive.write(full_path, arcname)
                file_count += 1
    return file_count


def main() -> int:
    version = read_version()
    output_path = os.path.join(DIST_DIR, f"gpf_validation-{version}.zip")
    file_count = build_zip(output_path)
    print(f"Archive créée : {output_path} ({file_count} fichier(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
