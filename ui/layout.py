"""Mise en page commune à tous les écrans : show_screen() remplace le contenu de la page,
show_popup() affiche une carte par-dessus, sur un fond flouté, et card() encadre un bloc.

Chaque écran construit son contenu puis appelle show_screen(ctx, contenu, ...) au lieu de
manipuler la page lui-même. Ainsi, la barre du haut, la barre de navigation du bas et les
marges sont gérées au même endroit : un écran sans onglet (profil, ajout d'un aliment...)
retire automatiquement la barre du bas laissée par l'écran précédent.
"""

from __future__ import annotations

import asyncio
from typing import Callable

import flet as ft

from .context import AppContext
from .navigation import navigation_bar
from .style import CARD_SHADOW, SIZES, TEXT_SCREEN_TITLE

# Marges et fenêtres : config/tailles.toml, section [screen].
_SCREEN = SIZES["screen"]
PADDING = ft.Padding.only(  # marges d'un écran normal
    left=_SCREEN["padding_sides"],
    right=_SCREEN["padding_sides"],
    top=_SCREEN["padding_top"],
    bottom=_SCREEN["padding_bottom"],
)
CENTERED_PADDING = _SCREEN["centered_padding"]  # marges d'un écran centré (démarrage, bienvenue)
POPUP_BLUR = _SCREEN["popup_blur"]  # intensité du flou derrière une fenêtre show_popup
POPUP_WIDTH = _SCREEN["popup_width"]  # fenêtre au centre de l'écran
POPUP_ANIMATION_MS = 250
POPUP_TOP_START_SCALE = 0.96  # une carte collée en haut grandit à peine : elle « se pose »
POPUP_GROW_DELAY = 0.03  # s, laisse la carte s'afficher petite avant de l'agrandir
POPUP_TAG = "popup"  # marque les fenêtres show_popup dans page.overlay, pour les retrouver


def show_screen(
    ctx: AppContext,
    content: ft.Control,
    *,
    appbar: ft.AppBar | None = None,
    tab: str | None = None,
    centered: bool = False,
    fab: ft.FloatingActionButton | None = None,
) -> None:
    """Affiche `content` comme nouvel écran.

    appbar   : barre du haut (None = aucune) ;
    tab      : clé de l'onglet (ui/navigation.TABS) si l'écran fait partie de la barre du bas,
               None pour un écran hors onglets (la barre du bas est alors masquée) ;
    centered : contenu centré dans toute la hauteur (écrans de démarrage et de bienvenue) ;
    fab      : bouton flottant en bas à droite (ex. « Comparer »), None = aucun. L'écran peut le
               changer ensuite avec set_fab().
    """
    page = ctx.page
    close_popups(ctx)  # une fenêtre show_popup ne survit pas à un changement d'écran
    page.appbar = appbar
    page.navigation_bar = navigation_bar(ctx, tab) if tab else None
    page.floating_action_button = fab
    page.clean()
    if centered:
        body = ft.Container(content, expand=True, alignment=ft.Alignment.CENTER, padding=CENTERED_PADDING)
    else:
        body = ft.Container(content, padding=PADDING)
    page.add(ft.SafeArea(body, expand=centered))


def set_fab(ctx: AppContext, fab: ft.FloatingActionButton | None) -> None:
    """Remplace le bouton flottant de l'écran en cours (sans rafraîchir la page)."""
    ctx.page.floating_action_button = fab


