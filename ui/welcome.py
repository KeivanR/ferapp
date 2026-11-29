"""Écran de bienvenue : premier lancement, aucun profil enregistré. Invite à créer son
profil avant de proposer quoi que ce soit d'autre (voir show_splash, qui l'affiche
uniquement quand `ctx.state["profile"]` est vide).
"""

from __future__ import annotations

import flet as ft

from nutrition import CONFIG

from .context import AppContext
from .layout import show_screen
from .style import COLOR_ACCENT, COLOR_MUTED, ICONS, TEXT_WINDOW_TITLE


def show_welcome(ctx: AppContext) -> None:
    show_screen(
        ctx,
        ft.Column(
            [
                ft.Icon(ft.Icons.EGG_ALT_OUTLINED, size=ICONS["welcome_logo"], color=COLOR_ACCENT),
                ft.Text(f"Bienvenue sur {CONFIG['app']['title']}", size=TEXT_WINDOW_TITLE, weight=ft.FontWeight.BOLD),
                ft.Text(
                    "Commence par renseigner ton profil (âge, sexe, nutriments à suivre) : "
                    "l'app calculera tes apports recommandés à partir de ce que tu manges.",
                    color=COLOR_MUTED,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=20),
                ft.FilledButton(
                    "Remplir mon profil",
                    icon=ft.Icons.ARROW_FORWARD,
                    on_click=lambda e: ctx.router.show_profile_edit(),
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
        ),
        centered=True,
    )
