"""Chargement et validation des fichiers de config/ (édités à la main) :

- config/config.toml : références, nutriments, réglages d'affichage (load_config) ;
- config/unites_par_defaut.csv : l'unité familière par défaut de chaque aliment Ciqual
  (load_default_units) ;
- config/ressources.toml : liens utiles et FAQ de l'onglet « Ressources » (load_resources) ;
- config/recettes.toml : le catalogue de recettes de l'onglet « Recettes » (load_recipe_catalog) ;
- config/aliments_courants.csv : les aliments listés par l'onglet « Aliments » (load_common_foods) ;
- config/tailles.toml : toutes les tailles de l'interface, textes compris (load_sizes) ;
- config/couleurs.toml : toutes les couleurs de l'interface (load_colors).

On vérifie tout au chargement et on lève une ConfigError qui dit exactement où est le
problème, plutôt que d'afficher plus tard de faux chiffres.

Autre config.toml possible : variable d'environnement NUTRI_CONFIG (ou argument `path`).
"""

from __future__ import annotations

import csv
import os
import re
import tomllib
from pathlib import Path

CONFIG_DIR = Path(__file__).parent / "config"
DEFAULT_PATH = CONFIG_DIR / "config.toml"
DEFAULT_UNITS_PATH = CONFIG_DIR / "unites_par_defaut.csv"
DEFAULT_RESOURCES_PATH = CONFIG_DIR / "ressources.toml"
DEFAULT_RECIPES_PATH = CONFIG_DIR / "recettes.toml"
DEFAULT_COMMON_FOODS_PATH = CONFIG_DIR / "aliments_courants.csv"
DEFAULT_SIZES_PATH = CONFIG_DIR / "tailles.toml"
DEFAULT_COLORS_PATH = CONFIG_DIR / "couleurs.toml"

# Clés autorisées dans [nutrients.<clé>.reference]
BAND_KEYS = ("homme", "femme", "femme_regles", "femme_regles_abondantes")  # tranches d'âge [[âge_max, valeur], ...]
SCALAR_KEYS = ("grossesse", "allaitement")  # valeur unique
REQUIRED_BANDS = ("homme", "femme")
# Sens du repère d'un nutriment : un apport à atteindre (défaut) ou un maximum à ne pas dépasser.
# Un nutriment sans bloc « reference » n'a pas de repère : goal vaut alors None.
GOAL_MIN, GOAL_MAX = "min", "max"
# Aliments listés par l'onglet Aliments ([foods_tab] mode, voir foods_tab.py) : un par famille
# d'aliments, ceux de config/aliments_courants.csv, les « (aliment moyen) » Ciqual, ou toute la table.
FOODS_TAB_FAMILIES, FOODS_TAB_COMMON, FOODS_TAB_AVERAGE, FOODS_TAB_ALL = "familles", "courants", "moyens", "tous"
FOODS_TAB_CHOICES = (FOODS_TAB_FAMILIES, FOODS_TAB_COMMON, FOODS_TAB_AVERAGE, FOODS_TAB_ALL)
GROUP_DEFAULTS = {"description": "", "icon": "CATEGORY_OUTLINED"}

APP_DEFAULTS = {
    "title": "Upupup",
    "tagline": "Repère les carences dans ton alimentation.",
    "foods_file": "foods.csv",
    "suggestions_max": 8,
    "splash_seconds": 1.2,
    "history_years": 5,  # le calendrier de l'accueil remonte jusque-là
    "weeks_min": 4,  # semaines consultables au minimum dans l'onglet Semaine
    "list_page_size": 50,  # onglets Aliments et Recettes : lignes affichées avant « Voir plus »
    "compare_max_foods": 4,  # aliments comparés en même temps (écran Comparer)
    "compare_suggestions": 6,  # raccourcis « souvent notés » de l'écran Comparer
}
PROFILE_DEFAULTS = {
    "default_age": 30,
    "age_min": 1,
    "age_max": 120,
    "menstruation_age_range": [12, 50],
    "default_groups": [],  # groupes de nutriments suivis par un nouveau profil ([] = tous)
}
DISPLAY_DEFAULTS = {
    "low_threshold": 50,  # en %, sous ce taux l'apport est affiché comme bas (couleurs.toml, [status] low)
    # Glissement du calendrier de l'onglet Semaine (voir ui/widgets.mouse_draggable, ui/week.py)
    "swipe_switch_fraction": 0.25,
    "swipe_switch_speed": 400,
    "swipe_snap_ms": 250,
    "week_arrow_ms": 350,
    "compare_scale_max": 100,  # en %, bout de l'axe au maximum (écran Comparer)
}
FOODS_TAB_DEFAULTS = {
    "mode": FOODS_TAB_FAMILIES,  # voir FOODS_TAB_CHOICES et foods_tab.py
    "family_prefixes": [],  # noms qui commencent ainsi = une seule famille (ex. "Eau minérale")
}
VEGETARIAN_DEFAULTS = {
    "non_vegetarian_words": [],  # mots qui font qu'un aliment n'est pas végétarien (voir diet.py)
    "exceptions": [],  # ... sauf si le nom contient aussi l'un de ceux-ci
}
BUILD_DEFAULTS = {"required_group": "Minéraux", "below_limit_factor": 0.0, "traces_value": 0.0}


