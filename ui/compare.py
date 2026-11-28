"""Écran « Comparer » : ce qu'une même quantité de chaque aliment ou recette choisi apporte pour
chaque nutriment suivi, sous forme de barres horizontales. On y arrive par le bouton flottant
« Comparer » des onglets Aliments et Recettes (ou de la fiche d'un aliment), après avoir coché
les éléments à comparer ; on peut encore en ajouter ici avec la recherche.

  - une carte par nutriment, une barre par aliment : la longueur est la part de l'apport
    journalier recommandé (la même échelle pour toutes les cartes, donc comparable d'un
    nutriment à l'autre) ; un trait vertical marque 100 % quand l'échelle le dépasse ;
  - chaque aliment a une couleur et une lettre (A, B, C...), rappelées devant chaque barre : on
    s'y retrouve sans remonter à la liste, et sans dépendre de la seule couleur ;
  - la quantité comparée est 100 g, ou la portion habituelle de chaque aliment (son unité
    familière, ex. 1 fruit) : un bouton bascule de l'une à l'autre.

Les calculs sont dans comparison.py ; les réglages (nombre d'aliments, échelle, couleurs) dans
config/config.toml.
"""

from __future__ import annotations

from typing import Callable

import flet as ft

from comparison import (
    add_food,
    axis_max,
    best_slots,
    compared_grams,
    is_selected,
    nutrient_shares,
    portion_for,
    remove_food,
    slot_letter,
    valid_selection,
)
from journal import frequent_foods
from nutrition import GOAL_MAX, GOAL_MIN, recommended_intakes, selected_nutrients

from .context import AppContext
from .food_search import FoodSearch
from .layout import card, show_screen
from .style import (
    CHART_COLORS,
    COMPARE_MAX_FOODS,
    COMPARE_SCALE_MAX,
    COMPARE_SUGGESTIONS,
    ICONS,
    SIZES,
    TEXT_EMPHASIS,
    TEXT_HEADING,
    TEXT_SMALL,
    TEXT_SUBTITLE,
    TEXT_TINY,
)
from .widgets import fmt

# Tailles : config/tailles.toml, section [compare].
_COMPARE = SIZES["compare"]
NUTRIENT_SIZE = _COMPARE["nutrient_size"]  # nom du nutriment en tête de carte
BAR_HEIGHT = _COMPARE["bar_height"]
BAR_RADIUS = _COMPARE["bar_radius"]  # bout arrondi de la barre (côté valeur) ; la base reste droite
BADGE_SIZE = _COMPARE["badge_size"]
VALUE_WIDTH = _COMPARE["value_width"]  # colonne « 3.3 mg · 22 % » à droite des barres
ROW_SPACING = _COMPARE["row_spacing"]
CHIP_NAME_MAX = _COMPARE["chip_name_max"]  # caractères affichés dans un raccourci « souvent noté »
BAR_UNITS = 1000  # précision de la longueur d'une barre (1/1000 de la largeur)
BAR_MIN_UNITS = 8  # un apport non nul reste visible, même très petit
MUTED = ft.Colors.GREY_700
REFERENCE_LINE_COLOR = ft.Colors.GREY_600


def ink_on(color: str) -> str:
    """Encre lisible sur un fond `color` (« #rrggbb ») : noire sur une couleur claire, blanche sinon."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return ft.Colors.BLACK if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 else ft.Colors.WHITE


def badge(slot: int) -> ft.Control:
    """Pastille de l'aliment : sa couleur et sa lettre."""
    color = CHART_COLORS[slot]
    return ft.Container(
        ft.Text(slot_letter(slot), size=TEXT_TINY, weight=ft.FontWeight.BOLD, color=ink_on(color)),
        width=BADGE_SIZE,
        height=BADGE_SIZE,
        border_radius=5,
        bgcolor=color,
        alignment=ft.Alignment.CENTER,
    )


def short(name: str, limit: int = CHIP_NAME_MAX) -> str:
    return name if len(name) <= limit else name[: limit - 1].rstrip(" ,") + "…"


def quantity_label(grams: float, portion: dict | None, per_portion: bool) -> str:
    """« 100 g », ou « 1 fruit · 150 g » quand on compare par portion."""
    if per_portion and portion:
        return f"1 {portion['label']} · {fmt(grams)} g"
    if per_portion:
        return f"{fmt(grams)} g (pas de portion connue)"
    return f"{fmt(grams)} g"


