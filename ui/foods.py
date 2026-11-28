"""Onglet « Aliments » : les aliments de la table Ciqual et les aliments perso, classés par leur
teneur en un nutriment choisi, avec une recherche par nom et un bouton pour ajouter un aliment.

Par défaut, toute la table Ciqual est listée, mais un seul aliment par famille de variantes
(« Carotte, crue » et « Carotte, cuite » -> Carotte), pour éviter les répétitions : voir
foods_tab.py et la section [foods_tab] de config/config.toml (autres choix : "courants", "moyens",
"tous"). Les aliments perso sont toujours listés.

  - classement : le nutriment se choisit dans « Classer par » (ui/browse.py) ; les plus riches
    d'abord, ou l'inverse ; pour 100 g ou pour une portion habituelle (1 fruit, 1 tranche...) ;
  - « Mes aliments » : seulement les aliments perso (en orange) ;
  - une ligne serrée par aliment (food_row), pour en voir beaucoup d'un coup : une pastille de
    couleur (repère atteint, en cours, dépassé...), le nom sur une ligne, la quantité et la part du
    repère ;
  - toucher un aliment ouvre sa fiche (ui/food_detail.py) ; la case à droite le met de côté pour
    la comparaison, ouverte par le bouton flottant « Comparer ».

Les recettes (catalogue et recettes perso) sont dans l'onglet Recettes (ui/recipes.py).
"""

from __future__ import annotations

import re
from typing import Callable

import flet as ft

from comparison import compared_grams
from config import FOODS_TAB_ALL, FOODS_TAB_AVERAGE
from foods_tab import foods_tab_foods
from nutrition import GOAL_MAX, recommended_intakes
from ranking import amount_in, rank_by_nutrient, search_filter

from .browse import (
    COMPACT_ROW_HEIGHT,
    FAB_CLEARANCE,
    MUTED,
    NUTRIENT_BY_KEY,
    amount_parts,
    compare_fab,
    compare_toggle,
    more_button,
    new_settings,
    search_field,
    sort_controls,
)
from .context import AppContext
from .layout import card, screen_title, set_fab, show_screen
from .style import COLOR_CUSTOM, FAMILY_PREFIXES, FOODS_TAB, LIST_PAGE_SIZE, SIZES
from .widgets import fmt, plural

# Tailles : config/tailles.toml, section [foods_list]. Le nom prend toute la place restante.
_LIST = SIZES["foods_list"]
NAME_SIZE = _LIST["name_size"]
AMOUNT_SIZE = _LIST["amount_size"]
PERCENT_SIZE = _LIST["percent_size"]  # part du repère et portion
HEADER_SIZE = _LIST["header_size"]
DOT_SIZE = _LIST["dot_size"]
PORTION_WIDTH = _LIST["portion_width"]
AMOUNT_WIDTH = _LIST["amount_width"]
PERCENT_WIDTH = _LIST["percent_width"]
CELL_SPACING = _LIST["cell_spacing"]


def table_header(nutrient: dict, reference: float | None, per_portion: bool) -> ft.Control:
    """En-tête des colonnes : « Aliment · (Portion) · Fer · % du repère »."""

    def head(text: str, width: int | None = None, align=ft.TextAlign.RIGHT, expand: bool = False) -> ft.Control:
        return ft.Text(text, size=HEADER_SIZE, color=MUTED, width=width, text_align=align, expand=expand, no_wrap=True)

    goal = "max" if nutrient["goal"] == GOAL_MAX else "repère"
    return ft.Container(
        ft.Row(
            [
                ft.Container(width=DOT_SIZE),
                head(
                    ("Aliment moyen" if FOODS_TAB == FOODS_TAB_AVERAGE else "Aliment")
                    + ("" if per_portion else " (pour 100 g)"),
                    align=ft.TextAlign.LEFT,
                    expand=True,
                ),
                *([head("Portion", PORTION_WIDTH)] if per_portion else []),
                head(nutrient["label"], AMOUNT_WIDTH),
                head(f"% {goal}" if reference else "", PERCENT_WIDTH),
                ft.Container(width=COMPACT_ROW_HEIGHT),
            ],
            spacing=CELL_SPACING,
        ),
        padding=ft.Padding.only(left=8, top=6, bottom=4),
    )


def display_name(food: dict) -> str:
    """Nom affiché dans la liste : sans « (aliment moyen) » quand la liste est déjà triée (un
    aliment par famille, courants ou moyens) : la mention mangerait la place du nom.
    La fiche de l'aliment garde le nom Ciqual complet."""
    if FOODS_TAB == FOODS_TAB_ALL:
        return food["name"]
    return re.sub(r"\s*\(aliment moyen\)", "", food["name"], flags=re.IGNORECASE).strip(" ,")


