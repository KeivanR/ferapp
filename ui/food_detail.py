"""Fiche d'un aliment ou d'une recette, ouverte en le touchant dans l'onglet Aliments ou Recettes :
d'où il vient (table Ciqual, catalogue de recettes, ou aliment perso), sa recette s'il en a une,
ses unités, ses teneurs pour 100 g (et pour une portion) et où il sert. Lecture seule : c'est
d'ici qu'on l'ajoute à la comparaison, et, pour un aliment perso, qu'on passe à la modification
(ui/custom_food.py) ou à la suppression.

La suppression demande confirmation : elle retire aussi l'aliment des repas où il est noté, et
elle est refusée tant qu'une recette l'utilise (logique dans custom_foods.py).
"""

from __future__ import annotations

from typing import Callable

import flet as ft

from comparison import add_food, is_selected, remove_food
from nutrition import NUTRIENTS, normalize

from .browse import FAB_CLEARANCE, compare_fab
from .context import AppContext
from .layout import show_screen
from .style import (
    COLOR_CUSTOM,
    COLOR_ERROR,
    COLOR_FAINT,
    COLOR_MUTED,
    COMPARE_MAX_FOODS,
    SIZES,
    TEXT_HEADING,
    TEXT_PAGE_TITLE,
    TEXT_SMALL,
)
from .widgets import fmt, plural

VALUE_WIDTH = SIZES["food_detail"]["value_width"]  # une colonne de valeurs (« 1284 mg ») ; config/tailles.toml


def section_title(text: str) -> ft.Control:
    return ft.Text(text, size=TEXT_HEADING, weight=ft.FontWeight.W_600)


def value_row(label: str, *values: str, muted: bool = False) -> ft.Control:
    """Une ligne « libellé ........ valeur [valeur] » (colonnes de valeurs alignées à droite)."""
    color = COLOR_FAINT if muted else None
    cells = [ft.Text(v, color=color, width=VALUE_WIDTH, text_align=ft.TextAlign.RIGHT) for v in values]
    return ft.Row([ft.Text(label, expand=True, color=color), *cells], spacing=12)


def recipe_section(food: dict) -> list[ft.Control]:
    """La recette : ingrédients et grammages, poids total, poids final du plat s'il a été précisé."""
    ingredients = food.get("ingredients", [])
    total = sum(i["grams"] for i in ingredients)
    rows = [value_row(i["food"], f"{fmt(i['grams'])} g") for i in ingredients]
    if food.get("servings"):
        weights_note = f"{plural(food['servings'], 'part')} de {fmt(food['portion']['grams'])} g"
        rows.append(ft.Text(weights_note, size=TEXT_SMALL, color=COLOR_MUTED))
    weights = [ft.Text(f"Poids total des ingrédients : {fmt(total)} g", size=TEXT_SMALL, color=COLOR_MUTED)]
    if food.get("final_weight"):
        weights.append(
            ft.Text(f"Poids final du plat : {fmt(food['final_weight'])} g", size=TEXT_SMALL, color=COLOR_MUTED)
        )
    return [section_title("Recette"), ft.Column(rows, spacing=6), *weights]


def nutrients_section(food: dict, portion: dict | None = None) -> list[ft.Control]:
    """Teneurs pour 100 g, par groupe, et pour une portion (`portion` : {"label", "grams"}) dans
    une seconde colonne ; les nutriments absents (0) sont grisés."""
    title = "Pour 100 g" + (f"  ·  pour 1 {portion['label']} ({fmt(portion['grams'])} g)" if portion else "")
    controls: list[ft.Control] = [section_title(title)]
    for group in dict.fromkeys(n["group"] for n in NUTRIENTS):
        controls.append(ft.Text(group, weight=ft.FontWeight.W_600, color=COLOR_MUTED))
        rows = []
        for n in (n for n in NUTRIENTS if n["group"] == group):
            amount = food["per100"].get(n["key"], 0.0)
            values = [f"{fmt(amount)} {n['unit']}" if amount else "–"]
            if portion:
                values.append(f"{fmt(amount * portion['grams'] / 100)} {n['unit']}" if amount else "–")
            rows.append(value_row(n["label"], *values, muted=not amount))
        controls.append(ft.Column(rows, spacing=4))
    return controls


def usage_text(usage: dict) -> str:
    """« Noté 3 fois dans tes repas. Utilisé dans la recette : Bol du matin. »"""
    text = f"Noté {usage['meals']} fois dans tes repas." if usage["meals"] else "Jamais noté dans tes repas."
    if usage["recipes"]:
        word = "les recettes" if len(usage["recipes"]) > 1 else "la recette"
        text += f" Utilisé dans {word} : {', '.join(usage['recipes'])}."
    return text


