"""Régime végétarien : quels aliments et recettes conviennent (filtre « Végétarien » des onglets
Aliments et Recettes).

Logique pure, sans Flet, testée dans tests/test_diet.py. Les règles sont dans config.toml,
section [vegetarian] : sans viande, poisson ni fruits de mer ; œufs, lait, fromage et miel
restent permis.

  - un aliment n'est PAS végétarien si son nom contient l'un des `non_vegetarian_words` (mot ou
    expression entière, au singulier ou au pluriel : « boeuf », « crevettes », « pot-au-feu »),
    sauf si son nom contient aussi l'une des `exceptions` (« Saucisse végétale », « Tomate coeur
    de boeuf », « Oeuf de caille ») ;
  - une recette (catalogue ou perso) est végétarienne si son nom l'est ET si tous ses ingrédients
    le sont (une recette perso peut contenir une autre recette : on suit toute la chaîne).

La table Ciqual ne dit pas si un aliment est végétarien : c'est une estimation par le nom, à
corriger au besoin en ajoutant un mot ou une exception dans config.toml.
Comparaison sans majuscules, mais avec les accents : « pâté » (charcuterie) n'est pas « pâte ».
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from nutrition import normalize


def _prepare(text: str) -> str:
    """Minuscules, ligatures dépliées (« bœuf » -> « boeuf »), espaces réduits ; accents gardés."""
    return " ".join(text.lower().replace("œ", "oe").replace("æ", "ae").split())


def _pattern(words: Iterable[str]) -> re.Pattern | None:
    """Une expression qui trouve l'un des `words` en mot entier, avec un éventuel « s » ou « x » de
    pluriel. Les plus longs d'abord : « fruits de mer » avant « mer »."""
    prepared = sorted({_prepare(w) for w in words if w.strip()}, key=len, reverse=True)
    if not prepared:
        return None
    return re.compile(r"(?<!\w)(" + "|".join(re.escape(w) for w in prepared) + r")(s|x)?(?!\w)")


@dataclass(frozen=True)
class VegetarianRules:
    """Les règles de [vegetarian] (config.toml), prêtes à l'emploi."""

    words: re.Pattern | None
    exceptions: re.Pattern | None

    @classmethod
    def from_lists(cls, words: Iterable[str], exceptions: Iterable[str] = ()) -> VegetarianRules:
        return cls(_pattern(words), _pattern(exceptions))


def name_is_vegetarian(name: str, rules: VegetarianRules) -> bool:
    """D'après le nom seul (voir le haut du fichier)."""
    text = _prepare(name)
    if rules.words is None or not rules.words.search(text):
        return True
    return rules.exceptions is not None and rules.exceptions.search(text) is not None


def vegetarian_verdicts(
    foods: Iterable[dict],
    ingredients: dict[str, list[str]],
    rules: VegetarianRules,
    known: dict[str, bool] | None = None,
) -> dict[str, bool]:
    """{nom normalisé: végétarien ?} pour chaque aliment de `foods`.

    `ingredients` : {nom normalisé d'une recette: [noms de ses ingrédients]} ; une recette n'est
    végétarienne que si tous ses ingrédients le sont. `known` : verdicts déjà calculés (ex. ceux de
    la table Ciqual, calculés une fois), réutilisés tels quels."""
    verdicts: dict[str, bool] = dict(known or {})
    in_progress: set[str] = set()

    def verdict(name: str) -> bool:
        key = normalize(name)
        if key in verdicts:
            return verdicts[key]
        if key in in_progress:  # recette qui se contiendrait (données abîmées) : on ne boucle pas
            return True
        in_progress.add(key)
        result = name_is_vegetarian(name, rules) and all(verdict(i) for i in ingredients.get(key, []))
        in_progress.discard(key)
        verdicts[key] = result
        return result

    for food in foods:
        verdict(food["name"])
    return verdicts
