"""Réglages de l'interface, lus depuis config/config.toml (sections [display] et [app]).

Regroupés ici pour que tous les écrans utilisent les mêmes valeurs. Règle du projet : tout ce
qu'on peut vouloir régler sans toucher au code (couleurs, tailles, durées, seuils, limites) est
dans config.toml, validé au démarrage par config.py, et les écrans le lisent ici. Seules les
cotes de mise en page propres à un écran (hauteur d'une ligne, marge...) restent dans son fichier.
"""

import flet as ft

from nutrition import CONFIG, STATUS_DONE, STATUS_INFO, STATUS_OVER, STATUS_TODO, STATUS_WITHIN

COLOR_LOW = CONFIG["display"]["color_low"]  # apport bas (sous LOW_THRESHOLD)
COLOR_TODO = CONFIG["display"]["color_todo"]  # apport en cours, pas encore atteint
COLOR_DONE = CONFIG["display"]["color_done"]  # apport recommandé atteint
COLOR_CUSTOM = CONFIG["display"]["color_custom_food"]  # aliments hors base officielle
COLOR_LIMIT = CONFIG["display"]["color_limit"]  # nutriment à limiter, maximum pas dépassé
COLOR_INFO = CONFIG["display"]["color_info"]  # nutriment sans repère
LOW_THRESHOLD = CONFIG["display"]["low_threshold"] / 100  # en fraction de l'apport recommandé
RING_SIZE = CONFIG["display"]["ring_size"]  # beaucoup de nutriments suivis
RING_SIZE_MAX = CONFIG["display"]["ring_size_max"]  # un seul nutriment suivi
RING_STROKE = CONFIG["display"]["ring_stroke_width"]
RING_ROWS_MAX = CONFIG["display"]["ring_rows_max"]  # au-delà, bande qui défile horizontalement
CHART_COLORS: list[str] = CONFIG["display"]["chart_colors"]  # une par aliment dans le détail d'un cercle
CHART_COLOR_OTHER = CONFIG["display"]["chart_color_other"]  # regroupement « Autres aliments »

# Glissement du calendrier de l'onglet Semaine
SWIPE_SWITCH_FRACTION = CONFIG["display"]["swipe_switch_fraction"]  # part de la largeur pour changer de page
SWIPE_SWITCH_SPEED = CONFIG["display"]["swipe_switch_speed"]  # px/s : un geste rapide suffit
SWIPE_SNAP_MS = CONFIG["display"]["swipe_snap_ms"]  # calage sur une page entière au relâchement
WEEK_ARROW_MS = CONFIG["display"]["week_arrow_ms"]  # glissement déclenché par les flèches

# Limites ([app])
HISTORY_YEARS = CONFIG["app"]["history_years"]  # le calendrier de l'accueil remonte jusque-là
WEEKS_MIN = CONFIG["app"]["weeks_min"]  # semaines consultables au minimum (onglet Semaine)
LIST_PAGE_SIZE = CONFIG["app"]["list_page_size"]  # onglets Aliments et Recettes : lignes avant « Voir plus »
FOODS_TAB = CONFIG["foods_tab"]["mode"]  # onglet Aliments : "familles", "courants", "moyens" ou "tous"
FAMILY_PREFIXES = CONFIG["foods_tab"]["family_prefixes"]  # mode "familles" : voir foods_tab.py
COMPARE_MAX_FOODS = CONFIG["app"]["compare_max_foods"]  # aliments comparés en même temps
COMPARE_SUGGESTIONS = CONFIG["app"]["compare_suggestions"]  # raccourcis « souvent notés »
COMPARE_SCALE_MAX = CONFIG["display"]["compare_scale_max"] / 100  # bout de l'axe au maximum (1.0 = 100 %)

# Ombre légère des cartes (fenêtre de détail d'un cercle)
CARD_SHADOW = ft.BoxShadow(blur_radius=10, color=ft.Colors.with_opacity(0.08, ft.Colors.BLACK), offset=ft.Offset(0, 2))


STATUS_COLORS = {
    STATUS_TODO: COLOR_TODO,
    STATUS_DONE: COLOR_DONE,
    STATUS_WITHIN: COLOR_LIMIT,
    STATUS_OVER: COLOR_LOW,
    STATUS_INFO: COLOR_INFO,
}


def status_color(status: str, ratio: float | None = None, flag_low: bool = False) -> str:
    """Couleur d'un apport selon sa situation (nutrition.intake_status). Avec `flag_low`, un apport
    à atteindre encore sous LOW_THRESHOLD prend la couleur « bas » (onglet Semaine)."""
    if flag_low and status == STATUS_TODO and ratio is not None and ratio < LOW_THRESHOLD:
        return COLOR_LOW
    return STATUS_COLORS[status]
