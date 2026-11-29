"""Tests du chargeur de configuration : config.toml est édité à la main, donc validé strictement."""

import textwrap

import pytest

from config import (
    COLOR_DEFAULTS,
    SIZE_DEFAULTS,
    ConfigError,
    load_colors,
    load_common_foods,
    load_config,
    load_default_units,
    load_resources,
    load_sizes,
)

VALID = """
[nutrients.fer]
label = "Fer"
unit = "mg"
group = "Minéraux"
csv_column = "fer_mg"
ciqual = ['^Fer \\(mg']
[nutrients.fer.reference]
homme = [[10, 8], [200, 11]]
femme = [[10, 8], [200, 11]]
femme_regles = [[200, 16]]
femme_regles_abondantes = [[200, 20]]
grossesse = 16
"""


def write(tmp_path, text):
    path = tmp_path / "c.toml"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def test_shipped_config_is_valid():
    cfg = load_config()
    assert cfg["nutrients"]
    assert set(cfg["references"]) == {n["key"] for n in cfg["nutrients"] if n["goal"] is not None}
    assert [g["name"] for g in cfg["groups"]] == list(dict.fromkeys(n["group"] for n in cfg["nutrients"]))
    assert set(cfg["profile"]["default_groups"]) <= {g["name"] for g in cfg["groups"]}
    assert cfg["app"]["foods_file"].endswith(".csv")


def test_minimal_config_uses_defaults(tmp_path):
    cfg = load_config(write(tmp_path, VALID))
    assert cfg["app"]["suggestions_max"] == 8
    assert cfg["profile"]["menstruation_age_range"] == [12, 50]
    n = cfg["nutrients"][0]
    assert (n["key"], n["col"], n["unit"], n["group"]) == ("fer", "fer_mg", "mg", "Minéraux")
    assert cfg["references"]["fer"]["femme_regles"] == [(200, 16)]
    assert cfg["references"]["fer"]["femme_regles_abondantes"] == [(200, 20)]
    assert cfg["references"]["fer"]["grossesse"] == 16
    assert "allaitement" not in cfg["references"]["fer"]


def test_overrides_and_env_variable(tmp_path, monkeypatch):
    path = write(tmp_path, '[app]\ntitle = "Autre"\nsuggestions_max = 3\n' + VALID)
    monkeypatch.setenv("NUTRI_CONFIG", str(path))
    cfg = load_config()  # pas d'argument : la variable d'environnement est utilisée
    assert cfg["app"]["title"] == "Autre" and cfg["app"]["suggestions_max"] == 3


@pytest.mark.parametrize(
    "mutation, message",
    [
        ("femme_regles = [[200, 16]]", "femme_regles = [[200, 16]]\nfemme_regle = [[200, 1]]"),  # faute de frappe
    ],
)
def test_unknown_reference_key_is_rejected(tmp_path, mutation, message):
    with pytest.raises(ConfigError, match="femme_regle"):
        load_config(write(tmp_path, VALID.replace(mutation, message)))


@pytest.mark.parametrize(
    "old, new, expected",
    [
        ("homme = [[10, 8], [200, 11]]\n", "", "« homme » manquant"),
        ("homme = [[10, 8], [200, 11]]", "homme = [[200, 8], [10, 11]]", "strictement croissants"),
        ("femme = [[10, 8], [200, 11]]", "femme = [[10, 8], [100, 11]]", "age_max"),
        ("femme = [[10, 8], [200, 11]]", "femme = [[10, -8], [200, 11]]", ">= 0"),
        ("femme = [[10, 8], [200, 11]]", "femme = [[10, 8, 1], [200, 11]]", "[âge_max, valeur]"),
        ("femme = [[10, 8], [200, 11]]", 'femme = [[10, "8"], [200, 11]]', "nombre"),
        ("grossesse = 16", 'grossesse = "seize"', "nombre"),
        ('csv_column = "fer_mg"', "csv_column = 3", "texte"),
        ('unit = "mg"\n', "", "« unit » manquant"),
        ("ciqual = ['^Fer \\(mg']", "ciqual = [3]", "texte"),
        ('label = "Fer"', 'label = "Fer"\ncouleur = "rouge"', "clés inconnues"),
    ],
)
def test_invalid_nutrient_blocks_are_rejected_with_a_clear_message(tmp_path, old, new, expected):
    assert old in VALID, old
    with pytest.raises(ConfigError, match=expected) as err:
        load_config(write(tmp_path, VALID.replace(old, new)))
    assert "fer" in str(err.value)  # le message dit de quel nutriment il s'agit


