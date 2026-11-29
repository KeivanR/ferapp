"""Briques communes aux onglets Aliments et Recettes : classer une liste par nutriment(s),
chercher par nom, afficher une ligne avec sa valeur, choisir des éléments à comparer.

  - BrowseSettings (ui/context.py) : comment la liste est classée et filtrée ; gardé dans le
    contexte le temps de la session, pour retrouver la liste comme on l'a laissée ;
  - sort_controls : bouton « nutriment(s) », ordre (les plus riches / les moins riches d'abord),
    et quantité comparée (100 g ou une portion) ;
  - show_nutrient_picker : la fenêtre où l'on choisit le ou les nutriments de classement ;
  - item_row : une ligne de la liste des recettes (nom, valeur, barre, case « comparer ») ; les
    lignes serrées de l'onglet Aliments sont dans ui/foods.py (food_row) ;
  - compare_toggle / compare_fab : choisir des éléments puis ouvrir la comparaison (ui/compare.py).

Les calculs (classement, couverture des repères) sont dans ranking.py.
"""

from __future__ import annotations

from typing import Callable

import flet as ft

from comparison import add_food, is_selected, portion_for, remove_food
from nutrition import NUTRIENTS, intake_ratio, intake_status

from .context import AppContext, BrowseSettings
from .layout import show_popup
from .style import (
    COLOR_ACCENT,
    COLOR_CARD,
    COLOR_CUSTOM,
    COLOR_FAINT,
    COLOR_MUTED,
    COLOR_TRACK,
    COLOR_VEGETARIAN,
    COMPARE_MAX_FOODS,
    LIST_PAGE_SIZE,
    SIZES,
    TEXT_LARGE,
    TEXT_SMALL,
    status_color,
)
from .widgets import fmt

NUTRIENT_BY_KEY = {n["key"]: n for n in NUTRIENTS}
# Tailles : config/tailles.toml, sections [lists] et [foods_list].
BAR_HEIGHT = SIZES["lists"]["bar_height"]
VALUE_SIZE = SIZES["lists"]["value_size"]  # valeur à droite d'une recette
COMPARE_BUTTON = SIZES["lists"]["compare_button"]  # case « comparer » d'une recette
FAB_CLEARANCE = SIZES["lists"]["fab_clearance"]  # le bouton flottant « Comparer » ne cache pas la fin
COMPACT_ROW_HEIGHT = SIZES["foods_list"]["row_height"]  # une ligne de l'onglet Aliments
COMPACT_ICON = SIZES["foods_list"]["compare_icon"]
FILTER_ROW_HEIGHT = SIZES["lists"]["filter_row_height"]  # ligne des filtres (Végétarien, Tous...)
MUTED = COLOR_MUTED


def new_settings(ctx: AppContext, *, per_portion: bool, with_reference_only: bool) -> BrowseSettings:
    """Réglages de départ d'une liste : classée par le premier nutriment suivi dans le profil."""
    tracked = [n for n in NUTRIENTS if n["key"] in ctx.get_profile().nutrients]
    choices = [n for n in tracked or NUTRIENTS if not with_reference_only or n["goal"] is not None]
    first = (choices or [n for n in NUTRIENTS if n["goal"] is not None] or NUTRIENTS)[0]
    return BrowseSettings(keys=[first["key"]], per_portion=per_portion, limit=LIST_PAGE_SIZE)


def keys_label(keys: list[str]) -> str:
    """« Fer », « Fer, Calcium », « Fer, Calcium +2 »."""
    labels = [NUTRIENT_BY_KEY[k]["label"] for k in keys]
    return ", ".join(labels) if len(labels) <= 2 else f"{labels[0]}, {labels[1]} +{len(labels) - 2}"


# --------------------------------------------------------------------------- classement


