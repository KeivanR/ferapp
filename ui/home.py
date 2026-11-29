"""Page principale : saisie des repas, cercles de complétion par nutriment, liste des repas.

Elle affiche aujourd'hui par défaut, mais n'importe quel jour passé s'affiche et se modifie
de la même façon : flèches ‹ › pour la veille / le lendemain, calendrier en touchant la date,
ou toucher un jour dans l'onglet Semaine. On ne peut pas aller dans le futur.
"""

from __future__ import annotations

import datetime

import flet as ft

from nutrition import (
    daily_totals,
    recommended_intakes,
    selected_nutrients,
    top_nutrient,
)

from .context import AppContext
from .dates import day_title, meals_title, numeric_date, picked_date
from .food_search import FoodSearch
from .layout import screen_title, show_popup, show_screen
from .nutrient_detail import show_nutrient_detail
from .rings import rings_grid
from .style import COLOR_HINT, COLOR_POSITIVE, HISTORY_YEARS, SIZES, TEXT_HEADING, TEXT_SMALL, TEXT_WINDOW_TITLE
from .widgets import QuantityInput, fmt, make_grams_input, validate, validate_with_quantity


def day_bar(ctx: AppContext, day: datetime.date, today: datetime.date) -> ft.Control:
    """‹ 23/09/2026 › [Aujourd'hui] : change le jour affiché. Toucher la date ouvre un calendrier
    pour aller directement à n'importe quel jour passé."""

    def go_to(new_day: datetime.date) -> None:
        ctx.router.show_main(new_day)

    def on_pick(e) -> None:
        if picker.value:
            go_to(picked_date(picker.value))

    picker = ft.DatePicker(
        value=day,
        first_date=today.replace(year=today.year - HISTORY_YEARS),
        last_date=today,
        help_text="Choisis le jour à modifier",
        on_change=on_pick,
    )
    one_day = datetime.timedelta(days=1)
    return ft.Row(
        [
            ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Jour précédent", on_click=lambda e: go_to(day - one_day)),
            ft.TextButton(
                numeric_date(day),
                icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
                tooltip="Choisir un jour",
                on_click=lambda e: ctx.page.show_dialog(picker),
            ),
            ft.IconButton(
                ft.Icons.CHEVRON_RIGHT,
                tooltip="Jour suivant",
                disabled=day >= today,
                on_click=lambda e: go_to(day + one_day),
            ),
            ft.TextButton("Aujourd'hui", icon=ft.Icons.TODAY, visible=day != today, on_click=lambda e: go_to(today)),
        ],
        spacing=0,
    )


