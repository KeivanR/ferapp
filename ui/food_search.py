"""Recherche d'un aliment, pensée pour le téléphone.

Le champ « Aliment » affiché dans la page ne se tape pas directement : le toucher ouvre la
recherche EN HAUT de l'écran, par-dessus la page floutée (ui/layout.show_popup, top=True). Le
champ de saisie et ses suggestions restent ainsi au-dessus du clavier, sans avoir à faire défiler
la page pour les voir. Tant que rien n'est tapé, la recherche propose les aliments les plus
souvent notés.

Choisir un aliment (toucher une suggestion, ou Entrée : l'aliment tapé s'il existe, sinon la
première suggestion) écrit l'aliment dans le champ de la page et prévient l'écran par
`on_pick(nom)`. Ensuite :
  - sans `quantity` : la recherche se ferme ;
  - avec `quantity` (un ui/widgets.QuantityInput, ex. l'accueil) : la recherche reste ouverte et
    la barre « Quantité » apparaît sous l'aliment choisi, à la place des suggestions, toujours
    au-dessus du clavier. C'est à l'écran de fermer la recherche (`close()`) une fois l'aliment
    ajouté. Retaper dans la recherche masque la quantité et ramène les suggestions ; rouvrir la
    recherche avec un aliment déjà choisi reprend à la quantité.
Toucher en dehors ferme la recherche (l'aliment déjà choisi reste dans le champ de la page).

Utilisé par l'accueil (repas du jour et modification d'une entrée), l'onglet Comparer et la
saisie des ingrédients d'une recette. Les fonctions de validation de ui/widgets.py
(validate, validate_with_quantity) lisent `FoodSearch.field`, un ft.TextField ordinaire.
"""

from __future__ import annotations

import asyncio
import inspect
from typing import Awaitable, Callable

import flet as ft

from journal import frequent_foods
from nutrition import SEARCH_LIMIT, find_food, search_foods

from .context import AppContext
from .layout import show_popup
from .style import COLOR_HINT, COLOR_MUTED, TEXT_SMALL
from .widgets import QuantityInput, suggestion_tile

FOCUS_DELAY = 0.05  # s, laisse la recherche s'afficher avant d'y placer le curseur
PickHandler = Callable[[str], None] | Callable[[str], Awaitable[None]]


