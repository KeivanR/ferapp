"""Quels aliments liste l'onglet « Aliments » (réglages [foods_tab] de config/config.toml).

Logique pure, sans Flet, testée dans tests/test_foods_tab.py.

La table Ciqual compte ~2900 aliments, dont beaucoup de variantes d'un même aliment (« Pain de
mie blanc », « Pain de mie complet », « Pain de mie brioché »... ou 80 eaux minérales). Le mode
par défaut, "familles", garde tous les aliments de la table, mais UN SEUL par famille :

  - famille : le début du nom Ciqual, jusqu'à la première virgule, sans parenthèses ni chiffres
    (« Carotte, crue » et « Carotte, cuite » -> « carotte » ; « Farine de blé T55 » et « T65 »
    -> « farine de ble ») ; voir family_key. Les noms qui commencent par un des préfixes de
    [foods_tab] family_prefixes forment aussi une seule famille (« Pomme Golden », « Pomme
    Gala »... -> « pomme ») ; le préfixe le plus long l'emporte (« Pomme de terre noisette »
    -> « pomme de terre », si « Pomme de terre » est aussi dans la liste) ;
  - représentant(s) : les aliments de la famille listés dans config/aliments_courants.csv (tous,
    ex. la carotte crue ET cuite) ; à défaut son « (aliment moyen) » Ciqual ; à défaut le nom le
    plus court, en évitant les produits préemballés, appertisés... (voir representatives).

Un aliment seul dans sa famille (ex. la spiruline) est donc toujours listé.
Les autres modes : "courants" (seulement config/aliments_courants.csv), "moyens" (seulement les
« (aliment moyen) »), "tous". Les aliments perso sont toujours listés, les recettes jamais (elles
ont leur onglet).
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable

from config import FOODS_TAB_ALL, FOODS_TAB_AVERAGE, FOODS_TAB_COMMON, FOODS_TAB_FAMILIES
from nutrition import is_average_food, normalize

# Mots d'un nom Ciqual qui désignent une variante transformée plutôt que l'aliment de base : on
# évite de les choisir comme représentant d'une famille (comparés sans accents ni majuscules).
PROCESSED_WORDS = ("preemballe", "appertise", "surgele", "rayon frais", "allege")

_PARENTHESES = re.compile(r"\([^)]*\)")
_NUMBERS = re.compile(r"\b(t\d+|\d+([.,]\d+)?\s*%?)(?=[\s,]|$)")  # « T55 », « 70 % », « 1,2% »


def _normalized(prefixes: Iterable[str]) -> list[str]:
    """Préfixes sans accents ni majuscules, comme les noms auxquels on les compare."""
    return [normalize(p) for p in prefixes]


def _family_key(name: str, normalized_prefixes: list[str]) -> str:
    """family_key, avec des préfixes déjà passés par _normalized (normalisés UNE fois pour toute
    la table, et non une fois par aliment : c'est l'essentiel du temps de calcul)."""
    text = _NUMBERS.sub(" ", _PARENTHESES.sub(" ", normalize(name)))  # chiffres d'abord : « 1,2% »
    key = " ".join(text.split(",")[0].split())
    # mots entiers : « pomme gala » commence par « pomme », pas « pommeau »
    matching = [p for p in normalized_prefixes if key == p or key.startswith(p + " ")]
    return max(matching, key=len) if matching else key


def family_key(name: str, prefixes: Iterable[str] = ()) -> str:
    """La famille d'un aliment, d'après son nom Ciqual : « Pain de mie blanc, préemballé » ->
    « pain de mie blanc ». Un nom qui commence par un des `prefixes` (mots entiers) a ce préfixe
    pour famille, le plus long s'il y en a plusieurs : avec « Pomme » et « Pomme de terre »,
    « Pomme Gala, crue » -> « pomme » et « Pomme de terre noisette » -> « pomme de terre »."""
    return _family_key(name, _normalized(prefixes))


def representatives(family: list[dict], common_codes: set[str]) -> list[dict]:
    """Les aliments qui représentent une famille dans la liste (voir le haut du fichier)."""
    common = [f for f in family if f.get("code") in common_codes]
    if common:
        return common
    candidates = [f for f in family if is_average_food(f)] or family

    def score(food: dict) -> tuple:
        name = normalize(food["name"])
        return (any(w in name for w in PROCESSED_WORDS), len(name), name)

    return [min(candidates, key=score)]


def one_per_family(foods: Iterable[dict], common_codes: set[str], prefixes: Iterable[str] = ()) -> list[dict]:
    """Un aliment par famille (parfois plusieurs : ceux d'aliments_courants.csv), dans l'ordre
    de `foods`."""
    normalized_prefixes = _normalized(prefixes)
    families: dict[str, list[dict]] = defaultdict(list)
    for food in foods:
        families[_family_key(food["name"], normalized_prefixes)].append(food)
    kept = {id(f) for family in families.values() for f in representatives(family, common_codes)}
    return [f for family in families.values() for f in family if id(f) in kept]


def foods_tab_foods(
    foods: Iterable[dict],
    mode: str,
    common_codes: set[str],
    prefixes: Iterable[str] = (),
) -> list[dict]:
    """Les aliments listés par l'onglet Aliments, selon `mode` (FOODS_TAB_*) : jamais les
    recettes, toujours les aliments perso, et parmi les aliments Ciqual :
      - FOODS_TAB_FAMILIES ("familles") : un par famille (one_per_family) ;
      - FOODS_TAB_COMMON ("courants") : ceux dont l'alim_code est dans `common_codes`
        (config/aliments_courants.csv, voir config.load_common_foods) ;
      - FOODS_TAB_AVERAGE ("moyens") : les « (aliment moyen) » ;
      - FOODS_TAB_ALL ("tous") : tous."""
    foods = [f for f in foods if not f.get("recipe")]
    custom = [f for f in foods if f.get("custom")]
    table = [f for f in foods if not f.get("custom")]
    if mode == FOODS_TAB_FAMILIES:
        table = one_per_family(table, common_codes, prefixes)
    elif mode == FOODS_TAB_COMMON:
        table = [f for f in table if f.get("code") in common_codes]
    elif mode == FOODS_TAB_AVERAGE:
        table = [f for f in table if is_average_food(f)]
    elif mode != FOODS_TAB_ALL:
        raise ValueError(f"Mode inconnu pour l'onglet Aliments : {mode!r}")
    return table + custom
