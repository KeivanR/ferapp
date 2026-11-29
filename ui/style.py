"""Réglages de l'interface, lus depuis config/ : couleurs.toml (toutes les couleurs),
tailles.toml (toutes les tailles : textes, cercles, listes, marges) et config.toml (durées,
seuils, limites).

Règle du projet : tout ce qu'on peut vouloir régler sans toucher au code est dans config/,
validé au démarrage par config.py, et les écrans le lisent ici (couleurs, textes communs) ou
dans leur section de SIZES (ex. `SIZES["foods_list"]` dans ui/foods.py). Aucune couleur ni
aucune taille n'est écrite en dur dans un écran.
"""

import flet as ft

from config import ConfigError, load_colors, load_sizes
from diet import VegetarianRules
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

# Filtre « Végétarien » des onglets Aliments et Recettes ([vegetarian] de config.toml, voir diet.py)
VEGETARIAN_RULES = VegetarianRules.from_lists(
    CONFIG["vegetarian"]["non_vegetarian_words"], CONFIG["vegetarian"]["exceptions"]
)
LOW_THRESHOLD = CONFIG["display"]["low_threshold"] / 100  # en fraction de l'apport recommandé


def theme_color(value: str) -> str:
    """Couleur de couleurs.toml telle que Flet l'attend : « #RRGGBB » / « #AARRGGBB » tel quel,
    ou une couleur du thème (« primary » -> ft.Colors.PRIMARY, qui suit [theme] seed)."""
    if value.startswith("#"):
        return value
    color = getattr(ft.Colors, value.upper(), None)
    if color is None:
        raise ConfigError(f"couleurs.toml : « {value} » n'est pas une couleur du thème Flet (ex. « primary »)")
    return color


# Toutes les couleurs : config/couleurs.toml.
COLORS = load_colors(min_chart_colors=CONFIG["app"]["compare_max_foods"])
_C = {s: {k: theme_color(v) for k, v in COLORS[s].items() if isinstance(v, str)} for s in COLORS if s != "theme"}
THEME_SEED = COLORS["theme"]["seed"] or None  # None = thème par défaut de Flet
# État d'un apport ([status])
COLOR_TODO = _C["status"]["todo"]  # apport en cours, pas encore atteint
COLOR_DONE = _C["status"]["done"]  # apport recommandé atteint
COLOR_LOW = _C["status"]["low"]  # apport bas (sous LOW_THRESHOLD), maximum dépassé
COLOR_LIMIT = _C["status"]["limit"]  # nutriment à limiter, maximum pas dépassé
COLOR_INFO = _C["status"]["info"]  # nutriment sans repère
# Aliments ([foods]) et graphiques ([charts])
COLOR_CUSTOM = _C["foods"]["custom"]  # aliments et recettes perso
COLOR_VEGETARIAN = _C["foods"]["vegetarian"]  # filtre « Végétarien »
CHART_COLORS: list[str] = COLORS["charts"]["foods"]  # une par aliment (détail d'un cercle, Comparer)
CHART_COLOR_OTHER = _C["charts"]["other"]  # regroupement « Autres aliments »
COLOR_REFERENCE_LINE = _C["charts"]["reference_line"]  # trait « 100 % » de l'écran Comparer
# Textes ([text])
COLOR_MUTED = _C["text"]["muted"]  # texte secondaire
COLOR_HINT = _C["text"]["hint"]  # messages discrets
COLOR_FAINT = _C["text"]["faint"]  # valeur absente, élément inactif
COLOR_ERROR = _C["text"]["error"]
COLOR_POSITIVE = _C["text"]["positive"]
COLOR_ON_STATUS = _C["text"]["on_status"]  # sur une case colorée
COLOR_ON_LIGHT = _C["text"]["on_light"]  # sur une case pâle
COLOR_ACCENT = _C["text"]["accent"]  # logos, jour courant, case cochée
# Fonds ([surfaces])
COLOR_CARD = _C["surfaces"]["card"]
COLOR_BADGE = _C["surfaces"]["badge"]
COLOR_TRACK = _C["surfaces"]["track"]  # rail des cercles et des barres
COLOR_BACKDROP = _C["surfaces"]["backdrop"]  # voile derrière une fenêtre
COLOR_SHADOW = _C["surfaces"]["shadow"]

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
CARD_SHADOW = ft.BoxShadow(blur_radius=10, color=COLOR_SHADOW, offset=ft.Offset(0, 2))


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
