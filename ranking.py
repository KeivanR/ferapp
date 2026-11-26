"""Classer des aliments ou des recettes selon ce qu'ils apportent (onglets Aliments et Recettes).

Logique pure, sans Flet, testée dans tests/test_ranking.py.

  - un nutriment : on classe par quantité apportée (mg, g...) ;
  - plusieurs nutriments (onglet Recettes) : leurs unités diffèrent, on classe donc par
    « couverture » : la part moyenne de leurs repères couverte, chaque nutriment plafonné à
    100 % (une recette très riche en un seul nutriment ne passe pas devant une recette qui en
    couvre bien plusieurs). Seuls les nutriments qui ont un repère comptent.

`grams_for(aliment)` donne la quantité comparée de chaque aliment : 100 g, ou sa portion
habituelle (voir comparison.compared_grams).
"""

from __future__ import annotations

from typing import Callable

from nutrition import intake_ratio, normalize


def amount_in(food: dict, key: str, grams: float) -> float:
    """Quantité du nutriment `key` dans `grams` g de l'aliment."""
    return food["per100"].get(key, 0.0) * grams / 100


def search_filter(foods: list[dict], query: str) -> list[dict]:
    """Les aliments dont le nom contient tous les mots de `query` (casse et accents ignorés)."""
    words = normalize(query).split()
    return [f for f in foods if all(w in normalize(f["name"]) for w in words)]


def rank_by_nutrient(
    foods: list[dict], key: str, grams_for: Callable[[dict], float], descending: bool = True
) -> list[dict]:
    """`foods` du plus riche au moins riche en `key` (ou l'inverse), à quantité `grams_for`.
    À égalité, par ordre alphabétique."""
    return sorted(
        foods,
        key=lambda f: ((-1 if descending else 1) * amount_in(f, key, grams_for(f)), normalize(f["name"])),
    )


def coverage(food: dict, grams: float, keys: list[str], references: dict[str, float | None]) -> float | None:
    """Part moyenne des repères de `keys` couverte par `grams` g de l'aliment (chaque nutriment
    plafonné à 1.0) ; None si aucun de ces nutriments n'a de repère."""
    ratios = [intake_ratio(amount_in(food, k, grams), references.get(k)) for k in keys]
    ratios = [min(r, 1.0) for r in ratios if r is not None]
    return sum(ratios) / len(ratios) if ratios else None


def rank_by_coverage(
    foods: list[dict],
    keys: list[str],
    references: dict[str, float | None],
    grams_for: Callable[[dict], float],
    descending: bool = True,
) -> list[dict]:
    """`foods` classés par coverage() sur `keys` (un seul nutriment : par quantité, voir
    rank_by_nutrient). À égalité, par ordre alphabétique."""
    if len(keys) == 1:
        return rank_by_nutrient(foods, keys[0], grams_for, descending)

    def score(food: dict) -> float:
        value = coverage(food, grams_for(food), keys, references) or 0.0
        return -value if descending else value

    return sorted(foods, key=lambda f: (score(f), normalize(f["name"])))
