"""Réglages de l'interface, lus depuis config/ : config.toml (couleurs, durées, limites) et
tailles.toml (toutes les tailles : textes, cercles, listes, marges).

Règle du projet : tout ce qu'on peut vouloir régler sans toucher au code est dans config/,
validé au démarrage par config.py, et les écrans le lisent ici (couleurs, textes communs) ou
dans leur section de SIZES (ex. `SIZES["foods_list"]` dans ui/foods.py). Aucune taille n'est
écrite en dur dans un écran : pour en changer une, c'est config/tailles.toml.
"""

import flet as ft

from config import load_sizes
from nutrition import CONFIG, STATUS_DONE, STATUS_INFO, STATUS_OVER, STATUS_TODO, STATUS_WITHIN

SIZES = load_sizes()  # config/tailles.toml : {section: {clé: taille}}

# Tailles de texte communes ([text] de tailles.toml) : à utiliser plutôt qu'un nombre en dur.
TEXT_TINY = SIZES["text"]["tiny"]  # en-têtes de colonnes
TEXT_SMALL = SIZES["text"]["small"]  # lignes d'aide, sous-titres
TEXT_BODY = SIZES["text"]["body"]
TEXT_EMPHASIS = SIZES["text"]["emphasis"]
TEXT_SUBTITLE = SIZES["text"]["subtitle"]
TEXT_HEADING = SIZES["text"]["heading"]  # titre de section
TEXT_LARGE = SIZES["text"]["large"]
TEXT_WINDOW_TITLE = SIZES["text"]["window_title"]  # titre d'une fenêtre
TEXT_PAGE_TITLE = SIZES["text"]["page_title"]  # titre d'un sous-écran
TEXT_SCREEN_TITLE = SIZES["text"]["screen_title"]  # titre d'un onglet
ICONS = SIZES["icons"]  # tailles d'icônes ([icons])

COLOR_LOW = CONFIG["display"]["color_low"]  # apport bas (sous LOW_THRESHOLD)
COLOR_TODO = CONFIG["display"]["color_todo"]  # apport en cours, pas encore atteint
COLOR_DONE = CONFIG["display"]["color_done"]  # apport recommandé atteint
COLOR_CUSTOM = CONFIG["display"]["color_custom_food"]  # aliments hors base officielle
COLOR_LIMIT = CONFIG["display"]["color_limit"]  # nutriment à limiter, maximum pas dépassé
COLOR_INFO = CONFIG["display"]["color_info"]  # nutriment sans repère
LOW_THRESHOLD = CONFIG["display"]["low_threshold"] / 100  # en fraction de l'apport recommandé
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