def confirm_delete(ctx: AppContext, food: dict, on_deleted: Callable[[], None]) -> None:
    """Fenêtre de confirmation avant de supprimer `food` ; explique ce qui sera supprimé avec lui,
    ou pourquoi ce n'est pas possible (une recette l'utilise)."""
    page, name = ctx.page, food["name"]
    usage = ctx.food_usage(name)

    if usage["recipes"]:
        listed = ", ".join(f"« {r} »" for r in usage["recipes"])
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Suppression impossible"),
                content=ft.Text(
                    f"« {name} » est utilisé dans {listed}. Retire-le d'abord de cette recette, ou supprime la recette."
                ),
                actions=[ft.TextButton("OK", on_click=lambda e: page.pop_dialog())],
            )
        )
        return

    def delete(e=None):
        ctx.delete_custom_food(name)
        page.pop_dialog()
        on_deleted()

    where = "du repas" if usage["meals"] == 1 else "des " + plural(usage["meals"], "repas")
    consequence = f" Il sera aussi retiré {where} où il est noté." if usage["meals"] else ""
    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Supprimer « {name} » ?"),
            content=ft.Text("Cette action est définitive." + consequence),
            actions=[
                ft.TextButton("Annuler", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton("Supprimer", style=ft.ButtonStyle(bgcolor=COLOR_ERROR), on_click=delete),
            ],
        )
    )


def origin_text(food: dict, custom: dict | None) -> str:
    """D'où vient l'aliment : « Table Ciqual », « Recette · Plat · 4 parts », « Ta recette, 3 ingrédients »..."""
    if custom is not None:
        if custom.get("kind") == "recipe":
            return "Ta recette, " + plural(len(custom.get("ingredients", [])), "ingrédient")
        return "Ton aliment, nutriments saisis à la main"
    if food.get("catalog"):
        return f"Recette · {food['category']} · {plural(food['servings'], 'part')}"
    return "Table Ciqual"


def show_food_detail(ctx: AppContext, name: str, back: Callable[[], None] | None = None) -> None:
    """Fiche de l'aliment ou de la recette `name` ; `back()` ramène à la liste d'où l'on vient
    (défaut : l'onglet Aliments). Un aliment perso s'y modifie ou s'y supprime."""
    back = back or ctx.router.show_foods
    food = ctx.foods.get(normalize(name))
    if food is None:  # supprimé entre-temps : retour à la liste
        back()
        return
    custom = ctx.custom_food(food["name"])  # None pour la table Ciqual et le catalogue
    recipe = custom if custom is not None and custom.get("kind") == "recipe" else food if food.get("catalog") else None
    units = ctx.units_for(food["name"])

    def reopen(new_name: str | None = None) -> None:
        ctx.router.show_food_detail(new_name or food["name"], back=back)

    def edit(e=None) -> None:
        # Annuler revient à cette fiche ; Enregistrer aussi, sous le nouveau nom s'il a changé.
        ctx.router.show_custom_food(name=food["name"], back=reopen, on_saved=reopen)

    def delete(e=None) -> None:
        confirm_delete(ctx, custom, on_deleted=back)

    def toggle_compare(e=None) -> None:
        if is_selected(ctx.compare_selection, food["name"]):
            remove_food(ctx.compare_selection, food["name"])
        elif not add_food(ctx.compare_selection, food["name"], COMPARE_MAX_FOODS):
            ctx.page.show_dialog(ft.SnackBar(ft.Text(f"{COMPARE_MAX_FOODS} au maximum : retires-en un d'abord.")))
            return
        reopen()

    selected = is_selected(ctx.compare_selection, food["name"])
    actions: list[ft.Control] = [
        ft.OutlinedButton(
            "Retirer de la comparaison" if selected else "Comparer",
            icon=ft.Icons.CHECK_BOX if selected else ft.Icons.BAR_CHART,
            on_click=toggle_compare,
        )
    ]
    if custom is not None:
        actions = [
            ft.FilledButton("Modifier", icon=ft.Icons.EDIT, on_click=edit),
            ft.OutlinedButton("Supprimer", icon=ft.Icons.DELETE_OUTLINE, on_click=delete),
            *actions,
        ]
    body: list[ft.Control] = [
        ft.Row(
            [
                ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Retour", on_click=lambda e: back()),
                ft.Text(
                    food["name"],
                    size=TEXT_PAGE_TITLE,
                    weight=ft.FontWeight.BOLD,
                    color=COLOR_CUSTOM if custom is not None else None,
                    expand=True,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
        ft.Text(origin_text(food, custom), color=COLOR_MUTED),
        ft.Text(usage_text(ctx.food_usage(food["name"])), size=TEXT_SMALL, color=COLOR_MUTED),
        ft.Row(actions, spacing=10, wrap=True, run_spacing=8),
        ft.Divider(height=16),
    ]
    if recipe is not None:
        body += [*recipe_section(recipe), ft.Divider(height=16)]
    if units:
        body += [
            section_title("Unités"),
            ft.Column([value_row(f"1 {u['label']}", f"{fmt(u['grams'])} g") for u in units], spacing=6),
            ft.Divider(height=16),
        ]
    body += nutrients_section(food, units[0] if units else None)
    body.append(ft.Container(height=FAB_CLEARANCE))  # le bouton « Comparer » ne cache pas la fin
    show_screen(
        ctx,
        ft.Column(body, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        fab=compare_fab(ctx, reopen),
    )