class ConfigError(ValueError):
    """Erreur dans un fichier de config/ (config.toml ou unites_par_defaut.csv)."""


def _read_toml(path: Path) -> dict:
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Fichier de configuration introuvable : {path}") from None
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path.name} : syntaxe TOML invalide ({e})") from None


def _number(value, where: str, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{where} : un nombre est attendu (reçu {value!r})")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{where} : doit être >= {minimum} (reçu {value})")
    return value


def _whole(value, where: str, minimum: int | None = None) -> int:
    """Comme _number, mais n'accepte qu'un nombre entier (ex. un nombre d'années)."""
    if _number(value, where, minimum) != int(value):
        raise ConfigError(f"{where} : un nombre entier est attendu (reçu {value!r})")
    return int(value)


SHORT_NAME_DEFAULT_LENGTH = 3  # nom court par défaut : les premières lettres du label


def _short_name(block: dict, where: str) -> str:
    """Nom court d'un nutriment (« short », écrit dans les cercles de l'accueil) ; par défaut les
    premières lettres du label (« Calcium » -> « Cal »)."""
    short = block.get("short", block["label"][:SHORT_NAME_DEFAULT_LENGTH])
    if not isinstance(short, str) or not short.strip():
        raise ConfigError(f'{where} : « short » doit être un texte non vide (ex. "Fe")')
    return short.strip()


def _section(raw: dict, name: str, defaults: dict) -> dict:
    section = raw.get(name, {})
    if not isinstance(section, dict):
        raise ConfigError(f"[{name}] doit être une table")
    unknown = set(section) - set(defaults)
    if unknown:
        raise ConfigError(f"[{name}] : clés inconnues {sorted(unknown)} (autorisées : {sorted(defaults)})")
    return {**defaults, **section}


def _bands(value, where: str, age_max: int) -> list[tuple[float, float]]:
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{where} : liste de tranches [[âge_max, valeur], ...] attendue")
    bands: list[tuple[float, float]] = []
    for i, band in enumerate(value):
        if not isinstance(band, list) or len(band) != 2:
            raise ConfigError(f"{where}, tranche n°{i + 1} : [âge_max, valeur] attendu (reçu {band!r})")
        age = _number(band[0], f"{where}, tranche n°{i + 1}, âge", minimum=0)
        val = _number(band[1], f"{where}, tranche n°{i + 1}, valeur", minimum=0)
        if bands and age <= bands[-1][0]:
            raise ConfigError(f"{where} : les âges doivent être strictement croissants ({bands[-1][0]} puis {age})")
        bands.append((age, val))
    if bands[-1][0] < age_max:
        raise ConfigError(
            f"{where} : la dernière tranche s'arrête à {bands[-1][0]} ans, "
            f"elle doit aller au moins jusqu'à age_max = {age_max}"
        )
    return bands


def _ciqual(value, where: str) -> list:
    """Liste d'expressions régulières ; une sous-liste d'expressions = valeurs additionnées."""
    if not isinstance(value, list):
        raise ConfigError(f"{where} : liste attendue")
    for alt in value:
        ok = isinstance(alt, str) or (isinstance(alt, list) and alt and all(isinstance(p, str) for p in alt))
        if not ok:
            raise ConfigError(f"{where} : chaque élément doit être un texte ou une liste de textes (reçu {alt!r})")
    return value


def _goal(block: dict, where: str) -> str | None:
    """Sens du repère d'un nutriment : GOAL_MIN / GOAL_MAX s'il a un bloc « reference », sinon None."""
    goal = block.get("goal")
    if "reference" not in block:
        if goal is not None:
            raise ConfigError(f"{where} : « goal » n'a pas de sens sans bloc [nutrients.<clé>.reference]")
        return None
    if goal is None:
        return GOAL_MIN
    if goal not in (GOAL_MIN, GOAL_MAX):
        raise ConfigError(f'{where} : goal doit valoir "{GOAL_MIN}" ou "{GOAL_MAX}" (reçu {goal!r})')
    return goal