def show_main(ctx: AppContext, day: datetime.date | None = None) -> None:
    """`day` : jour à afficher et modifier ; None = aujourd'hui."""
    page = ctx.page
    today = datetime.date.today()
    day = min(day or today, today)  # pas de jour futur
    ctx.home_day = None if day == today else day  # pour y revenir depuis le profil, etc.
    profile = ctx.get_profile()
    recommended = recommended_intakes(profile)
    shown = selected_nutrients(profile)

    rings_holder = ft.Container()  # grille des cercles (ui/rings.py), reconstruite à chaque refresh()
    entries_col = ft.Column(spacing=0)

    # Toucher le champ « Aliment » ouvre la recherche en haut de l'écran, par-dessus la page
    # floutée (ui/food_search.py) : ses suggestions restent visibles au-dessus du clavier.
    # Une fois l'aliment choisi, la barre « Quantité » apparaît juste dessous, dans la même
    # recherche, et reçoit aussitôt le curseur. La quantité se saisit en grammes ou dans une unité
    # familière propre à l'aliment (ex. « 2 fruits ») — voir ui/widgets.QuantityInput. Pas de
    # bouton pour valider : Entrée dans le champ quantité ajoute l'aliment et ferme la recherche.
    async def on_food_picked(name: str) -> None:
        quantity.set_food(name)  # unités de cet aliment ; rafraîchit aussi la page
        if quantity.is_empty():
            await quantity.focus()
        else:
            await add_entry()

    async def on_quantity_submit(e=None):
        await add_entry()

    quantity = QuantityInput(ctx, on_submit=on_quantity_submit, hint_text="Tape la quantité puis Entrée")
    food_search = FoodSearch(
        ctx, on_food_picked, on_create=lambda: ctx.router.show_custom_food(), quantity=quantity, expand=True
    )
    food_field = food_search.field

    def open_nutrient_detail(nutrient: dict) -> None:
        """Toucher un cercle : il s'ouvre en grand, avec la part de chaque aliment du jour."""
        label = None if day == today else day_title(day, today)
        show_nutrient_detail(ctx, nutrient, ctx.entries_for(day), recommended[nutrient["key"]], day_label=label)

    def refresh():
        entries = ctx.entries_for(day)
        totals = daily_totals(entries, ctx.foods)
        # Largeur disponible pour les cercles : l'écran moins ses marges (None tant qu'inconnue).
        width = page.width - 2 * SIZES["screen"]["padding_sides"] if page.width else None
        rings_holder.content = rings_grid(shown, totals, recommended, on_click=open_nutrient_detail, width=width)
        entries_col.controls = [build_entry_tile(i, e) for i, e in enumerate(entries)] or [
            ft.Text(
                "Rien d'ajouté pour l'instant." if day == today else "Rien de noté ce jour-là.",
                color=COLOR_HINT,
            )
        ]
        page.update()

    def build_entry_tile(i: int, e: dict) -> ft.Control:
        """Une ligne du journal : aliment, grammage et nutriment le plus apporté."""
        top = top_nutrient(e, ctx.foods, recommended, shown)
        if top:
            detail = (
                f"{top['label']} : {fmt(top['amount'])} {top['unit']} ({top['share'] * 100:.0f} % de l'apport du jour)"
            )
        else:
            detail = "Aucune donnée pour les nutriments choisis"
        return ft.ListTile(
            title=ft.Text(f"{e['food']} — {fmt(e['grams'])} g"),
            subtitle=ft.Text(detail, size=TEXT_SMALL, color=COLOR_POSITIVE if top else COLOR_HINT),
            trailing=ft.Row(
                [
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Modifier", on_click=lambda ev, i=i: open_edit(i)),
                    ft.IconButton(
                        ft.Icons.DELETE_OUTLINE, tooltip="Supprimer", on_click=lambda ev, i=i: delete_entry(i)
                    ),
                ],
                tight=True,
                spacing=0,
            ),
            on_click=lambda ev, i=i: open_edit(i),
        )

    async def add_entry(e=None):
        """Ajoute l'aliment saisi au jour affiché (déclenché par Entrée, pas de bouton)."""
        if not (food_field.value or "").strip() and quantity.is_empty():
            return  # Entrée sur des champs vides : rien à faire, pas de message d'erreur
        checked = validate_with_quantity(ctx, food_field, quantity)
        if checked is None:
            return
        food, grams = checked
        ctx.remember_unit(food["name"], quantity.unit_label)  # présélectionnée la prochaine fois
        ctx.add_entry(day, food["name"], grams)  # sauvegarde aussi l'unité retenue
        food_search.value = ""
        quantity.reset()
        food_search.close()
        refresh()

    def delete_entry(index: int):
        ctx.delete_entry(day, index)
        refresh()

    def open_edit(index: int):
        """Fenêtre pour corriger l'aliment et/ou le grammage d'une entrée du jour."""
        entries = ctx.entries_for(day)
        if not 0 <= index < len(entries):
            return
        entry = entries[index]

        # Une fenêtre show_popup (et non un ft.AlertDialog) : la recherche d'aliment, ouverte
        # depuis elle, s'affiche ainsi par-dessus (une boîte de dialogue resterait devant).
        edit_grams = make_grams_input(ctx, lambda e: save_edit())
        edit_grams.value = f"{entry['grams']:g}"

        async def focus_grams(name: str) -> None:
            await edit_grams.focus()

        edit_food = FoodSearch(ctx, focus_grams)
        edit_food.value = entry["food"]

        def save_edit(e=None):
            checked = validate(ctx, edit_food.field, edit_grams)
            if checked is None:
                return
            food, grams = checked
            ctx.replace_entry(day, index, food["name"], grams)
            close()
            refresh()

        close = show_popup(
            ctx,
            ft.Column(
                [
                    ft.Text("Modifier l'entrée", size=TEXT_WINDOW_TITLE, weight=ft.FontWeight.BOLD),
                    edit_food.field,
                    edit_grams,
                    ft.Row(
                        [
                            ft.TextButton("Annuler", on_click=lambda e: close()),
                            ft.FilledButton("Enregistrer", on_click=save_edit),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
        )

    show_screen(
        ctx,
        ft.Column(
            [
                screen_title(
                    day_title(day, today),
                    day_bar(ctx, day, today),
                    trailing=ft.IconButton(
                        ft.Icons.PERSON_OUTLINE, tooltip="Mon profil", on_click=lambda e: ctx.router.show_profile()
                    ),
                ),
                ft.Container(height=8),
                rings_holder,
                ft.Container(height=8),
                ft.Row([food_field]),
                ft.Row(
                    [
                        # Ouvre l'écran de création d'un aliment personnalisé (ui/custom_food.py).
                        ft.TextButton(
                            "Ajouter",
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            tooltip="Ajouter un aliment qui n'est pas dans la liste",
                            on_click=lambda e: ctx.router.show_custom_food(),
                        ),
                    ],
                ),
                ft.Divider(height=24),
                ft.Text(meals_title(day, today), size=TEXT_HEADING, weight=ft.FontWeight.W_600),
                entries_col,
            ],
            spacing=8,
        ),
        tab="accueil",
    )
    refresh()
