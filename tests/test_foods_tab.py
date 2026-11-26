"""Tests de foods_tab.py : quels aliments liste l'onglet Aliments."""

import pytest

from foods_tab import family_key, foods_tab_foods, one_per_family


def food(name, code=None, **flags):
    return {"name": name, "code": code, **flags}


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Carotte, crue", "carotte"),
        ("Carotte, bouillie/cuite à l'eau", "carotte"),
        ("Pomelo (dit Pamplemousse), chair, cru", "pomelo"),  # parenthèses ignorées
        ("Farine de blé tendre ou froment T55 (pour pains)", "farine de ble tendre ou froment"),
        ("Lait à 1,2% MG, UHT", "lait a mg"),  # la virgule d'un nombre ne coupe pas le nom
        ("Pomme Gala, chair et peau, crue", "pomme"),  # préfixe
        ("Pomme de terre noisette, surgelée", "pomme de terre"),  # le préfixe le plus long l'emporte
        ("Pommeau", "pommeau"),  # mot entier seulement
    ],
)
def test_family_key(name, expected):
    assert family_key(name, ["Pomme", "Pomme de terre"]) == expected


def test_one_per_family_prefers_common_then_average_then_plain_short_names():
    foods = [
        food("Carotte, crue", "1"),
        food("Carotte, cuite", "2"),
        food("Carotte, appertisée", "3"),
        food("Pain de mie, préemballé", "4"),
        food("Pain de mie (aliment moyen)", "5"),
        food("Thon, cru, préemballé", "6"),
        food("Thon albacore, cru", "7"),
        food("Spiruline, séchée", "8"),
    ]
    kept = [f["name"] for f in one_per_family(foods, {"1", "2"}, ["Thon"])]
    assert kept == [
        "Carotte, crue",  # les deux aliments courants de la famille
        "Carotte, cuite",
        "Pain de mie (aliment moyen)",  # sinon l'aliment moyen
        "Thon albacore, cru",  # sinon le plus court, hors produit préemballé
        "Spiruline, séchée",  # seul de sa famille : toujours listé
    ]


def test_foods_tab_foods_by_mode():
    foods = [
        food("Pomme, crue", "1"),
        food("Pomme, cuite", "2"),
        food("Pain (aliment moyen)", "3"),
        food("Pain de seigle", "4"),
        food("Ma barre", custom=True),
        food("Ratatouille", recipe=True),
    ]

    def names(mode):
        return [f["name"] for f in foods_tab_foods(foods, mode, {"1"})]

    # aliments perso toujours, recettes jamais
    assert names("familles") == ["Pomme, crue", "Pain (aliment moyen)", "Pain de seigle", "Ma barre"]
    assert names("courants") == ["Pomme, crue", "Ma barre"]
    assert names("moyens") == ["Pain (aliment moyen)", "Ma barre"]
    assert len(names("tous")) == 5
    with pytest.raises(ValueError):
        foods_tab_foods(foods, "inconnu", set())