def _reference(ref, where: str, age_max: int) -> dict:
    """Valide un bloc [nutrients.<clé>.reference] : tranches d'âge et valeurs uniques."""
    if not isinstance(ref, dict):
        raise ConfigError(f"{where}.reference doit être une table")
    extra = set(ref) - set(BAND_KEYS) - set(SCALAR_KEYS)
    if extra:
        raise ConfigError(
            f"{where}.reference : clés inconnues {sorted(extra)} (autorisées : {sorted(BAND_KEYS + SCALAR_KEYS)})"
        )
    for req in REQUIRED_BANDS:
        if req not in ref:
            raise ConfigError(f"{where}.reference : « {req} » manquant")
    parsed: dict = {}
    for bk in BAND_KEYS:
        if bk in ref:
            parsed[bk] = _bands(ref[bk], f"{where}.reference.{bk}", age_max)
    for sk in SCALAR_KEYS:
        if sk in ref:
            parsed[sk] = _number(ref[sk], f"{where}.reference.{sk}", minimum=0)
    return parsed


def _groups(raw_groups, group_names: list[str]) -> list[dict]:
    """Groupes de nutriments, dans l'ordre des nutriments, avec leur description et leur icône
    ([groups."<nom>"], facultatif : un groupe non décrit prend GROUP_DEFAULTS)."""
    if not isinstance(raw_groups, dict):
        raise ConfigError("[groups] doit être une table")
    unknown = set(raw_groups) - set(group_names)
    if unknown:
        raise ConfigError(f"[groups] : groupes inconnus {sorted(unknown)} (groupes des nutriments : {group_names})")
    groups = []
    for name in group_names:
        block = raw_groups.get(name, {})
        where = f'[groups."{name}"]'
        if not isinstance(block, dict):
            raise ConfigError(f"{where} doit être une table")
        extra = set(block) - set(GROUP_DEFAULTS)
        if extra:
            raise ConfigError(f"{where} : clés inconnues {sorted(extra)} (autorisées : {sorted(GROUP_DEFAULTS)})")
        for field, value in block.items():
            if not isinstance(value, str):
                raise ConfigError(f"{where} : « {field} » doit être un texte")
        groups.append({"name": name, **GROUP_DEFAULTS, **block})
    return groups