def food_row(
    food: dict,
    amount: str,
    percent: str,
    color: str,
    portion: str | None,
    on_open: Callable[[], None],
    compare: ft.Control,
) -> ft.Control:
    """Une ligne serrée : pastille de couleur (atteint / en cours / dépassé...), nom sur une seule
    ligne (coupé par « … » s'il est trop long : la fiche le donne en entier), portion, quantité,
    part du repère, et la case « comparer »."""
    custom = bool(food.get("custom"))
    portion_cell = [
        ft.Text(portion, size=PERCENT_SIZE, color=MUTED, width=PORTION_WIDTH, text_align=ft.TextAlign.RIGHT)
    ]
    return ft.Container(
        ft.Row(
            [
                ft.Container(width=DOT_SIZE, height=DOT_SIZE, border_radius=DOT_SIZE // 2, bgcolor=color),
                ft.Text(
                    display_name(food),
                    size=NAME_SIZE,
                    color=COLOR_CUSTOM if custom else None,
                    weight=ft.FontWeight.W_600 if custom else None,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                    expand=True,
                    tooltip=food["name"],
                ),
                *(portion_cell if portion else []),
                ft.Text(
                    amount,
                    size=AMOUNT_SIZE,
                    weight=ft.FontWeight.W_600,
                    width=AMOUNT_WIDTH,
                    text_align=ft.TextAlign.RIGHT,
                ),
                ft.Text(
                    percent,
                    size=PERCENT_SIZE,
                    color=MUTED,
                    width=PERCENT_WIDTH,
                    text_align=ft.TextAlign.RIGHT,
                    no_wrap=True,
                ),
                compare,
            ],
            spacing=CELL_SPACING,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        height=COMPACT_ROW_HEIGHT,
        padding=ft.Padding.only(left=8),
        border_radius=8,
        ink=True,
        on_click=lambda e: on_open(),
    )


def table_foods(ctx: AppContext) -> list[dict]:
    """Les aliments Ciqual de la liste (un par famille, ou courants... : réglage [foods_tab]).
    Le calcul des familles parcourt toute la table : il n'est fait qu'une fois par session, à la
    première ouverture de l'onglet, puis gardé dans ctx.foods_tab_table."""
    if ctx.foods_tab_table is None:
        table = [f for f in ctx.base_foods.values() if not f.get("recipe")]
        ctx.foods_tab_table = foods_tab_foods(table, FOODS_TAB, ctx.common_codes, FAMILY_PREFIXES)
    return ctx.foods_tab_table


def show_foods(ctx: AppContext) -> None:
    page = ctx.page
    if ctx.foods_browse is None:
        ctx.foods_browse = new_settings(ctx, per_portion=False, with_reference_only=False)
    settings = ctx.foods_browse
    references = recommended_intakes(ctx.get_profile())
    # Les aliments Ciqual retenus (calculés une seule fois) + les aliments perso, toujours listés.
    foods = table_foods(ctx) + [f for f in ctx.foods.values() if f.get("custom") and not f.get("recipe")]
    mine_count = sum(bool(f.get("custom")) for f in foods)

    subtitle = ft.Text(color=ft.Colors.GREY_700)
    list_col = ft.Column(spacing=0)
    controls_holder = ft.Container()

    def back_here() -> None:
        ctx.router.show_foods()

    def grams_for(food: dict) -> float:
        return compared_grams(food["name"], ctx.foods, ctx.state["food_units"], settings.per_portion)

    def refresh() -> None:
        key = settings.keys[0]
        nutrient = NUTRIENT_BY_KEY[key]
        shown = [f for f in foods if f.get("custom")] if settings.scope == "mine" else foods
        shown = rank_by_nutrient(search_filter(shown, settings.query), key, grams_for, settings.descending)
        subtitle.value = f"{plural(len(shown), 'aliment')}, classés par teneur en {nutrient['label'].lower()}"
        controls_holder.content = sort_controls(ctx, settings, refresh, multiple=False, with_reference_only=False)
        rows: list[ft.Control] = [table_header(nutrient, references.get(key), settings.per_portion)]
        for food in shown[: settings.limit]:
            grams = grams_for(food)
            amount, percent, color = amount_parts(key, amount_in(food, key, grams), references.get(key))
            rows.append(
                food_row(
                    food,
                    amount,
                    percent,
                    color,
                    portion=f"{fmt(grams)} g" if settings.per_portion else None,
                    on_open=lambda f=food: ctx.router.show_food_detail(f["name"], back=back_here),
                    compare=compare_toggle(ctx, food["name"], on_compare_change, compact=True),
                )
            )
        if len(rows) == 1:
            rows = [ft.Text("Aucun aliment ne correspond à ta recherche.", color=ft.Colors.GREY_600)]
        list_col.controls = [card(ft.Column(rows, spacing=0), padding=4)]
        remaining = len(shown) - settings.limit
        if remaining > 0:
            list_col.controls.append(more_button(remaining, show_more))
        list_col.controls.append(ft.Container(height=FAB_CLEARANCE))  # le bouton « Comparer » ne cache pas la fin
        page.update()

    def show_more() -> None:
        settings.limit += LIST_PAGE_SIZE
        refresh()

    def on_compare_change() -> None:
        set_fab(ctx, compare_fab(ctx, back_here))
        page.update()

    def set_scope(e) -> None:
        settings.scope = "mine" if "mine" in e.control.selected else "all"
        settings.limit = LIST_PAGE_SIZE
        refresh()

    def add_food(e) -> None:
        ctx.router.show_custom_food(
            kind="manual", back=back_here, on_saved=lambda name: ctx.router.show_food_detail(name, back=back_here)
        )

    scope = ft.SegmentedButton(
        segments=[
            ft.Segment(value="all", label=ft.Text("Tous")),
            ft.Segment(value="mine", label=ft.Text(f"Mes aliments ({mine_count})")),
        ],
        selected=[settings.scope if settings.scope in ("all", "mine") else "all"],
        show_selected_icon=False,
        on_change=set_scope,
    )
    show_screen(
        ctx,
        ft.Column(
            [
                screen_title(
                    "Aliments",
                    subtitle,
                    trailing=ft.FilledButton("Ajouter", icon=ft.Icons.ADD, on_click=add_food),
                ),
                search_field(settings, "Rechercher un aliment", refresh),
                controls_holder,
                scope,
                list_col,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        tab="aliments",
        fab=compare_fab(ctx, back_here),
    )
    refresh()