class FoodSearch:
    """Champ « Aliment » qui ouvre la recherche en haut de l'écran. À placer dans la page via
    `.field` (ft.TextField en lecture seule) ; `on_pick(nom)` est appelé une fois l'aliment choisi
    (fonction normale ou `async`)."""

    def __init__(
        self,
        ctx: AppContext,
        on_pick: PickHandler | None = None,
        *,
        label: str = "Aliment",
        hint_text: str = "ex : lentilles cuites",
        on_create: Callable[[], None] | None = None,
        quantity: QuantityInput | None = None,
        **field_kwargs,
    ):
        """`on_create` : si fourni, la recherche propose « Ajouter un aliment » quand rien ne
        correspond (ouvre l'écran de création). `quantity` : si fourni, sa barre s'affiche dans la
        recherche une fois l'aliment choisi (voir plus haut). `field_kwargs` : passés au
        ft.TextField de la page (expand, width, prefix_icon...)."""
        self.ctx = ctx
        self.on_pick = on_pick
        self.on_create = on_create
        self.quantity = quantity
        self.hint_text = hint_text
        self._close: Callable[[], None] | None = None  # ferme la recherche ouverte (voir open)
        self.field = ft.TextField(
            label=label,
            hint_text=hint_text,
            read_only=True,  # on ne tape pas ici : le toucher ouvre la recherche
            mouse_cursor=ft.MouseCursor.CLICK,
            on_click=lambda e: self.open(),
            **field_kwargs,
        )

    @property
    def value(self) -> str:
        return self.field.value or ""

    @value.setter
    def value(self, name: str) -> None:
        self.field.value = name
        self.field.error = None

    def close(self) -> None:
        """Ferme la recherche si elle est ouverte (ex. une fois l'aliment et sa quantité ajoutés)."""
        if self._close:
            self._close()
            self._close = None

    def open(self) -> None:
        """Ouvre la recherche en haut de l'écran."""
        if self.field.disabled:
            return
        page = self.ctx.page
        # Avec une barre « Quantité » et un aliment déjà choisi, on reprend à la quantité. Sinon on
        # repart d'une recherche vide (le plus souvent, on cherche un AUTRE aliment) ; l'aliment
        # déjà choisi est rappelé en indication.
        resume = self.quantity is not None and find_food(self.value, self.ctx.foods) is not None
        query = ft.TextField(
            label=self.field.label,
            value=self.value if resume else "",
            hint_text=self.value or self.hint_text,
            prefix_icon=ft.Icons.SEARCH,
            autofocus=not resume,
        )
        # La carte s'arrête juste sous la dernière suggestion (ou sous la quantité) : le reste de la
        # page reste visible, flouté. Si elle ne tient pas au-dessus du clavier, elle défile
        # (ui/layout.show_popup).
        results = ft.Column(spacing=0)
        quantity_box = ft.Container(
            self.quantity.control if self.quantity else None, visible=resume, padding=ft.Padding.only(top=6)
        )
        content = ft.Column(
            [query, quantity_box, results],
            spacing=6,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        async def choose(name: str) -> None:
            self.value = name
            if self.quantity is None:
                close()
            else:
                query.value = name
                query.error = None
                results.controls = []
                quantity_box.visible = True
            page.update()
            if self.on_pick:
                result = self.on_pick(name)
                if inspect.isawaitable(result):
                    await result

        def show_results() -> None:
            text = query.value or ""
            if not text.strip():
                recent = frequent_foods(self.ctx.state["journal"], self.ctx.foods, SEARCH_LIMIT)
                header = [section_title("Souvent notés")] if recent else []
                results.controls = header + [suggestion_tile(self.ctx, n, choose) for n in recent]
                return
            matches = search_foods(text, self.ctx.foods)
            results.controls = [suggestion_tile(self.ctx, m, choose) for m in matches]
            if not matches:
                results.controls = [note("Aucun aliment ne correspond.")]
                if self.on_create:
                    results.controls.append(create_tile(self.on_create, close))

        def on_change(e) -> None:
            query.error = None
            quantity_box.visible = False  # on cherche un autre aliment
            show_results()
            page.update()

        async def on_submit(e) -> None:
            """Entrée : l'aliment tapé s'il existe, sinon la première suggestion."""
            text = query.value or ""
            food = find_food(text, self.ctx.foods)
            matches = [food["name"]] if food else search_foods(text, self.ctx.foods)
            if matches:
                await choose(matches[0])
            elif text.strip():
                query.error = "Aucun aliment ne correspond"
                page.update()

        async def focus_first() -> None:
            # autofocus ne suffit pas toujours (navigateur) : on place le curseur une fois la carte affichée.
            await asyncio.sleep(FOCUS_DELAY)
            await (self.quantity.focus() if resume else query.focus())

        query.on_change = on_change
        query.on_submit = on_submit
        if not resume:
            show_results()
        close = show_popup(self.ctx, content, top=True)
        self._close = close
        page.run_task(focus_first)


def section_title(text: str) -> ft.Control:
    """Petit titre au-dessus d'une liste de suggestions (aligné sur leur texte)."""
    return ft.Container(
        ft.Text(text, size=TEXT_SMALL, color=COLOR_MUTED), padding=ft.Padding.only(left=16, top=6, bottom=2)
    )


def note(text: str) -> ft.Control:
    """Message à la place des suggestions (aligné sur leur texte)."""
    return ft.Container(ft.Text(text, color=COLOR_HINT), padding=ft.Padding.only(left=16, top=8, bottom=4))


def create_tile(on_create: Callable[[], None], close: Callable[[], None]) -> ft.Control:
    """« Ajouter un aliment » : quand la base ne contient pas ce que l'on cherche."""

    def create(e) -> None:
        close()
        on_create()

    return ft.ListTile(
        leading=ft.Icon(ft.Icons.ADD_CIRCLE_OUTLINE),
        title=ft.Text("Ajouter un aliment qui n'est pas dans la liste"),
        dense=True,
        on_click=create,
    )