def test_duplicate_csv_column_is_rejected(tmp_path):
    second = VALID.replace("[nutrients.fer", "[nutrients.fer2").replace('label = "Fer"', 'label = "Fer bis"')
    with pytest.raises(ConfigError, match="déjà utilisée"):
        load_config(write(tmp_path, VALID + second))


@pytest.mark.parametrize(
    "extra, expected",
    [
        ("[unknown]\nx = 1\n", "Sections inconnues"),
        ("[app]\nnope = 1\n", "clés inconnues"),
        ("[profile]\nage_min = 50\nage_max = 40\n", "age_min"),
        ("[profile]\nmenstruation_age_range = [50, 12]\n", "menstruation_age_range"),
        ("[display]\nring_size = 72\n", "clés inconnues"),  # les tailles sont dans tailles.toml
        ('[foods_build]\nrequired_group = "Inconnu"\n', "aucun groupe"),
        ("[app]\nsuggestions_max = 0\n", "suggestions_max"),
        ("[app]\nhistory_years = 0\n", "history_years"),
        ('[foods_tab]\nmode = "moyen"\n', "mode"),
        ('[foods_tab]\nfamily_prefixes = "Pomme"\n', "family_prefixes"),
        ('[profile]\ndefault_groups = ["Inconnu"]\n', "default_groups"),
        ('[groups."Inconnu"]\nicon = "BOLT"\n', "groupes inconnus"),
        ('[display]\ncolor_low = "#E53935"\n', "clés inconnues"),  # les couleurs sont dans couleurs.toml
        ("[display]\ncompare_scale_max = 50\n", "compare_scale_max"),
        ("[app]\nweeks_min = 2.5\n", "entier"),
        ("[display]\nswipe_switch_fraction = 3\n", "swipe_switch_fraction"),
    ],
)
def test_invalid_sections_are_rejected(tmp_path, extra, expected):
    with pytest.raises(ConfigError, match=expected):
        load_config(write(tmp_path, extra + VALID))


def test_syntax_error_missing_file_and_no_nutrients(tmp_path):
    with pytest.raises(ConfigError, match="syntaxe TOML"):
        load_config(write(tmp_path, "[app\n"))
    with pytest.raises(ConfigError, match="introuvable"):
        load_config(tmp_path / "absent.toml")
    with pytest.raises(ConfigError, match="Aucun nutriment"):
        load_config(write(tmp_path, '[app]\ntitle = "x"\n'))


# --- config/unites_par_defaut.csv ------------------------------------------------------------
UNITS_HEADER = "alim_code,aliment,unite,grammes\n"


def write_units(tmp_path, rows: str):
    path = tmp_path / "unites.csv"
    path.write_text(UNITS_HEADER + rows, encoding="utf-8")
    return path


def test_shipped_default_units_are_valid():
    units = load_default_units()
    assert len(units) > 2000
    assert all(u is None or (u["label"] and u["grams"] > 0) for u in units.values())


def test_default_units_are_parsed(tmp_path):
    units = load_default_units(
        write_units(tmp_path, '13039,"Kiwi, cru",fruit,75\n7000,Pain (aliment moyen),morceau,"50,5"\n11017,Sel,,\n')
    )
    assert units == {
        "13039": {"label": "fruit", "grams": 75.0},
        "7000": {"label": "morceau", "grams": 50.5},  # virgule décimale acceptée
        "11017": None,  # unité et grammes vides : volontairement aucune unité
    }


@pytest.mark.parametrize(
    "rows, expected",
    [
        ("1,x,fruit,abc\n", "nombre"),
        ("1,x,fruit,0\n", "positif"),
        ("1,x,fruit,-3\n", "positif"),
        ("1,x,,150\n", "vide"),
        ("1,x,Grammes,150\n", "réservé"),
        (",x,fruit,150\n", "alim_code manquant"),
        ("1,x,fruit,150\n1,y,pot,100\n", "deux fois"),
    ],
)
def test_invalid_default_units_are_rejected(tmp_path, rows, expected):
    with pytest.raises(ConfigError, match=expected):
        load_default_units(write_units(tmp_path, rows))


