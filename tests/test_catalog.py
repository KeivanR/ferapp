"""Tests de catalog.py et du fichier config/recettes.toml (catalogue de l'onglet Recettes)."""

import textwrap
from pathlib import Path

import pytest

from catalog import build_catalog
from config import ConfigError, load_recipe_catalog
from nutrition import ALL_KEYS, default_unit_for, load_foods, merge_foods, normalize

ROOT = Path(__file__).parent.parent
FOODS = load_foods(Path(__file__).parent / "foods_demo.csv")


def write(tmp_path, text: str) -> Path:
    path = tmp_path / "recettes.toml"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


SOUPE = """
    [[recipes]]
    name = "Soupe test"
    category = "Soupe"
    servings = 2
    ingredients = [["lentilles cuites", 300], ["carotte cuite", 100]]
"""


def test_recipe_is_computed_with_a_portion(tmp_path):
    catalog = build_catalog(load_recipe_catalog(write(tmp_path, SOUPE)), FOODS)
    soup = catalog[normalize("Soupe test")]
    lentils, carrot = FOODS[normalize("lentilles cuites")], FOODS[normalize("carotte cuite")]
    expected = (lentils["per100"]["fer"] * 3 + carrot["per100"]["fer"]) / 400 * 100
    assert soup["per100"]["fer"] == pytest.approx(expected)
    assert soup["recipe"] and soup["catalog"] and not soup["custom"]
    assert soup["portion"] == {"label": "part", "grams": 200}
    # la portion sert d'unité par défaut (« 1 part ») pour la saisie d'un repas
    assert default_unit_for("Soupe test", merge_foods({**FOODS, **catalog}, [])) == {"label": "part", "grams": 200}


def test_final_weight_changes_the_portion_and_the_concentration(tmp_path):
    catalog = build_catalog(load_recipe_catalog(write(tmp_path, SOUPE + "    final_weight = 300\n")), FOODS)
    soup = catalog[normalize("Soupe test")]
    assert soup["portion"]["grams"] == 150
    assert soup["per100"]["fer"] > 0 and set(soup["per100"]) == set(ALL_KEYS)


def test_unknown_ingredient_or_taken_name_is_refused(tmp_path):
    bad = SOUPE.replace("carotte cuite", "carotte imaginaire")
    with pytest.raises(ConfigError, match="carotte imaginaire"):
        build_catalog(load_recipe_catalog(write(tmp_path, bad)), FOODS)
    taken = SOUPE.replace("Soupe test", "Baguette")
    with pytest.raises(ConfigError, match="déjà"):
        build_catalog(load_recipe_catalog(write(tmp_path, taken)), FOODS)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[[recettes]]\nname = 'x'\n", "blocs inconnus"),
        (SOUPE.replace("servings = 2", "servings = 0"), "servings"),
        (SOUPE.replace("    category", "    couleur = 'rouge'\n    category"), "clés inconnues"),
        (SOUPE.replace('[["lentilles cuites", 300], ["carotte cuite", 100]]', '[["lentilles cuites"]]'), "ingrédient"),
        (SOUPE + SOUPE, "déjà utilisé"),
    ],
)
def test_invalid_catalog_is_rejected(tmp_path, text, expected):
    with pytest.raises(ConfigError, match=expected):
        load_recipe_catalog(write(tmp_path, text))


def test_shipped_catalog_matches_foods_csv():
    path = ROOT / "foods.csv"
    if not path.exists():
        pytest.skip("foods.csv non généré")
    catalog = build_catalog(load_recipe_catalog(), load_foods(path))
    assert len(catalog) >= 20
    assert all(r["portion"]["grams"] > 0 for r in catalog.values())