def show_nutrient_picker(
    ctx: AppContext,
    selected: list[str],
    on_done: Callable[[list[str]], None],
    *,
    multiple: bool,
    with_reference_only: bool,
) -> None:
    """Fenêtre « Classer par » : les nutriments rangés par groupe, en pastilles. Un seul choix
    (`multiple=False`) : toucher une pastille valide. Plusieurs : on coche, puis « Valider ».
    `with_reference_only` : seulement les nutriments qui ont un repère (on ne peut pas combiner
    des quantités d'unités différentes sans repère)."""
    chosen = list(selected)
    chips: dict[str, ft.Chip] = {}
    validate = ft.FilledButton("Valider", icon=ft.Icons.CHECK)

    def pick(key: str) -> None:
        if not multiple:
            close()
            on_done([key])
            return
        if key in chosen:
            chosen.remove(key)
        else:
            chosen.append(key)
        for k, chip in chips.items():
            chip.selected = k in chosen
        validate.disabled = not chosen
        ctx.page.update()

    def done(e=None) -> None:
        close()
        on_done([n["key"] for n in NUTRIENTS if n["key"] in chosen])  # dans l'ordre de config.toml

    validate.on_click = done
    sections: list[ft.Control] = []
    for group in dict.fromkeys(n["group"] for n in NUTRIENTS):
        nutrients = [n for n in NUTRIENTS if n["group"] == group and (n["goal"] is not None or not with_reference_only)]
        if not nutrients:
            continue
        for n in nutrients:
            chips[n["key"]] = ft.Chip(
                label=ft.Text(n["label"]),
                selected=n["key"] in chosen,
                show_checkmark=multiple,
                on_select=lambda e, k=n["key"]: pick(k),
            )
        sections += [
            ft.Text(group, size=TEXT_SMALL, weight=ft.FontWeight.W_600, color=MUTED),
            ft.Row([chips[n["key"]] for n in nutrients], wrap=True, spacing=6, run_spacing=0),
        ]
    help_text = (
        "Coche un ou plusieurs nutriments : la liste est classée par la part moyenne de leurs repères couverte."
        if multiple
        else "Touche le nutriment qui t'intéresse."
    )
    content = ft.Column(
        [
            ft.Text("Classer par", size=TEXT_LARGE, weight=ft.FontWeight.BOLD),
            ft.Text(help_text, size=TEXT_SMALL, color=MUTED),
            ft.Column(sections, spacing=6, scroll=ft.ScrollMode.AUTO, height=360),
            *([ft.Row([validate], alignment=ft.MainAxisAlignment.END)] if multiple else []),
        ],
        spacing=10,
        tight=True,
    )
    close = show_popup(ctx, content)


