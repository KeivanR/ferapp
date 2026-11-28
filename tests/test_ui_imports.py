"""Chaque écran se charge : en particulier, les tailles qu'il lit dans config/tailles.toml
(SIZES["section"]["clé"]) existent toutes. Une faute de frappe y ferait planter l'app au
démarrage ; ce test la signale avant."""

import importlib
from pathlib import Path

import pytest

UI_MODULES = sorted(p.stem for p in (Path(__file__).parent.parent / "ui").glob("*.py") if p.stem != "__init__")


@pytest.mark.parametrize("name", UI_MODULES)
def test_ui_module_imports(name):
    importlib.import_module(f"ui.{name}")
