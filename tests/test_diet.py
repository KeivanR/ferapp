"""Tests de diet.py : filtre « Végétarien »."""

from config import load_config
from diet import VegetarianRules, name_is_vegetarian, vegetarian_verdicts
from nutrition import normalize

RULES = VegetarianRules.from_lists(
    ["boeuf", "poulet", "pâté", "crevette", "fruits de mer", "coque"],
    ["végétal", "végétale", "coeur de boeuf", "fruits à coque"],
)


def test_name_rules_whole_words_plurals_accents_and_exceptions():
    assert not name_is_vegetarian("Boeuf, steak haché", RULES)
    assert not name_is_vegetarian("Bœuf bourguignon", RULES)  # ligature
    assert not name_is_vegetarian("Crevettes, cuites", RULES)  # pluriel
    assert not name_is_vegetarian("Pâté de campagne", RULES)
    assert name_is_vegetarian("Pâte brisée", RULES)  # accents comptés : pâte n'est pas pâté
    assert name_is_vegetarian("Poulette de grain", RULES) is True  # mot entier seulement
    assert name_is_vegetarian("Spécialité végétale type pâté", RULES)  # exception
    assert name_is_vegetarian("Tomate coeur de boeuf, crue", RULES)
    assert name_is_vegetarian("Muesli aux fruits à coque", RULES)
    assert not name_is_vegetarian("Coque, cuite", RULES)
    assert name_is_vegetarian("Lentilles", VegetarianRules.from_lists([]))  # aucune règle : tout passe


def test_recipes_follow_their_ingredients_even_through_other_recipes():
    foods = [{"name": n} for n in ["Riz", "Poulet, rôti", "Bol de riz", "Riz au poulet", "Menu", "Boucle"]]
    ingredients = {
        "bol de riz": ["Riz"],
        "riz au poulet": ["Riz", "Poulet, rôti"],
        "menu": ["Bol de riz", "Riz au poulet"],  # une recette dans une recette
        "boucle": ["Boucle"],  # données abîmées : ne tourne pas sans fin
    }
    verdicts = vegetarian_verdicts(foods, ingredients, RULES)
    assert verdicts == {
        "riz": True,
        "poulet, roti": False,
        "bol de riz": True,
        "riz au poulet": False,
        "menu": False,
        "boucle": True,
    }
    # verdicts déjà connus réutilisés tels quels
    assert vegetarian_verdicts([{"name": "Riz"}], {}, RULES, known={"riz": False}) == {"riz": False}


def test_shipped_rules_classify_common_foods():
    cfg = load_config()["vegetarian"]
    rules = VegetarianRules.from_lists(cfg["non_vegetarian_words"], cfg["exceptions"])
    for name in [
        "Lentille corail, bouillie",
        "Oeuf dur",
        "Oeuf de caille, cru",
        "Lait de poule",
        "Tofu nature",
        "Saucisse végétale au tofu",
        "Tomate côtelée ou coeur de boeuf, crue",
        "Pâtes sèches",
    ]:
        assert name_is_vegetarian(name, rules), name
    for name in [
        "Jambon cuit",
        "Thon, au naturel",
        "Moule, cuite",
        "Lasagnes à la viande",
        "Pâté (aliment moyen)",
        "Sauce d'huître",
        "Bouillon de boeuf",
        "Gélatine alimentaire",
    ]:
        assert not name_is_vegetarian(name, rules), name
    assert normalize("Oeuf dur") == "oeuf dur"