def bar(ratio: float, scale: float, color: str) -> ft.Control:
    """La barre seule : sa longueur est `ratio` rapporté au bout de l'axe `scale`. Au-delà de
    l'axe, elle est pleine et suivie d'un chevron « dépasse »."""
    overflow = ratio > scale
    units = 0 if ratio <= 0 else max(BAR_MIN_UNITS, min(BAR_UNITS, round(ratio / scale * BAR_UNITS)))
    parts: list[ft.Control] = []
    if units:
        parts.append(
            ft.Container(
                expand=units,
                height=BAR_HEIGHT,
                bgcolor=color,
                border_radius=ft.BorderRadius.only(top_right=BAR_RADIUS, bottom_right=BAR_RADIUS),
            )
        )
    if units < BAR_UNITS:
        parts.append(ft.Container(expand=BAR_UNITS - units, height=BAR_HEIGHT))
    track = ft.Row(parts, spacing=0, expand=True)
    if not overflow:
        return track
    return ft.Row(
        [
            track,
            ft.Icon(
                ft.Icons.KEYBOARD_DOUBLE_ARROW_RIGHT, size=ICONS["inline"], color=color, tooltip="Dépasse l'échelle"
            ),
        ],
        spacing=0,
        expand=True,
    )


def value_text(share: dict, unit: str, best: bool) -> ft.Control:
    """« 3.3 mg · 22 % » (ou « 3.3 g » sans repère) ; en gras pour l'aliment qui en apporte le plus."""
    if share["amount"] <= 0:
        return ft.Text("–", size=TEXT_SMALL, color=ft.Colors.GREY_500, width=VALUE_WIDTH, text_align=ft.TextAlign.RIGHT)
    text = f"{fmt(share['amount'])} {unit}"
    if share["ratio"] is not None:
        text += f" · {share['ratio'] * 100:.0f} %"
    return ft.Text(
        text,
        size=TEXT_SMALL,
        weight=ft.FontWeight.BOLD if best else None,
        color=None if best else MUTED,
        width=VALUE_WIDTH,
        text_align=ft.TextAlign.RIGHT,
        no_wrap=True,
    )


