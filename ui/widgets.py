"""Petits widgets et validations réutilisés par plusieurs écrans : formatage des nombres,
suggestion d'aliment, saisie d'un grammage ou d'une quantité, validation d'un aliment et de sa
quantité ensemble. La recherche d'un aliment elle-même est dans ui/food_search.py.
"""

from __future__ import annotations

import inspect

import flet as ft

from nutrition import GOAL_MAX, GRAMS_UNIT, find_food, normalize, parse_grams

from .context import AppContext
from .layout import show_popup
from .style import (
    COLOR_ACCENT,
    COLOR_BADGE,
    COLOR_CUSTOM,
    SWIPE_SNAP_MS,
    SWIPE_SWITCH_FRACTION,
    SWIPE_SWITCH_SPEED,
    TEXT_WINDOW_TITLE,
)


def fmt(value: float) -> str:
    """12.0 -> '12', 3.456 -> '3.5', 0.04 -> '0.04', 0 -> '0'."""
    if value == 0:
        return "0"
    if value >= 100:
        return f"{value:.0f}"
    if value >= 10:
        return f"{value:.0f}" if abs(value - round(value)) < 0.05 else f"{value:.1f}"
    return f"{value:.1f}" if value >= 1 else f"{value:.2f}"


def reference_label(nutrient: dict, reference: float | None) -> str:
    """Le repère d'un nutriment en clair : « 15 mg », « 5 g max » ou « sans repère »."""
    if nutrient["goal"] is None or reference is None:
        return "sans repère"
    text = f"{fmt(reference)} {nutrient['unit']}"
    return f"{text} max" if nutrient["goal"] == GOAL_MAX else text


def group_icon(group: dict) -> ft.IconData:
    """Icône d'un groupe de nutriments ([groups] de config.toml) ; icône générique si le nom est inconnu."""
    return getattr(ft.Icons, group["icon"], ft.Icons.CATEGORY_OUTLINED)


