"""Catalogue de recettes (config/recettes.toml) : chaque recette devient un aliment comme les
autres, calculé à partir de ses ingrédients, avec une portion « 1 part ».

Logique pure, sans Flet, testée dans tests/test_catalog.py. Les recettes du catalogue
s'ajoutent à la base Ciqual pour former la « base » de l'app (voir ui/app.py) : on peut les
noter dans un repas, les classer par nutriment (onglet Recettes) et les comparer.

Une recette du catalogue, en tant qu'aliment :
  {"name", "per100", "custom": False, "recipe": True, "catalog": True,
   "category", "servings", "ingredients": [{"food", "grams"}], "final_weight",
   "portion": {"label": "part", "grams": poids d'une part}}
"""

from __future__ import annotations

from config import ConfigError
from nutrition import normalize, recipe_per100

PORTION_LABEL = "part"  # unité d'une recette du catalogue : « 2 parts »


def build_catalog(recipes: list[dict], official: dict[str, dict]) -> dict[str, dict]:
    """Calcule les recettes de `recipes` (config.load_recipe_catalog) à partir des aliments de
    `official` (foods.csv). Retourne {nom_normalisé: aliment}, à fusionner avec `official`.

    Lève ConfigError (message affichable) si un ingrédient est introuvable ou si le nom d'une
    recette est déjà celui d'un aliment de foods.csv."""
    catalog: dict[str, dict] = {}
    for recipe in recipes:
        where = f"recettes.toml, « {recipe['name']} »"
        key = normalize(recipe["name"])
        if key in official:
            raise ConfigError(f"{where} : ce nom est déjà celui d'un aliment de foods.csv, choisis-en un autre")
        ingredients = []
        for ing in recipe["ingredients"]:
            food = official.get(normalize(ing["food"]))
            if food is None:
                raise ConfigError(
                    f"{where} : ingrédient introuvable « {ing['food']} » "
                    "(il faut le nom exact d'un aliment de foods.csv)"
                )
            ingredients.append({"food": food["name"], "grams": ing["grams"]})
        weight = recipe["final_weight"] or sum(i["grams"] for i in ingredients)
        catalog[key] = {
            "name": recipe["name"],
            "per100": recipe_per100(ingredients, official, recipe["final_weight"]),
            "custom": False,
            "recipe": True,
            "catalog": True,
            "category": recipe["category"],
            "servings": recipe["servings"],
            "ingredients": ingredients,
            "final_weight": recipe["final_weight"],
            "portion": {"label": PORTION_LABEL, "grams": round(weight / recipe["servings"])},
        }
    return catalog