def load_config(path: str | Path | None = None) -> dict:
    """Lit et valide la configuration. Retourne un dict prêt à l'emploi :

    {"app", "profile", "display", "foods_build", "nutrients": [...], "references": {...}, "groups": [...]}

    Un nutriment : {"key", "label", "short", "unit", "group", "col", "ciqual", "goal"} — "goal" vaut
    GOAL_MIN (apport à atteindre), GOAL_MAX (maximum à ne pas dépasser) ou None (pas de repère ;
    il est alors absent de "references"). Un groupe : {"name", "description", "icon"}, dans
    l'ordre d'apparition des nutriments.
    """
    path = Path(path or os.environ.get("NUTRI_CONFIG") or DEFAULT_PATH)
    raw = _read_toml(path)

    unknown = set(raw) - {"app", "profile", "display", "foods_tab", "vegetarian", "foods_build", "groups", "nutrients"}
    if unknown:
        raise ConfigError(f"Sections inconnues dans {path.name} : {sorted(unknown)}")

    app = _section(raw, "app", APP_DEFAULTS)
    profile = _section(raw, "profile", PROFILE_DEFAULTS)
    display = _section(raw, "display", DISPLAY_DEFAULTS)
    foods_tab = _section(raw, "foods_tab", FOODS_TAB_DEFAULTS)
    vegetarian = _section(raw, "vegetarian", VEGETARIAN_DEFAULTS)
    build = _section(raw, "foods_build", BUILD_DEFAULTS)

    _number(app["suggestions_max"], "[app] suggestions_max", minimum=1)
    _number(app["splash_seconds"], "[app] splash_seconds", minimum=0)
    _whole(app["history_years"], "[app] history_years", minimum=1)
    _whole(app["weeks_min"], "[app] weeks_min", minimum=1)
    _whole(app["list_page_size"], "[app] list_page_size", minimum=5)
    if foods_tab["mode"] not in FOODS_TAB_CHOICES:
        choices = ", ".join(f'"{c}"' for c in FOODS_TAB_CHOICES)
        raise ConfigError(f"[foods_tab] mode : {choices} attendu (reçu {foods_tab['mode']!r})")
    for key in VEGETARIAN_DEFAULTS:
        words = vegetarian[key]
        if not isinstance(words, list) or not all(isinstance(w, str) and w.strip() for w in words):
            raise ConfigError(f'[vegetarian] {key} : liste de textes non vides attendue (ex. ["boeuf", "poulet"])')
    prefixes = foods_tab["family_prefixes"]
    if not isinstance(prefixes, list) or not all(isinstance(p, str) and p.strip() for p in prefixes):
        raise ConfigError('[foods_tab] family_prefixes : liste de textes non vides attendue (ex. ["Eau minérale"])')
    _whole(app["compare_max_foods"], "[app] compare_max_foods", minimum=1)
    _whole(app["compare_suggestions"], "[app] compare_suggestions", minimum=0)
    age_min = _number(profile["age_min"], "[profile] age_min", minimum=0)
    age_max = _number(profile["age_max"], "[profile] age_max", minimum=1)
    if age_min >= age_max:
        raise ConfigError("[profile] age_min doit être inférieur à age_max")
    _number(profile["default_age"], "[profile] default_age", minimum=age_min)
    if profile["default_age"] > age_max:
        raise ConfigError("[profile] default_age doit être <= age_max")
    lo_hi = profile["menstruation_age_range"]
    if not (isinstance(lo_hi, list) and len(lo_hi) == 2 and lo_hi[0] <= lo_hi[1]):
        raise ConfigError("[profile] menstruation_age_range : [âge_min, âge_max] attendu")
    _number(display["low_threshold"], "[display] low_threshold", minimum=0)
    _number(display["compare_scale_max"], "[display] compare_scale_max", minimum=100)
    if display["low_threshold"] > 100:
        raise ConfigError("[display] low_threshold est un pourcentage : entre 0 et 100")
    fraction = _number(display["swipe_switch_fraction"], "[display] swipe_switch_fraction", minimum=0.05)
    if fraction > 1:
        raise ConfigError("[display] swipe_switch_fraction est une part de la largeur : entre 0.05 et 1")
    _number(display["swipe_switch_speed"], "[display] swipe_switch_speed", minimum=1)
    _whole(display["swipe_snap_ms"], "[display] swipe_snap_ms", minimum=0)
    _whole(display["week_arrow_ms"], "[display] week_arrow_ms", minimum=0)
    _number(build["below_limit_factor"], "[foods_build] below_limit_factor", minimum=0)
    _number(build["traces_value"], "[foods_build] traces_value", minimum=0)

    raw_nutrients = raw.get("nutrients")
    if not isinstance(raw_nutrients, dict) or not raw_nutrients:
        raise ConfigError("Aucun nutriment défini : ajoute au moins un bloc [nutrients.<clé>]")

    nutrients: list[dict] = []
    references: dict[str, dict] = {}
    seen_columns: dict[str, str] = {}
    seen_shorts: dict[str, str] = {}
    for key, block in raw_nutrients.items():
        where = f"[nutrients.{key}]"
        if not isinstance(block, dict):
            raise ConfigError(f"{where} doit être une table")
        allowed = {"label", "short", "unit", "group", "csv_column", "ciqual", "reference", "goal"}
        extra = set(block) - allowed
        if extra:
            raise ConfigError(f"{where} : clés inconnues {sorted(extra)} (autorisées : {sorted(allowed)})")
        for req in ("label", "unit", "group", "csv_column"):
            if req not in block:
                raise ConfigError(f"{where} : « {req} » manquant")
            if not isinstance(block[req], str):
                raise ConfigError(f"{where} : « {req} » doit être un texte")
        if block["csv_column"] in seen_columns:
            raise ConfigError(
                f"{where} : la colonne « {block['csv_column']} » est déjà utilisée par "
                f"{seen_columns[block['csv_column']]}"
            )
        seen_columns[block["csv_column"]] = key
        short = _short_name(block, where)
        if short in seen_shorts:
            raise ConfigError(f"{where} : nom court « {short} » déjà pris par {seen_shorts[short]}")
        seen_shorts[short] = key

        goal = _goal(block, where)
        if goal is not None:
            references[key] = _reference(block["reference"], where, age_max)

        nutrients.append(
            {
                "key": key,
                "label": block["label"],
                "short": short,
                "unit": block["unit"],
                "group": block["group"],
                "col": block["csv_column"],
                "ciqual": _ciqual(block.get("ciqual", []), f"{where}.ciqual"),
                "goal": goal,
            }
        )

    group_names = list(dict.fromkeys(n["group"] for n in nutrients))  # dans l'ordre des nutriments
    if build["required_group"] and build["required_group"] not in group_names:
        raise ConfigError(
            f"[foods_build] required_group = {build['required_group']!r} ne correspond à aucun groupe "
            f"de nutriments ({sorted(group_names)})"
        )
    default_groups = profile["default_groups"]
    if not isinstance(default_groups, list) or set(default_groups) - set(group_names):
        raise ConfigError(
            f"[profile] default_groups : liste de groupes de nutriments attendue, parmi {sorted(group_names)}"
        )

    return {
        "app": app,
        "profile": profile,
        "display": display,
        "foods_tab": foods_tab,
        "vegetarian": vegetarian,
        "foods_build": build,
        "nutrients": nutrients,
        "references": references,
        "groups": _groups(raw.get("groups", {}), group_names),
    }