def icon_badge(icon: ft.IconData, size: int = 40) -> ft.Control:
    """Icône dans une pastille ronde aux couleurs du thème (en-tête d'une carte)."""
    return ft.Container(
        ft.Icon(icon, size=size // 2, color=COLOR_ACCENT),
        width=size,
        height=size,
        border_radius=size // 2,
        bgcolor=COLOR_BADGE,
        alignment=ft.Alignment.CENTER,
    )


def plural(count: int, word: str) -> str:
    """plural(1, "repas") -> « 1 repas », plural(3, "ingrédient") -> « 3 ingrédients »,
    plural(2, "recette végétarienne") -> « 2 recettes végétariennes » (chaque mot)."""
    if count == 1:
        return f"{count} {word}"
    return f"{count} " + " ".join(w if w.endswith(("s", "x")) else w + "s" for w in word.split())


def suggestion_tile(ctx: AppContext, name: str, on_pick) -> ft.ListTile:
    """Une suggestion ; en orange si l'aliment ne vient pas de la base officielle, avec « recette »
    pour une recette du catalogue. `on_pick(nom)` peut être une fonction normale ou `async`."""
    food = ctx.foods.get(normalize(name), {})
    custom = bool(food.get("custom"))
    label = f"{name} · perso" if custom else f"{name} · recette" if food.get("catalog") else name

    async def click(e) -> None:
        result = on_pick(name)
        if inspect.isawaitable(result):
            await result

    return ft.ListTile(
        title=ft.Text(
            label,
            color=COLOR_CUSTOM if custom else None,
            weight=ft.FontWeight.W_600 if custom else None,
        ),
        dense=True,
        on_click=click,
    )


def make_grams_input(ctx: AppContext, on_submit, **kwargs) -> ft.TextField:
    """Champ « Grammes » ; efface son erreur dès que l'utilisateur retape quelque chose."""
    field = ft.TextField(label="Grammes", keyboard_type=ft.KeyboardType.NUMBER, **kwargs)

    def on_change(e):
        if field.error:
            field.error = None
            ctx.page.update()

    field.on_change = on_change
    field.on_submit = on_submit
    return field


def validate(ctx: AppContext, food_input: ft.TextField, grams_input: ft.TextField):
    """Retourne (aliment, grammes) ou None en affichant les erreurs sous les champs."""
    food = find_food(food_input.value or "", ctx.foods)
    grams = parse_grams(grams_input.value or "")
    if food is None:
        food_input.error = "Choisis un aliment dans la liste"
    if grams is None:
        grams_input.error = "Invalide"
    if food is None or grams is None:
        ctx.page.update()
        return None
    return food, grams


def _fmt_grams(value: float) -> str:
    """150.0 -> '150', 7.5 -> '7,5', 12.345 -> '12' (affichage : virgule française, pas de faux détail)."""
    rounded = round(value) if value >= 10 else round(value, 1)
    return f"{rounded:g}".replace(".", ",")


class QuantityInput:
    """Saisie d'une quantité dans une unité familière propre à l'aliment ou en grammes, dans UNE
    seule barre : on tape le nombre dans le champ, et l'unité est affichée à droite du champ,
    avec une flèche qui déroule la liste des unités — voir nutrition.units_for_food /
    nutrition.default_unit_for / nutrition.add_food_unit.

    L'unité présélectionnée pour un aliment est la dernière utilisée pour lui, sinon son unité
    par défaut, sinon les grammes (nutrition.preferred_unit) ; `unit_label` donne l'unité choisie
    au moment de l'ajout, pour la retenir (AppContext.remember_unit).

    La liste propose toujours « Grammes », suivi des unités connues pour l'aliment actuellement
    saisi, chacune avec son équivalent (« fruit (≈ 75 g) ») : son unité par défaut
    (config/unites_par_defaut.csv) et celles que l'utilisateur a lui-même ajoutées. La dernière
    option, « + Nouvelle unité », ouvre une fenêtre pour en définir une (ce qui redéfinit aussi,
    pour cet aliment, le poids d'une unité par défaut du même nom) ; elle n'apparaît qu'une fois
    l'aliment reconnu. Sous le champ, une ligne rappelle l'équivalence utilisée (« 1 tranche ≈
    30 g », puis « 2 × 30 g = 60 g » dès qu'un nombre est tapé). Rechargé via `set_food()` à
    chaque fois que l'aliment choisi change (voir ui/home.py, `on_food_changed`).

    Usage : crée l'instance, place `quantity.control` dans la page, appelle `set_food(nom)`
    quand l'aliment change, `resolve()` pour obtenir les grammes au moment de valider, `reset()`
    après un ajout réussi. Entrée dans le champ déclenche `on_submit`.
    """

    GRAMS = GRAMS_UNIT

    def __init__(self, ctx: AppContext, on_submit=None, **count_field_kwargs):
        self.ctx = ctx
        self._food_name = ""
        self._units: list[dict] = []
        self._value = self.GRAMS  # unité choisie : GRAMS ou le label d'une unité de self._units

        self._unit_text = ft.Text(self.GRAMS)
        self.unit_menu = ft.PopupMenuButton(
            content=ft.Container(
                ft.Row([self._unit_text, ft.Icon(ft.Icons.ARROW_DROP_DOWN)], tight=True, spacing=0),
                padding=ft.Padding.only(left=8, right=8),
            ),
            items=[],
            menu_position=ft.PopupMenuPosition.UNDER,
            tooltip="Choisir l'unité",
        )
        self.count_field = ft.TextField(
            label="Quantité",
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=on_submit,
            helper_max_lines=2,
            suffix_icon=self.unit_menu,
            **count_field_kwargs,
        )
        self.count_field.on_change = self._on_count_change
        self.control = self.count_field
        self._rebuild_menu()

    # --- état affiché ------------------------------------------------------------------------
    def _current_unit(self) -> dict | None:
        return next((u for u in self._units if u["label"] == self._value), None)

    def _update_display(self) -> None:
        """Unité affichée dans la barre + ligne d'aide (équivalence en grammes de l'unité choisie)."""
        unit = self._current_unit()
        self._unit_text.value = unit["label"] if unit else self.GRAMS
        if unit is None:
            self.count_field.helper = None
            return
        count = parse_grams(self.count_field.value or "")
        if count is None:
            self.count_field.helper = f"1 {unit['label']} ≈ {_fmt_grams(unit['grams'])} g"
        else:
            total = count * unit["grams"]
            self.count_field.helper = f"{_fmt_grams(count)} × {_fmt_grams(unit['grams'])} g = {_fmt_grams(total)} g"

    def _rebuild_menu(self) -> None:
        items = [ft.PopupMenuItem(content="Grammes", on_click=lambda e: self._select(self.GRAMS))]
        items += [
            ft.PopupMenuItem(
                content=f"{u['label']} (≈ {_fmt_grams(u['grams'])} g)",
                on_click=lambda e, label=u["label"]: self._select(label),
            )
            for u in self._units
        ]
        if find_food(self._food_name, self.ctx.foods) is not None:
            items.append(ft.PopupMenuItem(content="+ Nouvelle unité", on_click=lambda e: self._open_new_unit_dialog()))
        self.unit_menu.items = items
        if self._value != self.GRAMS and self._current_unit() is None:
            self._value = self.GRAMS  # unité inconnue pour ce nouvel aliment : retour aux grammes
        self._update_display()

    # --- événements -----------------------------------------------------------------------------
    def _on_count_change(self, e=None):
        changed = bool(self.count_field.error)
        self.count_field.error = None
        if self._value != self.GRAMS:
            self._update_display()
            changed = True
        if changed:
            self.ctx.page.update()

    def _select(self, label: str) -> None:
        self._value = label
        self._update_display()
        self.ctx.page.update()

    # --- API --------------------------------------------------------------------------------------
    def set_food(self, food_name: str) -> None:
        """À appeler quand l'aliment saisi change : recharge les unités connues pour ce nouvel
        aliment et présélectionne la dernière utilisée (sinon son unité par défaut)."""
        self._food_name = food_name or ""
        self._units = self.ctx.units_for(self._food_name) if self._food_name else []
        self._value = self.ctx.preferred_unit_for(self._food_name, self._units)
        self._rebuild_menu()
        self.ctx.page.update()

    @property
    def unit_label(self) -> str:
        """Unité actuellement choisie : GRAMS ou le label d'une unité familière."""
        return self._value

    def is_empty(self) -> bool:
        return not (self.count_field.value or "").strip()

    async def focus(self) -> None:
        await self.count_field.focus()

    def resolve(self) -> float | None:
        """Grammes correspondant à la saisie, ou None en affichant l'erreur sous le champ
        (comme `validate()`, ne rafraîchit pas la page elle-même : à l'appelant de le faire)."""
        count = parse_grams(self.count_field.value or "")
        if count is None:
            self.count_field.error = "Invalide"
            return None
        unit = self._current_unit()
        return count * unit["grams"] if unit else count

    def reset(self) -> None:
        """Vide la saisie après un ajout réussi (l'unité est de nouveau présélectionnée au prochain
        `set_food`)."""
        self.count_field.value = ""
        self.count_field.error = None
        self._value = self.GRAMS
        self._update_display()

    def _open_new_unit_dialog(self) -> None:
        page = self.ctx.page
        label_field = ft.TextField(label="Nom de l'unité", hint_text="ex : fruit, verre, cuillère", width=260)
        grams_field = ft.TextField(
            label="Équivaut à combien de grammes ?", keyboard_type=ft.KeyboardType.NUMBER, width=260
        )

        def clear(field: ft.TextField):
            if field.error:
                field.error = None
                page.update()

        label_field.on_change = lambda e: clear(label_field)
        grams_field.on_change = lambda e: clear(grams_field)

        def save(e=None):
            grams = parse_grams(grams_field.value or "")
            if grams is None:
                grams_field.error = "Invalide"
                page.update()
                return
            try:
                unit = self.ctx.add_food_unit(self._food_name, label_field.value or "", grams)
            except ValueError as err:
                label_field.error = str(err)
                page.update()
                return
            close()
            self._units = self.ctx.units_for(self._food_name)
            self._value = unit["label"]  # sélectionne la nouvelle unité
            self._rebuild_menu()
            page.update()
            page.run_task(self.focus)  # reste plus qu'à taper la quantité

        # Une fenêtre show_popup (et non un ft.AlertDialog) : la barre « Quantité » peut se trouver
        # dans la recherche d'aliment (ui/food_search.py), et une boîte de dialogue resterait derrière.
        grams_field.on_submit = save
        close = show_popup(
            self.ctx,
            ft.Column(
                [
                    ft.Text("Nouvelle unité", size=TEXT_WINDOW_TITLE, weight=ft.FontWeight.BOLD),
                    label_field,
                    grams_field,
                    ft.Row(
                        [
                            ft.TextButton("Annuler", on_click=lambda e: close()),
                            ft.FilledButton("Ajouter", on_click=save),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
        )


def validate_with_quantity(ctx: AppContext, food_input: ft.TextField, quantity: QuantityInput):
    """Comme `validate()`, mais la quantité vient d'un `QuantityInput` (grammes ou unité
    familière) plutôt que d'un champ grammes brut. Retourne (aliment, grammes) ou None."""
    food = find_food(food_input.value or "", ctx.foods)
    grams = quantity.resolve()
    if food is None:
        food_input.error = "Choisis un aliment dans la liste"
    if food is None or grams is None:
        ctx.page.update()
        return None
    return food, grams


def mouse_draggable(pages: ft.PageView) -> ft.Control:
    """Permet aussi de faire glisser un ft.PageView à la souris (ordinateur, navigateur), comme au
    doigt : les pages suivent le pointeur, puis se calent sur une page entière au relâchement.

    Au doigt et au pavé tactile, le PageView défile déjà tout seul (défilement natif) : ce
    détecteur n'écoute que la souris, il ne gêne donc ni ces gestes ni les touchers simples."""
    # "start" : la page au début du geste. On calcule la position à partir d'elle, et non de
    # pages.selected_index, qui change pendant le geste dès qu'on passe la moitié d'une page.
    state = {"width": 0.0, "drag": 0.0, "start": 0}

    def on_size_change(e) -> None:
        state["width"] = e.width

    def on_start(e) -> None:
        state["drag"] = 0.0
        state["start"] = pages.selected_index

    async def on_update(e) -> None:
        state["drag"] += e.primary_delta or 0.0
        last = (len(pages.controls) - 1) * state["width"]
        await pages.jump_to(max(0.0, min(state["start"] * state["width"] - state["drag"], last)))

    async def on_end(e) -> None:
        drag, speed, width = state["drag"], e.primary_velocity or 0.0, state["width"] or 1
        index = state["start"]
        if drag > width * SWIPE_SWITCH_FRACTION or speed > SWIPE_SWITCH_SPEED:
            index -= 1  # glissé vers la droite : page précédente
        elif drag < -width * SWIPE_SWITCH_FRACTION or speed < -SWIPE_SWITCH_SPEED:
            index += 1
        index = max(0, min(index, len(pages.controls) - 1))
        await pages.go_to_page(index, animation_duration=SWIPE_SNAP_MS, animation_curve=ft.AnimationCurve.EASE_OUT)

    return ft.GestureDetector(
        content=pages,
        allowed_devices=[ft.PointerDeviceType.MOUSE],
        drag_interval=16,
        on_horizontal_drag_start=on_start,
        on_horizontal_drag_update=on_update,
        on_horizontal_drag_end=on_end,
        on_size_change=on_size_change,
    )