def sort_controls(
    ctx: AppContext,
    settings: BrowseSettings,
    on_change: Callable[[], None],
    *,
    multiple: bool,
    with_reference_only: bool,
) -> ft.Control:
    """Bouton du ou des nutriments de classement, ordre, et « Pour 100 g / Par portion »."""

    def set_keys(keys: list[str]) -> None:
        settings.keys = keys
        settings.limit = LIST_PAGE_SIZE
        on_change()

    def toggle_order(e) -> None:
        settings.descending = not settings.descending
        settings.limit = LIST_PAGE_SIZE
        on_change()

    def set_quantity(e) -> None:
        settings.per_portion = "portion" in e.control.selected
        settings.limit = LIST_PAGE_SIZE
        on_change()

    nutrient_button = ft.OutlinedButton(
        keys_label(settings.keys),
        icon=ft.Icons.TUNE,
        tooltip="Choisir le ou les nutriments" if multiple else "Choisir le nutriment",
        on_click=lambda e: show_nutrient_picker(
            ctx, settings.keys, set_keys, multiple=multiple, with_reference_only=with_reference_only
        ),
    )
    order_button = ft.IconButton(
        ft.Icons.ARROW_DOWNWARD if settings.descending else ft.Icons.ARROW_UPWARD,
        tooltip="Les plus riches d'abord" if settings.descending else "Les moins riches d'abord",
        on_click=toggle_order,
    )
    quantity = ft.SegmentedButton(
        segments=[
            ft.Segment(value="100g", label=ft.Text("100 g")),
            ft.Segment(value="portion", label=ft.Text("Portion")),
        ],
        selected=["portion" if settings.per_portion else "100g"],
        show_selected_icon=False,
        on_change=set_quantity,
    )
    return ft.Row(
        [nutrient_button, order_button, quantity],
        wrap=True,
        spacing=6,
        run_spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def search_field(settings: BrowseSettings, hint: str, on_change: Callable[[], None]) -> ft.TextField:
    """Champ de recherche par nom, qui filtre la liste pendant la frappe."""

    def changed(e) -> None:
        settings.query = e.control.value or ""
        settings.limit = LIST_PAGE_SIZE
        on_change()

    return ft.TextField(
        value=settings.query,
        hint_text=hint,
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        on_change=changed,
    )


def vegetarian_chip(settings: BrowseSettings, on_change: Callable[[], None]) -> ft.Chip:
    """Filtre « Végétarien » (feuille) : à cocher pour ne garder que les aliments ou recettes
    végétariens (AppContext.vegetarian_names, règles [vegetarian] de config.toml)."""

    def toggle(e) -> None:
        settings.vegetarian = not settings.vegetarian
        settings.limit = LIST_PAGE_SIZE
        e.control.selected = settings.vegetarian
        on_change()

    return ft.Chip(
        label=ft.Text("Végétarien"),
        leading=ft.Icon(ft.Icons.ECO, color=COLOR_VEGETARIAN),
        selected=settings.vegetarian,
        show_checkmark=False,
        tooltip="Seulement sans viande ni poisson",
        on_select=toggle,
    )


def filter_chips(settings: BrowseSettings, scopes: list[tuple[str, str]], on_change: Callable[[], None]) -> ft.Control:
    """Ligne de filtres d'une liste (onglets Aliments et Recettes) : « Végétarien », à cocher en
    plus du reste, puis la portée, un seul choix à la fois parmi `scopes` = [(clé, texte)]
    (« Tous », « Mes aliments », une catégorie de recettes...). Elle défile si elle est trop longue."""
    chips: dict[str, ft.Chip] = {}

    def select(key: str) -> None:
        settings.scope = key
        settings.limit = LIST_PAGE_SIZE
        for k, chip in chips.items():
            chip.selected = k == key  # même en retouchant la portée déjà choisie
        on_change()

    for key, label in scopes:
        chips[key] = ft.Chip(
            label=ft.Text(label),
            selected=key == settings.scope,
            show_checkmark=False,
            on_select=lambda e, k=key: select(k),
        )
    return ft.Row(
        [vegetarian_chip(settings, on_change), ft.VerticalDivider(width=8), *chips.values()],
        scroll=ft.ScrollMode.HIDDEN,
        spacing=6,
        height=FILTER_ROW_HEIGHT,
    )


def quantity_text(ctx: AppContext, food: dict, grams: float, per_portion: bool) -> str:
    """Sous le nom : « pour 100 g », « pour 1 part (350 g) », « pour 100 g (pas de portion connue) »."""
    if not per_portion:
        return "pour 100 g"
    portion = portion_for(food["name"], ctx.foods, ctx.state["food_units"])
    if portion is None:
        return "pour 100 g (pas de portion connue)"
    return f"pour 1 {portion['label']} ({fmt(grams)} g)"


# --------------------------------------------------------------------------- lignes


def value_bar(fraction: float, color: str) -> ft.Control:
    """Barre fine, pleine à 1.0 (= le repère du nutriment, ou le premier de la liste sans repère)."""
    return ft.ProgressBar(
        value=max(0.0, min(fraction, 1.0)),
        color=color,
        bgcolor=COLOR_TRACK,
        bar_height=BAR_HEIGHT,
        border_radius=BAR_HEIGHT // 2,
    )


def amount_parts(key: str, amount: float, reference: float | None) -> tuple[str, str, str]:
    """Pour un nutriment, en colonnes séparées : (« 3.3 mg », « 22 % » ou « » sans repère, couleur)."""
    nutrient = NUTRIENT_BY_KEY[key]
    ratio = intake_ratio(amount, reference)
    percent = f"{ratio * 100:.0f} %" if ratio is not None else ""
    return f"{fmt(amount)} {nutrient['unit']}", percent, status_color(intake_status(nutrient, amount, reference))


def amount_value(key: str, amount: float, reference: float | None) -> tuple[str, float | None, str]:
    """Pour un nutriment : (« 3.3 mg · 22 % », part du repère ou None, couleur de la barre)."""
    nutrient = NUTRIENT_BY_KEY[key]
    ratio = intake_ratio(amount, reference)
    text = f"{fmt(amount)} {nutrient['unit']}" + (f" · {ratio * 100:.0f} %" if ratio is not None else "")
    return text, ratio, status_color(intake_status(nutrient, amount, reference))


def item_row(
    food: dict,
    subtitle: str,
    value: str,
    fraction: float,
    color: str,
    on_open: Callable[[], None],
    compare: ft.Control,
    details: str | None = None,
) -> ft.Control:
    """Une ligne de liste : nom (orange pour un aliment perso), sous-titre, valeur à droite, barre
    dessous, et le bouton « comparer ». `details` : une ligne de plus sous la barre (ex. la part
    de chaque nutriment d'une recette)."""
    custom = bool(food.get("custom"))
    texts: list[ft.Control] = [
        ft.Row(
            [
                ft.Text(
                    food["name"] + (" · perso" if custom else ""),
                    weight=ft.FontWeight.W_600,
                    color=COLOR_CUSTOM if custom else None,
                    expand=True,
                ),
                ft.Text(value, size=VALUE_SIZE, weight=ft.FontWeight.W_600, text_align=ft.TextAlign.RIGHT),
            ],
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
        ft.Text(subtitle, size=TEXT_SMALL, color=MUTED),
        value_bar(fraction, color),
    ]
    if details:
        texts.append(ft.Text(details, size=TEXT_SMALL, color=MUTED))
    return ft.Container(
        ft.Row(
            [ft.Column(texts, spacing=4, expand=True), compare],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        padding=ft.Padding.only(left=12, right=4, top=10, bottom=10),
        border_radius=14,
        bgcolor=COLOR_CARD,
        ink=True,
        on_click=lambda e: on_open(),
    )


def more_button(remaining: int, on_click: Callable[[], None]) -> ft.Control:
    """« Voir plus » au bas d'une liste tronquée."""
    return ft.Row(
        [ft.TextButton(f"Voir plus ({remaining} de plus)", icon=ft.Icons.EXPAND_MORE, on_click=lambda e: on_click())],
        alignment=ft.MainAxisAlignment.CENTER,
    )


# --------------------------------------------------------------------------- comparaison


def compare_toggle(ctx: AppContext, name: str, on_change: Callable[[], None], compact: bool = False) -> ft.Control:
    """Case d'une ligne : ajoute l'élément à la comparaison, ou l'en retire. `compact` : une petite
    case, pour les lignes serrées de l'onglet Aliments."""
    icon = ft.Icon(ft.Icons.CHECK_BOX_OUTLINE_BLANK, size=COMPACT_ICON if compact else None)

    def paint() -> None:
        selected = is_selected(ctx.compare_selection, name)
        icon.icon = ft.Icons.CHECK_BOX if selected else ft.Icons.CHECK_BOX_OUTLINE_BLANK
        icon.color = COLOR_ACCENT if selected else COLOR_FAINT

    def toggle(e) -> None:
        if is_selected(ctx.compare_selection, name):
            remove_food(ctx.compare_selection, name)
        elif not add_food(ctx.compare_selection, name, COMPARE_MAX_FOODS):
            ctx.page.show_dialog(
                ft.SnackBar(ft.Text(f"{COMPARE_MAX_FOODS} au maximum : retires-en un pour en ajouter un autre."))
            )
            return
        paint()
        on_change()

    paint()
    size = COMPACT_ROW_HEIGHT if compact else COMPARE_BUTTON
    return ft.Container(
        icon,
        width=size,
        height=size,
        border_radius=size // 2,
        alignment=ft.Alignment.CENTER,
        ink=True,
        tooltip="Comparer",
        on_click=toggle,
    )


def compare_fab(ctx: AppContext, back: Callable[[], None]) -> ft.FloatingActionButton | None:
    """Bouton flottant « Comparer (n) » quand au moins un élément est choisi ; None sinon."""
    count = len(ctx.compare_selection)
    if not count:
        return None
    return ft.FloatingActionButton(
        content=f"Comparer ({count})",
        icon=ft.Icons.BAR_CHART,
        on_click=lambda e: ctx.router.show_compare(back=back),
    )
