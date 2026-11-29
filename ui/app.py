"""Assemble l'application : charge les données, crée l'état partagé (AppContext) et
branche le routeur entre écrans, puis affiche la page de démarrage.

Chaque écran vit dans son propre fichier (splash.py, welcome.py, profile_view.py,
profile_edit.py, custom_food.py, home.py, week.py, recipes.py, foods.py, food_detail.py,
compare.py, resources.py) sous la forme d'une fonction `show_xxx(ctx)` qui construit ses widgets et les
affiche avec ui/layout.show_screen. Aucun de
ces fichiers n'importe les autres : ils naviguent via `ctx.router.show_yyy()`, et c'est
uniquement ce module-ci qui connaît tous les écrans et les relie entre eux. Ça évite les
imports circulaires et ça permet de lire/modifier un écran sans avoir les autres ouverts.

Pour ajouter un écran : un nouveau fichier ui/xxx.py avec une fonction show_xxx(ctx), un
nouvel attribut dans Router (ui/context.py), et une ligne ici pour le brancher. Pour en faire
un onglet de la barre du bas, ajoute aussi une ligne dans TABS (ui/navigation.py).
"""

from __future__ import annotations

from pathlib import Path

import flet as ft

from catalog import build_catalog
from config import FOODS_TAB_COMMON, FOODS_TAB_FAMILIES, load_common_foods, load_recipe_catalog
from custom_foods import refresh_recipes
from nutrition import CONFIG, load_foods, merge_foods
from storage import load_state

from .compare import show_compare
from .context import AppContext
from .custom_food import show_custom_food
from .food_detail import show_food_detail
from .foods import show_foods
from .home import show_main
from .profile_edit import show_profile_edit
from .profile_view import show_profile
from .recipes import show_recipes
from .resources import show_resources
from .splash import show_splash
from .style import THEME_SEED
from .week import show_week
from .welcome import show_welcome

# Base de l'app, chargée une seule fois au démarrage du process (pas à chaque session) : la table
# Ciqual (foods.csv) et les recettes du catalogue (config/recettes.toml), calculées à partir d'elle.
OFFICIAL_FOODS = load_foods(Path(__file__).parent.parent / CONFIG["app"]["foods_file"])
BASE_FOODS = {**OFFICIAL_FOODS, **build_catalog(load_recipe_catalog(), OFFICIAL_FOODS)}
# Aliments courants (config/aliments_courants.csv) : ceux de l'onglet Aliments en mode "courants",
# et les représentants préférés de leur famille en mode "familles" ([foods_tab] mode, foods_tab.py).
USES_COMMON = CONFIG["foods_tab"]["mode"] in (FOODS_TAB_FAMILIES, FOODS_TAB_COMMON)
COMMON_CODES = frozenset(load_common_foods() if USES_COMMON else ())
_unknown = COMMON_CODES - {f["code"] for f in OFFICIAL_FOODS.values()}
if _unknown:  # ex. table Ciqual régénérée : ces lignes sont ignorées, sans bloquer l'app
    print(f"config/aliments_courants.csv : alim_code absents de la table, ignorés : {sorted(_unknown)}")


def run(page: ft.Page) -> None:
    """Point d'entrée appelé par Flet pour chaque session (voir main.py)."""
    page.title = CONFIG["app"]["title"]
    page.padding = 0
    page.scroll = ft.ScrollMode.AUTO
    page.theme_mode = ft.ThemeMode.LIGHT
    if THEME_SEED:  # config/couleurs.toml, [theme] seed : couleur principale de l'app
        page.theme = ft.Theme(color_scheme_seed=THEME_SEED)
    # Textes intégrés de Flutter (calendrier, boutons Annuler/OK...) en français.
    french = ft.Locale("fr", "FR")
    page.locale_configuration = ft.LocaleConfiguration(supported_locales=[french], current_locale=french)

    state = load_state()
    # Les recettes suivent la base du jour : nouveaux nutriments, table Ciqual mise à jour...
    refresh_recipes(state["custom_foods"], BASE_FOODS)
    ctx = AppContext(
        page=page,
        state=state,
        foods=merge_foods(BASE_FOODS, state["custom_foods"]),
        base_foods=BASE_FOODS,
        common_codes=COMMON_CODES,
    )

    # Un pointeur par écran (voir Router dans ui/context.py).
    ctx.router.show_splash = lambda: show_splash(ctx)
    ctx.router.show_welcome = lambda: show_welcome(ctx)
    ctx.router.show_profile = lambda: show_profile(ctx)
    ctx.router.show_profile_edit = lambda: show_profile_edit(ctx)
    ctx.router.show_custom_food = lambda name=None, back=None, on_saved=None, kind=None: show_custom_food(
        ctx, name, back, on_saved, kind
    )
    ctx.router.show_main = lambda day=None: show_main(ctx, day)
    ctx.router.show_week = lambda: show_week(ctx)
    ctx.router.show_recipes = lambda: show_recipes(ctx)
    ctx.router.show_foods = lambda: show_foods(ctx)
    ctx.router.show_food_detail = lambda name, back=None: show_food_detail(ctx, name, back)
    ctx.router.show_compare = lambda back=None: show_compare(ctx, back)
    ctx.router.show_resources = lambda: show_resources(ctx)

    ctx.router.show_splash()
