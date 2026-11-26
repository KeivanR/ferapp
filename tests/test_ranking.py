"""Tests de ranking.py : classer des aliments et des recettes par nutriment(s)."""

import pytest

from ranking import coverage, rank_by_coverage, rank_by_nutrient, search_filter


def food(name, **per100):
    return {"name": name, "per100": per100}


FOODS = [food("Épinard", fer=2.7, calcium=140), food("Lentille", fer=3.3, calcium=20), food("Pomme", fer=0.1)]
PER_100 = lambda f: 100  # noqa: E731


def test_rank_by_nutrient_both_ways_and_by_portion():
    assert [f["name"] for f in rank_by_nutrient(FOODS, "fer", PER_100)] == ["Lentille", "Épinard", "Pomme"]
    assert [f["name"] for f in rank_by_nutrient(FOODS, "fer", PER_100, descending=False)][0] == "Pomme"
    portions = {"Épinard": 200, "Lentille": 100, "Pomme": 150}
    ranked = rank_by_nutrient(FOODS, "fer", lambda f: portions[f["name"]])
    assert ranked[0]["name"] == "Épinard"  # 200 g d'épinards : 5,4 mg


def test_coverage_caps_each_nutrient_and_ignores_those_without_reference():
    refs = {"fer": 10.0, "calcium": 100.0, "fructose": None}
    # fer 33 %, calcium 20 % -> moyenne 26,5 %
    assert coverage(FOODS[1], 100, ["fer", "calcium"], refs) == pytest.approx((0.33 + 0.20) / 2)
    # calcium 140 % plafonné à 100 %
    assert coverage(FOODS[0], 100, ["fer", "calcium"], refs) == pytest.approx((0.27 + 1.0) / 2)
    assert coverage(FOODS[0], 100, ["fructose"], refs) is None


def test_rank_by_coverage_prefers_foods_covering_several_needs():
    refs = {"fer": 10.0, "calcium": 100.0}
    ranked = rank_by_coverage(FOODS, ["fer", "calcium"], refs, PER_100)
    assert [f["name"] for f in ranked] == ["Épinard", "Lentille", "Pomme"]
    # un seul nutriment : classement par quantité
    assert rank_by_coverage(FOODS, ["fer"], refs, PER_100)[0]["name"] == "Lentille"


def test_search_filter_ignores_case_and_accents():
    assert [f["name"] for f in search_filter(FOODS, "EPI")] == ["Épinard"]
    assert len(search_filter(FOODS, "")) == 3