def screen_title(
    title: str, subtitle: str | ft.Control | None = None, trailing: ft.Control | None = None
) -> ft.Control:
    """En-tête des écrans à onglet : grand titre, sous-titre gris facultatif, et un bouton
    facultatif aligné à droite (ex. accès au profil). `subtitle` peut être un ft.Text que l'écran
    modifie ensuite lui-même (ex. la semaine affichée)."""
    texts: list[ft.Control] = [ft.Text(title, size=TEXT_SCREEN_TITLE, weight=ft.FontWeight.BOLD)]
    if isinstance(subtitle, ft.Control):
        texts.append(subtitle)
    elif subtitle:
        texts.append(ft.Text(subtitle, color=ft.Colors.GREY_700))
    return ft.Row(
        [ft.Column(texts, spacing=0, expand=True), *([trailing] if trailing else [])],
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def card(content: ft.Control, padding: int = 16) -> ft.Control:
    """Carte blanche aux coins arrondis, pour regrouper un bloc d'informations sur le fond de la page."""
    return ft.Container(content, padding=padding, border_radius=16, bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST)


def show_popup(
    ctx: AppContext, content: ft.Control, *, width: int | None = POPUP_WIDTH, top: bool = False
) -> Callable[[], None]:
    """Affiche `content` dans une carte par-dessus la page floutée (barres du haut et du bas
    comprises). Toucher en dehors de la carte la ferme. Retourne la fonction qui la ferme (pour
    un bouton « Fermer » dans `content`).

    Par défaut, la carte apparaît au centre de l'écran en s'agrandissant. Avec `top=True`, elle
    est collée en haut de l'écran, sur toute la largeur : c'est la place d'une recherche, dont les
    suggestions doivent rester visibles au-dessus du clavier du téléphone (voir ui/food_search.py).

    La barre du bas et le bouton flottant sont masqués pendant ce temps : page.overlay ne les
    recouvre pas, ils resteraient nets et cliquables par-dessus le flou."""
    page = ctx.page
    curve = ft.AnimationCurve.EASE_OUT if top else ft.AnimationCurve.EASE_OUT_BACK
    card = ft.Container(
        content,
        width=None if top else width,
        padding=12 if top else 20,
        border_radius=24,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        shadow=CARD_SHADOW,
        scale=POPUP_TOP_START_SCALE if top else 0.5,
        animate_scale=ft.Animation(POPUP_ANIMATION_MS, curve),
        on_click=lambda e: None,  # un toucher DANS la carte ne doit pas la fermer
    )
    if top:
        # Sous la barre d'état du téléphone ; et si la carte dépasse en hauteur (petit écran, clavier
        # ouvert), elle défile, au lieu d'être coupée.
        placed: ft.Control = ft.Column(
            [ft.SafeArea(card)], scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
        )
    else:
        placed = card
    backdrop = ft.Container(
        placed,
        left=0,
        top=0,
        right=0,
        bottom=0,
        padding=ft.Padding.only(left=12, right=12, top=12) if top else 16,
        alignment=ft.Alignment.TOP_CENTER if top else ft.Alignment.CENTER,
        blur=ft.Blur(POPUP_BLUR, POPUP_BLUR),  # floute tout ce qui est derrière
        bgcolor=ft.Colors.with_opacity(0.2, ft.Colors.BLACK),
        opacity=0,
        animate_opacity=POPUP_ANIMATION_MS,
        on_click=lambda e: close(),
        data=POPUP_TAG,
    )

    def close() -> None:
        """Ferme CETTE fenêtre seulement : une recherche ouverte depuis une autre fenêtre (ex.
        « Modifier l'entrée ») laisse la première en place quand elle se ferme."""
        if backdrop in page.overlay:
            page.overlay.remove(backdrop)
            if not any(c.data == POPUP_TAG for c in page.overlay):
                set_bars_visible(page, True)
            page.update()

    set_bars_visible(page, False)
    page.overlay.append(backdrop)
    page.update()

    async def grow() -> None:
        # Une fois la petite carte affichée, on lui donne sa taille normale : Flet anime le passage.
        await asyncio.sleep(POPUP_GROW_DELAY)
        card.scale = 1
        backdrop.opacity = 1
        page.update()

    page.run_task(grow)
    return close


def close_popups(ctx: AppContext) -> None:
    """Ferme les fenêtres show_popup ouvertes et réaffiche la barre du bas (sans rafraîchir la page)."""
    page = ctx.page
    page.overlay[:] = [c for c in page.overlay if c.data != POPUP_TAG]
    set_bars_visible(page, True)


def set_bars_visible(page: ft.Page, visible: bool) -> None:
    """Barre du bas et bouton flottant : page.overlay ne les recouvre pas, on les masque donc
    pendant qu'une fenêtre show_popup est ouverte."""
    for bar in (page.navigation_bar, page.floating_action_button):
        if bar:
            bar.visible = visible
