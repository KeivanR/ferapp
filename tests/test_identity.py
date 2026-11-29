"""L'identité de l'app (bundle_id) ne doit jamais changer : le téléphone y rattache les données
de l'utilisateur. La changer ferait une autre app, qui repartirait de zéro (voir pyproject.toml)."""

import tomllib
from pathlib import Path

APP_IDENTITY = "com.example.nutri_suivi"  # celle des versions déjà installées (ex-Nutri-Suivi)


def test_bundle_id_never_changes():
    with open(Path(__file__).parent.parent / "pyproject.toml", "rb") as f:
        flet = tomllib.load(f)["tool"]["flet"]
    assert flet["bundle_id"] == APP_IDENTITY