def test_default_units_bad_header_or_missing_file(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("code,unite,grammes\n1,fruit,150\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="colonnes manquantes"):
        load_default_units(bad)
    with pytest.raises(ConfigError, match="introuvable"):
        load_default_units(tmp_path / "absent.csv")


# --- config/ressources.toml ------------------------------------------------------------------
def write_resources(tmp_path, text: str):
    path = tmp_path / "ressources.toml"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def test_shipped_resources_are_valid():
    resources = load_resources()
    assert resources["links"] and resources["faq"]


def test_resources_are_parsed(tmp_path):
    resources = load_resources(
        write_resources(
            tmp_path,
            """
            [[links]]
            group = "Fer"
            title = "Un lien"
            url = "https://exemple.fr"

            [[faq]]
            question = "Pourquoi ?"
            answer = "Parce que."
            """,
        )
    )
    assert resources == {
        "links": [{"group": "Fer", "title": "Un lien", "url": "https://exemple.fr", "description": ""}],
        "faq": [{"question": "Pourquoi ?", "answer": "Parce que."}],
    }


@pytest.mark.parametrize(
    "text, expected",
    [
        ('[[links]]\ngroup = "g"\ntitle = "t"\n', "url"),  # clé obligatoire manquante
        ('[[links]]\ngroup = "g"\ntitle = "t"\nurl = "exemple.fr"\n', "http"),  # pas un lien web
        ('[[faq]]\nquestion = "q"\nanswer = ""\n', "answer"),  # réponse vide
        ('[[faq]]\nquestion = "q"\nanswer = "r"\ncouleur = "rouge"\n', "clés inconnues"),
        ('[[faq]]\nquestion = 3\nanswer = "r"\n', "texte"),
        ('[[videos]]\ntitle = "t"\n', "blocs inconnus"),
    ],
)
def test_invalid_resources_are_rejected(tmp_path, text, expected):
    with pytest.raises(ConfigError, match=expected):
        load_resources(write_resources(tmp_path, text))


def test_goal_and_missing_reference(tmp_path):
    """Un nutriment peut être à limiter (goal = "max") ou sans repère (pas de bloc reference)."""
    extra = """
        [nutrients.sel]
        label = "Sel"
        unit = "g"
        group = "Minéraux"
        csv_column = "sel_g"
        goal = "max"
        [nutrients.sel.reference]
        homme = [[200, 5]]
        femme = [[200, 5]]

        [nutrients.fructose]
        label = "Fructose"
        unit = "g"
        group = "Minéraux"
        csv_column = "fructose_g"
    """
    cfg = load_config(write(tmp_path, VALID + extra))
    goals = {n["key"]: n["goal"] for n in cfg["nutrients"]}
    assert goals["fer"] == "min" and goals["sel"] == "max" and goals["fructose"] is None
    assert "fructose" not in cfg["references"] and cfg["references"]["sel"]["homme"] == [(200, 5)]
    with pytest.raises(ConfigError, match="goal"):
        load_config(write(tmp_path, VALID + extra + '        goal = "max"\n'))  # goal sans reference
    with pytest.raises(ConfigError, match="goal"):
        load_config(write(tmp_path, VALID + extra.replace('goal = "max"', 'goal = "plafond"')))


def test_groups_get_description_and_icon(tmp_path):
    cfg = load_config(write(tmp_path, '[groups."Minéraux"]\ndescription = "Fer et compagnie"\n' + VALID))
    assert cfg["groups"] == [{"name": "Minéraux", "description": "Fer et compagnie", "icon": "CATEGORY_OUTLINED"}]


def test_shipped_common_foods_exist_in_the_food_table():
    """Chaque ligne de config/aliments_courants.csv désigne un aliment de foods.csv, sous son nom."""
    import csv
    from pathlib import Path

    with open(Path(__file__).parent.parent / "foods.csv", newline="", encoding="utf-8") as f:
        names = {r["alim_code"]: r["aliment"] for r in csv.DictReader(f)}
    with open(Path(__file__).parent.parent / "config" / "aliments_courants.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    codes = load_common_foods()
    assert len(codes) > 150
    assert codes <= set(names), sorted(codes - set(names))
    assert all(names[r["alim_code"]] == r["aliment"] for r in rows)  # la colonne « aliment » est à jour


def test_common_foods_are_parsed_and_validated(tmp_path):
    path = tmp_path / "courants.csv"
    path.write_text('alim_code,aliment\n13039,"Pomme, crue"\n\n7000,Pain\n', encoding="utf-8")
    assert load_common_foods(path) == {"13039", "7000"}  # ligne vide ignorée
    path.write_text("alim_code,aliment\n13039,Pomme\n13039,Pomme\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="deux fois"):
        load_common_foods(path)
    path.write_text("alim_code,aliment\n,Pomme\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="alim_code manquant"):
        load_common_foods(path)
    path.write_text("code,aliment\n1,Pomme\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="colonnes manquantes"):
        load_common_foods(path)
    with pytest.raises(ConfigError, match="introuvable"):
        load_common_foods(tmp_path / "absent.csv")


def test_shipped_sizes_file_lists_every_size():
    """config/tailles.toml est valide et donne TOUTES les tailles : c'est la seule page à ouvrir
    pour en changer une (aucune n'est cachée dans le code)."""
    import tomllib
    from pathlib import Path

    assert load_sizes() is not None
    with open(Path(__file__).parent.parent / "config" / "tailles.toml", "rb") as f:
        shipped = tomllib.load(f)
    assert {s: set(v) for s, v in shipped.items()} == {s: set(v) for s, v in SIZE_DEFAULTS.items()}


@pytest.mark.parametrize(
    "content, expected",
    [
        ("[rings]\ndetail_size = 0\n", "> 0"),
        ("[rings]\ngap_vertical = -2\n", ">= 0"),
        ('[text]\nsmall = "12"\n', "nombre"),
        ("[text]\nsmal = 12\n", "clés inconnues"),
        ("[cercles]\nsize = 72\n", "sections inconnues"),
        ("[rings]\nrows_max = 1.5\n", "entier"),
        ("[rings]\nsize = 100\nsize_max = 80\n", "size_max"),
    ],
)
def test_invalid_sizes_are_rejected(tmp_path, content, expected):
    path = tmp_path / "tailles.toml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_sizes(path)


def test_missing_sizes_keep_their_default(tmp_path):
    path = tmp_path / "tailles.toml"
    path.write_text("[rings]\ndetail_size = 7\ngap_vertical = 0\n", encoding="utf-8")
    sizes = load_sizes(path)
    assert sizes["rings"]["detail_size"] == 7
    assert sizes["rings"]["gap_vertical"] == 0  # un espace peut être nul
    assert sizes["text"]["small"] == SIZE_DEFAULTS["text"]["small"]


def test_short_names_default_and_must_be_unique(tmp_path):
    shipped = load_config()["nutrients"]
    assert {n["key"]: n["short"] for n in shipped}["fer"] == "Fe"
    assert len({n["short"] for n in shipped}) == len(shipped)  # tous différents
    # sans « short » : les 3 premières lettres du label
    assert load_config(write(tmp_path, VALID))["nutrients"][0]["short"] == "Fer"
    other = VALID.replace("[nutrients.fer]", "[nutrients.fer2]").replace("fer_mg", "fer2_mg")
    other = other.replace("nutrients.fer.reference", "nutrients.fer2.reference")
    with pytest.raises(ConfigError, match="déjà pris"):
        load_config(write(tmp_path, VALID + other))
    with pytest.raises(ConfigError, match="short"):
        load_config(write(tmp_path, VALID.replace('label = "Fer"', 'label = "Fer"\nshort = ""')))


def test_shipped_colors_file_lists_every_color():
    """config/couleurs.toml est valide et donne TOUTES les couleurs (aucune n'est cachée dans le code)."""
    import tomllib
    from pathlib import Path

    assert load_colors(min_chart_colors=load_config()["app"]["compare_max_foods"])
    with open(Path(__file__).parent.parent / "config" / "couleurs.toml", "rb") as f:
        shipped = tomllib.load(f)
    assert {s: set(v) for s, v in shipped.items()} == {s: set(v) for s, v in COLOR_DEFAULTS.items()}


@pytest.mark.parametrize(
    "content, expected",
    [
        ('[status]\ndone = "vert"\n', "couleur attendue"),
        ('[status]\ndone = "#12345"\n', "couleur attendue"),
        ("[status]\ndone = 12\n", "couleur attendue"),
        ('[status]\nfini = "#43A047"\n', "clés inconnues"),
        ('[charts]\nfoods = ["primary"]\n', "RRGGBB"),
        ('[charts]\nfoods = ["#2a78d6"]\n', "une par aliment comparé"),
    ],
)
def test_invalid_colors_are_rejected(tmp_path, content, expected):
    path = tmp_path / "couleurs.toml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_colors(path, min_chart_colors=4)


def test_colors_accept_hex_with_alpha_theme_names_and_default_theme(tmp_path):
    path = tmp_path / "couleurs.toml"
    path.write_text('[theme]\nseed = ""\n[surfaces]\nbackdrop = "#33000000"\ncard = "primary_container"\n', "utf-8")
    colors = load_colors(path)
    assert colors["surfaces"]["backdrop"] == "#33000000"
    assert colors["surfaces"]["card"] == "primary_container"
    assert colors["status"]["done"] == COLOR_DEFAULTS["status"]["done"]  # absente : valeur par défaut
