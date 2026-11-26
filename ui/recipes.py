"""Onglet « Recettes » : les recettes du catalogue (config/recettes.toml) et les recettes perso,
classées selon ce qu'elles apportent pour un ou plusieurs nutriments choisis, avec une recherche
par nom, un filtre par catégorie et un bouton pour ajouter une recette.

  - un nutriment : classement par quantité (par part, ou pour 100 g) ;
  - plusieurs : classement par la part moyenne de leurs repères couverte (ranking.coverage),
    avec le détail nutriment par nutriment sous chaque recette ;
  - toucher une recette ouvre sa fiche (ingrédients, teneurs) ; la case à droite la met de côté
    pour la comparaison, ouverte par le bouton flottant « Comparer ».
"""

from __future__ import annotations

import flet as ft

from comparison import compared_grams
from nutrition import STATUS_DONE, recommended_intakes
from ranking import amount_in, coverage, rank_by_coverage, search_filter

from .browse import (
    FAB_CLEARANCE,
    NUTRIENT_BY_KEY,
    amount_value,
    compare_fab,
    compare_toggle,
    item_row,
    more_button,
    new_settings,
    quantity_text,
    search_field,
    sort_controls,
)
from .context import AppContext
from .layout import screen_title, set_fab, show_screen
from .style import COLOR_INFO, LIST_PAGE_SIZE, status_color
from .widgets import plural

SCOPE_ALL, SCOPE_MINE = "all", "mine"


def recipe_subtitle(ctx: AppContext, recipe: dict, grams: float, per_portion: bool) -> str:
    """« Plat · pour 1 part (350 g) », « Ta recette · pour 100 g »."""
    origin = "Ta recette" if recipe.get("custom") else recipe.get("category", "Recette")
    return f"{origin} · {quantity_text(ctx, recipe, grams, per_portion)}"


def show_recipes(ctx: AppContext) -> None:
    page = ctx.page
    if ctx.recipes_browse is None:
        ctx.recipes_browse = new_settings(ctx, per_portion=True, with_reference_only=True)
    settings = ctx.recipes_browse
    references = recommended_intakes(ctx.get_profile())
    recipes = [f for f in ctx.foods.values() if f.get("recipe")]
    categories = list(dict.fromkeys(r["category"] for r in recipes if r.get("catalog")))
    mine_count = sum(bool(r.get("custom")) for r in recipes)

    subtitle = ft.Text(color=ft.Colors.GREY_700)
    list_col = ft.Column(spacing=8)
    controls_holder = ft.Container()
    scope_chips: dict[str, ft.Chip] = {}

    def back_here() -> None:
        ctx.router.show_recipes()

    def grams_for(recipe: dict) -> float:
        return compared_grams(recipe["name"], ctx.foods, ctx.state["food_units"], settings.per_portion)

    def in_scope(recipe: dict) -> bool:
        if settings.scope == SCOPE_ALL:
            return True
        if settings.scope == SCOPE_MINE:
            return bool(recipe.get("custom"))
        return recipe.get("category") == settings.scope

    def row(recipe: dict) -> ft.Control:
        grams = grams_for(recipe)
        keys = settings.keys
        if len(keys) == 1:
            text, ratio, color = amount_value(keys[0], amount_in(recipe, keys[0], grams), references.get(keys[0]))
            fraction, details = ratio or 0.0, None
        else:
            score = coverage(recipe, grams, keys, references) or 0.0
            text, fraction, color = f"{score * 100:.0f} % des repères", score, COLOR_INFO
            parts = []
            for key in keys:
                _, part, _ = amount_value(key, amount_in(recipe, key, grams), references.get(key))
                parts.append(f"{NUTRIENT_BY_KEY[key]['label']} {0 if part is None else part * 100:.0f} %")
            details = " · ".join(parts)
            color = status_color(STATUS_DONE) if score >= 1 else color
        return item_row(
            recipe,
            recipe_subtitle(ctx, recipe, grams, settings.per_portion),
            text,
            fraction,
            color,
            on_open=lambda: ctx.router.show_food_detail(recipe["name"], back=back_here),
            compare=compare_toggle(ctx, recipe["name"], on_compare_change),
            details=details,
        )

    def refresh() -> None:
        shown = rank_by_coverage(
            search_filter([r for r in recipes if in_scope(r)], settings.query),
            settings.keys,
            references,
            grams_for,
            settings.descending,
        )
        what = (
            "teneur en " + NUTRIENT_BY_KEY[settings.keys[0]]["label"].lower()
            if len(settings.keys) == 1
            else "repères couverts"
        )
        subtitle.value = f"{plural(len(shown), 'recette')}, classées par {what}"
        controls_holder.content = sort_controls(ctx, settings, refresh, multiple=True, with_reference_only=True)
        for key, chip in scope_chips.items():
            chip.selected = key == settings.scope
        rows = [row(r) for r in shown[: settings.limit]]
        if not rows:
            rows = [ft.Text("Aucune recette ne correspond.", color=ft.Colors.GREY_600)]
        remaining = len(shown) - settings.limit
        if remaining > 0:
            rows.append(more_button(remaining, show_more))
        rows.append(ft.Container(height=FAB_CLEARANCE))  # le bouton « Comparer » ne cache pas la fin
        list_col.controls = rows
        page.update()

    def show_more() -> None:
        settings.limit += LIST_PAGE_SIZE
        refresh()

    def on_compare_change() -> None:
        set_fab(ctx, compare_fab(ctx, back_here))
        page.update()

    def set_scope(scope: str) -> None:
        settings.scope = scope
        settings.limit = LIST_PAGE_SIZE
        refresh()

    def add_recipe(e) -> None:
        ctx.router.show_custom_food(
            kind="recipe", back=back_here, on_saved=lambda name: ctx.router.show_food_detail(name, back=back_here)
        )

    scopes = [(SCOPE_ALL, "Toutes"), (SCOPE_MINE, f"Mes recettes ({mine_count})"), *[(c, c) for c in categories]]
    for key, label in scopes:
        scope_chips[key] = ft.Chip(label=ft.Text(label), show_checkmark=False, on_select=lambda e, k=key: set_scope(k))
    show_screen(
        ctx,
        ft.Column(
            [
                screen_title(
                    "Recettes",
                    subtitle,
                    trailing=ft.FilledButton("Ajouter", icon=ft.Icons.ADD, on_click=add_recipe),
                ),
                search_field(settings, "Rechercher une recette", refresh),
                controls_holder,
                ft.Row(list(scope_chips.values()), scroll=ft.ScrollMode.HIDDEN, spacing=6),
                list_col,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        tab="recettes",
        fab=compare_fab(ctx, back_here),
    )
    refresh()