UNITS_COLUMNS = ("alim_code", "aliment", "unite", "grammes")


def load_default_units(path: str | Path | None = None) -> dict[str, dict | None]:
    """Lit et valide config/unites_par_defaut.csv. Retourne {alim_code: {"label", "grams"}}.

    Une ligne par aliment Ciqual (repéré par son alim_code ; la colonne « aliment » n'est là
    que pour s'y retrouver dans un tableur). « unite » et « grammes » tous deux vides =
    volontairement aucune unité pour cet aliment (valeur None) : seuls les grammes seront
    proposés. Les grammes sont ceux de la partie comestible, dans l'état décrit par le nom
    (cru, cuit, égoutté...), comme les teneurs Ciqual.
    """
    path = Path(path or DEFAULT_UNITS_PATH)
    try:
        f = open(path, newline="", encoding="utf-8-sig")  # -sig : tolère un CSV réenregistré par Excel
    except FileNotFoundError:
        raise ConfigError(f"Fichier d'unités introuvable : {path}") from None
    units: dict[str, dict | None] = {}
    with f:
        reader = csv.DictReader(f)
        missing = [c for c in UNITS_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ConfigError(f"{path.name} : colonnes manquantes {missing} (attendues : {', '.join(UNITS_COLUMNS)})")
        for row in reader:
            where = f"{path.name}, ligne {reader.line_num}"
            code = (row["alim_code"] or "").strip()
            label = " ".join((row["unite"] or "").split())
            raw_grams = (row["grammes"] or "").strip().replace(",", ".")
            if not code:
                raise ConfigError(f"{where} : alim_code manquant")
            if code in units:
                raise ConfigError(f"{where} : alim_code {code} apparaît deux fois")
            if not label and not raw_grams:
                units[code] = None  # pas d'unité pour cet aliment, choix volontaire
                continue
            if not label:
                raise ConfigError(f"{where} : « unite » vide alors que « grammes » est rempli")
            if label.lower() == "grammes":
                raise ConfigError(f"{where} : « grammes » est réservé (unité de base toujours proposée)")
            try:
                grams = float(raw_grams)
            except ValueError:
                raise ConfigError(f"{where} : « grammes » doit être un nombre (reçu {row['grammes']!r})") from None
            if grams <= 0:
                raise ConfigError(f"{where} : « grammes » doit être positif (reçu {grams:g})")
            units[code] = {"label": label, "grams": grams}
    return units


COMMON_FOODS_COLUMNS = ("alim_code", "aliment")


def load_common_foods(path: str | Path | None = None) -> set[str]:
    """Lit et valide config/aliments_courants.csv. Retourne l'ensemble des alim_code listés.

    Une ligne par aliment courant, repéré par son alim_code Ciqual ; la colonne « aliment »
    n'est là que pour s'y retrouver dans un tableur. Une ligne vide est ignorée.
    """
    path = Path(path or DEFAULT_COMMON_FOODS_PATH)
    try:
        f = open(path, newline="", encoding="utf-8-sig")  # -sig : tolère un CSV réenregistré par Excel
    except FileNotFoundError:
        raise ConfigError(f"Fichier d'aliments courants introuvable : {path}") from None
    codes: set[str] = set()
    with f:
        reader = csv.DictReader(f)
        missing = [c for c in COMMON_FOODS_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            expected = ", ".join(COMMON_FOODS_COLUMNS)
            raise ConfigError(f"{path.name} : colonnes manquantes {missing} (attendues : {expected})")
        for row in reader:
            code = (row["alim_code"] or "").strip()
            if not code and not (row["aliment"] or "").strip():
                continue
            where = f"{path.name}, ligne {reader.line_num}"
            if not code:
                raise ConfigError(f"{where} : alim_code manquant")
            if code in codes:
                raise ConfigError(f"{where} : alim_code {code} apparaît deux fois")
            codes.add(code)
    return codes


# Toutes les tailles de l'interface (config/tailles.toml) : {section: {clé: valeur par défaut}}.
# Le fichier livré reprend ces valeurs, commentées ; une clé absente du fichier garde la sienne ici.
SIZE_DEFAULTS: dict[str, dict[str, float]] = {
    "text": {
        "tiny": 11,
        "small": 12,
        "body": 13,
        "emphasis": 14,
        "subtitle": 16,
        "heading": 18,
        "large": 20,
        "window_title": 22,
        "page_title": 24,
        "screen_title": 26,
    },
    "icons": {
        "small": 18,
        "inline": 14,
        "hint": 16,
        "empty_state": 48,
        "profile_avatar": 56,
        "welcome_logo": 64,
        "splash_logo": 72,
        "splash_title": 28,
    },
    "rings": {
        "size": 72,
        "size_max": 200,
        "stroke_width": 9,
        "rows_max": 2,
        "per_row": 3,
        "name_size": 22,
        "detail_size": 8,
        "text_min": 7,
        "gap_horizontal": 8,
        "gap_vertical": 4,
        "percent_gap": 2,
        "percent_size": 17,
        "cell_min_width": 90,
    },
    "nutrient_detail": {
        "ring_size": 200,
        "percent_size": 34,
        "check_size": 40,
    },
    "foods_list": {
        "row_height": 30,
        "name_size": 13,
        "amount_size": 13,
        "percent_size": 12,
        "header_size": 11,
        "dot_size": 8,
        "compare_icon": 18,
        "portion_width": 42,
        "amount_width": 60,
        "percent_width": 48,
        "cell_spacing": 6,
    },
    "lists": {
        "bar_height": 6,
        "value_size": 13,
        "compare_button": 40,
        "filter_row_height": 40,
        "fab_clearance": 72,
    },
    "week": {
        "label_width": 100,
        "header_height": 40,
        "row_height": 38,
        "cell_height": 34,
        "cell_spacing": 4,
        "summary_height": 24,
        "legend_cell_width": 30,
    },
    "compare": {
        "nutrient_size": 15,
        "bar_height": 12,
        "bar_radius": 4,
        "badge_size": 18,
        "value_width": 116,
        "row_spacing": 8,
        "chip_name_max": 30,
    },
    "food_detail": {
        "value_width": 90,
    },
    "screen": {
        "padding_sides": 16,
        "padding_top": 8,
        "padding_bottom": 24,
        "centered_padding": 30,
        "popup_width": 340,
        "popup_blur": 8,
    },
}
SIZE_WHOLE = {("rings", "rows_max"), ("rings", "per_row"), ("compare", "chip_name_max")}  # nombres entiers
SIZE_ZERO_OK = {("rings", "gap_horizontal"), ("rings", "gap_vertical"), ("rings", "percent_gap")}  # espaces : 0 permis


def load_sizes(path: str | Path | None = None) -> dict[str, dict[str, float]]:
    """Lit et valide config/tailles.toml. Retourne {section: {clé: taille}}, complété par
    SIZE_DEFAULTS. Toute valeur doit être un nombre positif (0 permis pour les espaces de
    SIZE_ZERO_OK) ; sections et clés inconnues refusées (une faute de frappe serait sinon ignorée
    sans rien dire)."""
    path = Path(path or DEFAULT_SIZES_PATH)
    raw = _read_toml(path)
    unknown = set(raw) - set(SIZE_DEFAULTS)
    if unknown:
        raise ConfigError(f"{path.name} : sections inconnues {sorted(unknown)} (autorisées : {sorted(SIZE_DEFAULTS)})")
    sizes = {name: _section(raw, name, defaults) for name, defaults in SIZE_DEFAULTS.items()}
    for name, section in sizes.items():
        for key, value in section.items():
            where = f"{path.name}, [{name}] {key}"
            if (name, key) in SIZE_WHOLE:
                _whole(value, where, minimum=1)
            elif (name, key) in SIZE_ZERO_OK:
                _number(value, where, minimum=0)
            elif _number(value, where) <= 0:
                raise ConfigError(f"{where} : doit être > 0 (reçu {value})")
    rings = sizes["rings"]
    if rings["size_max"] < rings["size"]:
        raise ConfigError(f"{path.name}, [rings] size_max doit être >= size ({rings['size']})")
    return sizes


# Toutes les couleurs de l'interface (config/couleurs.toml) : {section: {clé: valeur par défaut}}.
# Le fichier livré reprend ces valeurs, commentées ; une clé absente du fichier garde la sienne ici.
COLOR_DEFAULTS: dict[str, dict] = {
    "theme": {
        "seed": "",
    },
    "status": {
        "todo": "#FB8C00",
        "done": "#43A047",
        "low": "#E53935",
        "limit": "#00897B",
        "info": "#78909C",
    },
    "foods": {
        "custom": "#EF6C00",
        "vegetarian": "#2E7D32",
    },
    "charts": {
        "foods": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7"],
        "other": "#a8a7a1",
        "reference_line": "#757575",
    },
    "text": {
        "muted": "#616161",
        "hint": "#757575",
        "faint": "#9E9E9E",
        "error": "#D32F2F",
        "positive": "#2E7D32",
        "on_status": "#FFFFFF",
        "on_light": "#424242",
        "accent": "primary",
    },
    "surfaces": {
        "card": "surface_container_lowest",
        "badge": "primary_container",
        "track": "#EEEEEE",
        "backdrop": "#33000000",
        "shadow": "#14000000",
    },
}
COLOR_HEX = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")  # #RRGGBB ou #AARRGGBB
# Couleur du thème Flet (« primary », « surface_container_lowest »...) ; ui/style.py vérifie qu'elle existe.
COLOR_NAME = re.compile(
    r"^(on_)?(primary|secondary|tertiary|error|surface|outline|shadow|scrim|inverse|transparent)[a-z_]*$"
)
CHART_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")  # couleurs des aliments : #RRGGBB (contraste calculé dessus)


def load_colors(path: str | Path | None = None, min_chart_colors: int = 1) -> dict[str, dict]:
    """Lit et valide config/couleurs.toml. Retourne {section: {clé: couleur}}, complété par
    COLOR_DEFAULTS. Une couleur est « #RRGGBB », « #AARRGGBB » ou le nom d'une couleur du thème
    Flet (« primary ») ; [theme] seed peut être vide (thème par défaut) ; [charts] foods est une
    liste d'au moins `min_chart_colors` couleurs « #RRGGBB » (une par aliment comparé)."""
    path = Path(path or DEFAULT_COLORS_PATH)
    raw = _read_toml(path)
    unknown = set(raw) - set(COLOR_DEFAULTS)
    if unknown:
        raise ConfigError(f"{path.name} : sections inconnues {sorted(unknown)} (autorisées : {sorted(COLOR_DEFAULTS)})")
    colors = {name: _section(raw, name, defaults) for name, defaults in COLOR_DEFAULTS.items()}
    for name, section in colors.items():
        for key, value in section.items():
            where = f"{path.name}, [{name}] {key}"
            if (name, key) == ("charts", "foods"):
                if not isinstance(value, list) or not all(isinstance(v, str) and CHART_HEX.match(v) for v in value):
                    raise ConfigError(f'{where} : liste de couleurs « #RRGGBB » attendue, ex. ["#2a78d6", "#eb6834"]')
                if len(value) < min_chart_colors:
                    raise ConfigError(
                        f"{where} : {len(value)} couleurs, or il en faut une par aliment comparé "
                        f"(compare_max_foods = {min_chart_colors} dans config.toml)"
                    )
            elif (name, key) == ("theme", "seed") and value == "":
                continue  # thème par défaut de Flet
            elif not isinstance(value, str) or not (COLOR_HEX.match(value) or COLOR_NAME.match(value)):
                raise ConfigError(
                    f"{where} : couleur attendue, « #RRGGBB », « #AARRGGBB » ou une couleur du thème"
                    f" (« primary », « surface »...) ; reçu {value!r}"
                )
    return colors


# Blocs de config/ressources.toml : clés obligatoires et facultatives de chaque type de bloc.
RESOURCE_BLOCKS = {
    "links": {"required": ("group", "title", "url"), "optional": ("description",)},
    "faq": {"required": ("question", "answer"), "optional": ()},
}


def load_resources(path: str | Path | None = None) -> dict[str, list[dict]]:
    """Lit et valide config/ressources.toml. Retourne {"links": [...], "faq": [...]}, chaque
    élément étant un dict de textes (les clés facultatives absentes valent "")."""
    path = Path(path or DEFAULT_RESOURCES_PATH)
    raw = _read_toml(path)
    unknown = set(raw) - set(RESOURCE_BLOCKS)
    if unknown:
        raise ConfigError(f"{path.name} : blocs inconnus {sorted(unknown)} (autorisés : {sorted(RESOURCE_BLOCKS)})")
    resources: dict[str, list[dict]] = {}
    for kind, spec in RESOURCE_BLOCKS.items():
        blocks = raw.get(kind, [])
        if not isinstance(blocks, list):
            raise ConfigError(f"{path.name} : [[{kind}]] doit être une liste de blocs")
        allowed = set(spec["required"]) | set(spec["optional"])
        items = []
        for i, block in enumerate(blocks, start=1):
            where = f"{path.name}, [[{kind}]] n°{i}"
            if not isinstance(block, dict):
                raise ConfigError(f"{where} : un bloc [[{kind}]] est attendu")
            extra = set(block) - allowed
            if extra:
                raise ConfigError(f"{where} : clés inconnues {sorted(extra)} (autorisées : {sorted(allowed)})")
            item = {}
            for key in (*spec["required"], *spec["optional"]):
                value = block.get(key, "")
                if not isinstance(value, str):
                    raise ConfigError(f"{where} : « {key} » doit être un texte")
                if key in spec["required"] and not value.strip():
                    raise ConfigError(f"{where} : « {key} » manquant ou vide")
                item[key] = value.strip()
            if kind == "links" and not item["url"].startswith(("http://", "https://")):
                raise ConfigError(f"{where} : « url » doit commencer par http:// ou https://")
            items.append(item)
        resources[kind] = items
    return resources


RECIPE_KEYS = {"name": str, "category": str, "servings": int, "ingredients": list, "final_weight": (int, float)}
RECIPE_OPTIONAL = ("final_weight",)


def load_recipe_catalog(path: str | Path | None = None) -> list[dict]:
    """Lit et valide config/recettes.toml (catalogue de l'onglet « Recettes »). Retourne
    [{"name", "category", "servings", "ingredients": [{"food", "grams"}], "final_weight"}, ...].

    Seule la forme est vérifiée ici ; que chaque ingrédient existe dans foods.csv est vérifié par
    catalog.build_catalog, qui calcule les teneurs."""
    path = Path(path or DEFAULT_RECIPES_PATH)
    raw = _read_toml(path)
    unknown = set(raw) - {"recipes"}
    if unknown:
        raise ConfigError(f"{path.name} : blocs inconnus {sorted(unknown)} (attendu : [[recipes]])")
    blocks = raw.get("recipes", [])
    if not isinstance(blocks, list):
        raise ConfigError(f"{path.name} : [[recipes]] doit être une liste de blocs")
    recipes, seen = [], set()
    for i, block in enumerate(blocks, start=1):
        where = f"{path.name}, recette n°{i}"
        if not isinstance(block, dict):
            raise ConfigError(f"{where} : un bloc [[recipes]] est attendu")
        if isinstance(block.get("name"), str) and block["name"].strip():
            where = f"{path.name}, « {block['name'].strip()} »"
        extra = set(block) - set(RECIPE_KEYS)
        if extra:
            raise ConfigError(f"{where} : clés inconnues {sorted(extra)} (autorisées : {sorted(RECIPE_KEYS)})")
        for key, kind in RECIPE_KEYS.items():
            if key not in block:
                if key in RECIPE_OPTIONAL:
                    continue
                raise ConfigError(f"{where} : « {key} » manquant")
            if isinstance(block[key], bool) or not isinstance(block[key], kind):
                raise ConfigError(f"{where} : « {key} » n'a pas le bon type (reçu {block[key]!r})")
        name = " ".join(block["name"].split())
        if not name or name.lower() in seen:
            raise ConfigError(f"{where} : nom vide ou déjà utilisé par une autre recette")
        seen.add(name.lower())
        _whole(block["servings"], f"{where}, servings", minimum=1)
        if "final_weight" in block:
            _number(block["final_weight"], f"{where}, final_weight", minimum=1)
        if not block["ingredients"]:
            raise ConfigError(f"{where} : au moins un ingrédient est attendu")
        ingredients = []
        for j, item in enumerate(block["ingredients"], start=1):
            ok = isinstance(item, list) and len(item) == 2 and isinstance(item[0], str)
            if not ok:
                raise ConfigError(f'{where}, ingrédient n°{j} : ["Nom de l\'aliment", grammes] attendu (reçu {item!r})')
            grams = _number(item[1], f"{where}, ingrédient n°{j} ({item[0]}), grammes", minimum=0.001)
            ingredients.append({"food": item[0].strip(), "grams": float(grams)})
        recipes.append(
            {
                "name": name,
                "category": block["category"].strip() or "Autre",
                "servings": int(block["servings"]),
                "ingredients": ingredients,
                "final_weight": float(block["final_weight"]) if "final_weight" in block else None,
            }
        )
    return recipes