def reference_line(scale: float) -> ft.Control:
    """Trait vertical à 100 % de l'apport recommandé, superposé aux barres d'une carte."""
    units = round(BAR_UNITS / scale)
    return ft.Row(
        [
            ft.Container(width=BADGE_SIZE),
            ft.Row(
                [
                    ft.Container(expand=units),
                    ft.Container(width=1, bgcolor=REFERENCE_LINE_COLOR),
                    ft.Container(expand=BAR_UNITS - units),
                ],
                spacing=0,
                expand=True,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            ft.Container(width=VALUE_WIDTH),
        ],
        spacing=ROW_SPACING,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
        left=0,
        right=0,
        top=0,
        bottom=0,
    )


def reference_caption(nutrient: dict, recommended: float | None) -> str:
    """À droite du nom du nutriment : « recommandé : 15 mg », « maximum : 5 g » ou « sans repère »."""
    if nutrient["goal"] is None or recommended is None:
        return "sans repère"
    word = "maximum" if nutrient["goal"] == GOAL_MAX else "recommandé"
    return f"{word} : {fmt(recommended)} {nutrient['unit']}"


def nutrient_card(
    nutrient: dict, recommended: float | None, selection: list[dict], shares: dict[int, dict[str, dict]], scale: float
) -> ft.Control:
    """La carte d'un nutriment : son nom, son repère, et une barre par aliment.

    Avec un repère, la barre est la part de ce repère, sur l'échelle `scale` commune à toutes les
    cartes. Sans repère (ou avec un maximum nul), il n'y a pas de pourcentage : les barres de la
    carte se comparent entre elles, la plus longue étant pleine."""
    key = nutrient["key"]
    # L'aliment qui en apporte le plus n'est mis en avant que pour un apport à atteindre.
    best = best_slots(shares, key) if nutrient["goal"] == GOAL_MIN else set()
    header = ft.Row(
        [
            ft.Text(nutrient["label"], size=NUTRIENT_SIZE, weight=ft.FontWeight.W_600, expand=True),
            ft.Text(reference_caption(nutrient, recommended), size=TEXT_SMALL, color=MUTED),
        ],
        vertical_alignment=ft.CrossAxisAlignment.END,
    )
    own_scale = max(shares[s["slot"]][key]["amount"] for s in selection) if not recommended else None

    def bar_of(slot: int) -> ft.Control:
        share = shares[slot][key]
        if own_scale is not None:  # pas de pourcentage : échelle propre à la carte
            return bar(share["amount"], own_scale or 1.0, CHART_COLORS[slot])
        return bar(share["ratio"], scale, CHART_COLORS[slot])

    if all(shares[s["slot"]][key]["amount"] <= 0 for s in selection):
        # Rien à comparer : une ligne suffit, plutôt qu'une pile de barres vides.
        none = "Cet aliment n'en apporte pas." if len(selection) == 1 else "Aucun de ces aliments n'en apporte."
        return card(
            ft.Column([header, ft.Text(none, size=TEXT_SMALL, color=ft.Colors.GREY_500)], spacing=6), padding=14
        )
    rows = ft.Column(
        [
            ft.Row(
                [
                    badge(s["slot"]),
                    bar_of(s["slot"]),
                    value_text(shares[s["slot"]][key], nutrient["unit"], s["slot"] in best),
                ],
                spacing=ROW_SPACING,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            for s in selection
        ],
        spacing=6,
    )
    bars: ft.Control = ft.Stack([rows, reference_line(scale)]) if scale > 1 and own_scale is None else rows
    return card(ft.Column([header, bars], spacing=10), padding=14)


def show_compare(ctx: AppContext, back: Callable[[], None] | None = None) -> None:
    """`back()` : retour à l'écran d'où l'on vient (défaut : l'onglet Aliments)."""
    page = ctx.page
    back = back or ctx.router.show_foods
    profile = ctx.get_profile()
    recommended = recommended_intakes(profile)
    shown = selected_nutrients(profile)
    keys = [n["key"] for n in shown]
    # Un aliment perso supprimé ou renommé depuis la dernière visite sort de la comparaison.
    ctx.compare_selection[:] = valid_selection(ctx.compare_selection, ctx.foods)
    selection = ctx.compare_selection

    shortcuts_holder = ft.Column(spacing=6)
    legend_holder = ft.Column(spacing=6)
    chart_holder = ft.Column(spacing=10)

    def pick(name: str) -> None:
        """Un aliment est choisi (dans la recherche ou un raccourci) : il rejoint la comparaison."""
        add_food(selection, name, COMPARE_MAX_FOODS)
        food_search.value = ""
        refresh()

    def unpick(name: str) -> None:
        remove_food(selection, name)
        refresh()

    def on_quantity_change(e) -> None:
        ctx.compare_per_portion = "portion" in e.control.selected
        refresh()

    # Toucher le champ ouvre la recherche en haut de l'écran (ui/food_search.py).
    food_search = FoodSearch(ctx, pick, label="Ajouter un aliment à comparer", prefix_icon=ft.Icons.SEARCH, expand=True)
    food_field = food_search.field
    quantity_switch = ft.SegmentedButton(
        segments=[
            ft.Segment(value="100g", label=ft.Text("Pour 100 g")),
            ft.Segment(value="portion", label=ft.Text("Par portion")),
        ],
        selected=["portion" if ctx.compare_per_portion else "100g"],
        show_selected_icon=False,
        on_change=on_quantity_change,
    )

    def legend_row(item: dict, grams: float) -> ft.Control:
        portion = portion_for(item["name"], ctx.foods, ctx.state["food_units"])
        return ft.Container(
            ft.Row(
                [
                    badge(item["slot"]),
                    ft.Column(
                        [
                            ft.Text(item["name"], size=TEXT_EMPHASIS, weight=ft.FontWeight.W_600),
                            ft.Text(
                                quantity_label(grams, portion, ctx.compare_per_portion), size=TEXT_SMALL, color=MUTED
                            ),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        icon_size=ICONS["small"],
                        tooltip="Retirer de la comparaison",
                        on_click=lambda e: unpick(item["name"]),
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.only(left=12, right=2, top=4, bottom=4),
            border_radius=12,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        )

    def shortcuts() -> list[ft.Control]:
        """Raccourcis : les aliments les plus souvent notés qui ne sont pas déjà comparés."""
        if len(selection) >= COMPARE_MAX_FOODS:
            return []
        frequent = frequent_foods(ctx.state["journal"], ctx.foods, COMPARE_SUGGESTIONS + len(selection))
        names = [n for n in frequent if not is_selected(selection, n)][:COMPARE_SUGGESTIONS]
        if not names:
            return []
        chips = [
            ft.Chip(label=ft.Text(short(n), size=TEXT_SMALL), on_click=lambda e, n=n: pick(n), tooltip=n) for n in names
        ]
        return [
            ft.Text("Souvent notés", size=TEXT_SMALL, color=MUTED),
            ft.Row(chips, scroll=ft.ScrollMode.HIDDEN, spacing=6),
        ]

    def empty_state() -> list[ft.Control]:
        return [
            ft.Container(
                ft.Column(
                    [
                        ft.Icon(ft.Icons.BAR_CHART, size=ICONS["empty_state"], color=ft.Colors.GREY_500),
                        ft.Text(
                            "Cherche un aliment pour voir ce qu'il apporte.",
                            size=TEXT_SUBTITLE,
                            weight=ft.FontWeight.W_600,
                        ),
                        ft.Text(
                            f"Ajoutes-en jusqu'à {COMPARE_MAX_FOODS} pour les comparer, nutriment par nutriment.",
                            color=MUTED,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                ),
                padding=ft.Padding.symmetric(vertical=32),
                alignment=ft.Alignment.CENTER,
            )
        ]

    def chart(grams: dict[int, float]) -> list[ft.Control]:
        if not shown:
            return [ft.Text("Aucun nutriment suivi : choisis-en dans ton profil.", color=MUTED)]
        shares = {
            s["slot"]: nutrient_shares(s["name"], grams[s["slot"]], ctx.foods, recommended, keys) for s in selection
        }
        ratios = [share["ratio"] for by_key in shares.values() for share in by_key.values()]
        scale = axis_max(ratios, COMPARE_SCALE_MAX)
        caption = f"Longueur des barres : part de ton repère journalier. Barre pleine = {scale * 100:.0f} %"
        caption += ", trait vertical = 100 %." if scale > 1 else "."
        if any(r is not None and r > scale for r in ratios):
            caption += " Un chevron » signale un apport qui dépasse l'échelle."
        if any(r is None for r in ratios):
            caption += " Sans repère, les barres d'une carte se comparent seulement entre elles."
        controls: list[ft.Control] = [ft.Text(caption, size=TEXT_SMALL, color=MUTED)]
        for group in dict.fromkeys(n["group"] for n in shown):
            controls.append(ft.Text(group, size=TEXT_HEADING, weight=ft.FontWeight.W_600))
            controls += [
                nutrient_card(n, recommended[n["key"]], selection, shares, scale) for n in shown if n["group"] == group
            ]
        return controls

    def refresh() -> None:
        full = len(selection) >= COMPARE_MAX_FOODS
        food_field.disabled = full
        food_field.hint_text = (
            f"{COMPARE_MAX_FOODS} aliments au maximum : retires-en un" if full else "ex : lentilles cuites"
        )
        grams = {
            s["slot"]: compared_grams(s["name"], ctx.foods, ctx.state["food_units"], ctx.compare_per_portion)
            for s in selection
        }
        shortcuts_holder.controls = shortcuts()
        legend_holder.controls = [legend_row(s, grams[s["slot"]]) for s in selection]
        quantity_switch.visible = bool(selection)
        chart_holder.controls = chart(grams) if selection else empty_state()
        page.update()

    appbar = ft.AppBar(
        title=ft.Text("Comparer", weight=ft.FontWeight.BOLD),
        center_title=False,
        leading=ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Retour", on_click=lambda e: back()),
    )
    show_screen(
        ctx,
        ft.Column(
            [
                ft.Text("Ce que chaque aliment apporte, nutriment par nutriment.", color=ft.Colors.GREY_700),
                ft.Row([food_field]),
                shortcuts_holder,
                legend_holder,
                ft.Row([quantity_switch], alignment=ft.MainAxisAlignment.CENTER),
                chart_holder,
            ],
            spacing=10,
        ),
        appbar=appbar,
    )
    refresh()
