"""Cercles de complétion de l'onglet Accueil.

- nutrient_ring / rings_grid : un petit cercle par nutriment suivi, avec dedans son nom court
  (« Fe », « B12 » : `short` dans config.toml) et la quantité du jour (ring_center), et dessous la
  part du repère (« 91% »). Peu de
  nutriments : une grille centrée aux lignes équilibrées (4 -> 2 + 2, 5 -> 3 + 2 : balanced_rows),
  dont les cercles rapetissent si besoin pour tenir dans la largeur de l'écran. Beaucoup (plus
  que per_row x rows_max) : une bande de rows_max lignes qui défile horizontalement, pour que les
  cercles ne repoussent pas le repas du jour hors de l'écran. Toucher un cercle appelle
  `on_click(nutriment)` : l'accueil ouvre alors le détail (ui/nutrient_detail.py).
- segmented_ring : un grand cercle dont la barre de progression est découpée en segments de
  couleur (un par aliment), utilisé par ce détail.

Réglages : tailles dans config/tailles.toml, section [rings] ; couleurs dans config/couleurs.toml,
[status] et [surfaces].
"""

from __future__ import annotations

import math
from typing import Callable

import flet as ft
import flet.canvas as cv

from nutrition import GOAL_MAX, STATUS_DONE, STATUS_OVER, intake_ratio, intake_status

from .style import COLOR_HINT, COLOR_MUTED, COLOR_TRACK, ICONS, SIZES, TEXT_SMALL, status_color
from .widgets import fmt

# Tailles : config/tailles.toml, section [rings] (voir les commentaires du fichier).
_RINGS = SIZES["rings"]
RING_SIZE = _RINGS["size"]  # beaucoup de nutriments suivis
RING_SIZE_MAX = _RINGS["size_max"]  # un seul nutriment suivi
RING_STROKE = _RINGS["stroke_width"]
RING_ROWS_MAX = _RINGS["rows_max"]  # au-delà, bande qui défile horizontalement
NAME_SIZE = _RINGS["name_size"]  # nom court, dans un cercle de RING_SIZE px ; en proportion au-delà
DETAIL_SIZE = _RINGS["detail_size"]  # « 366/300 mg », dans le cercle (idem)
PERCENT_SIZE = _RINGS["percent_size"]  # « 91% », sous le cercle
MIN_TEXT_SIZE = _RINGS["text_min"]  # un texte trop long n'est pas réduit en dessous
GAP_HORIZONTAL = _RINGS["gap_horizontal"]  # entre deux cercles d'une même ligne
GAP_VERTICAL = _RINGS["gap_vertical"]  # entre deux lignes de cercles (grille et bande qui défile)
PERCENT_GAP = _RINGS["percent_gap"]  # entre le cercle et le pourcentage dessous
MIN_RING_WIDTH = _RINGS["cell_min_width"]  # largeur minimale d'une case

# Mécanique (pas des réglages d'apparence) :
RINGS_PER_ROW = _RINGS["per_row"]  # cercles par ligne, au plus (lignes équilibrées : balanced_rows)
CELL_EXTRA = 24  # largeur d'une case au-delà du diamètre du cercle (trait qui déborde, marges)
CELL_MARGIN = 4  # marge à gauche et à droite du cercle, dans sa case (zone qui réagit au toucher)
CENTER_WIDTH = 0.92  # largeur utilisable dans le cercle, en fraction du diamètre intérieur
CHAR_WIDTH = 0.55  # largeur moyenne d'un caractère, en fraction de la taille de police (estimation)
NARROW_SPACE = "\u202f"  # espace fine insécable, entre un nombre et son unité : « 300 mg » plus court
TRACK_COLOR = COLOR_TRACK  # fond (« rail ») des cercles
SEGMENT_GAP = 2  # espace (px) entre deux segments du grand cercle, pour bien les distinguer


def ring_size_for(count: int) -> int:
    """Diamètre des cercles selon le nombre de nutriments suivis : très grand (jusqu'à
    RING_SIZE_MAX) s'il y en a peu, jusqu'au minimum RING_SIZE s'il y en a beaucoup — pour
    qu'un profil avec un seul nutriment lui laisse toute la place."""
    if count <= 1:
        return RING_SIZE_MAX
    size = round(RING_SIZE_MAX / count**0.5)
    return max(RING_SIZE, min(size, RING_SIZE_MAX))


def cell_width(size: int) -> int:
    """Largeur de la case d'un cercle de `size` px (cercle, trait qui déborde, marges)."""
    return max(MIN_RING_WIDTH, size + CELL_EXTRA)


def balanced_rows(count: int, per_row: int) -> list[int]:
    """Nombre de cercles par ligne : le moins de lignes possible (au plus `per_row` cercles chacune),
    remplies aussi également que possible, les plus remplies en haut. 4 -> [2, 2], 5 -> [3, 2],
    7 (4 par ligne) -> [4, 3]. Sans cela, la ligne se remplissait selon la largeur de l'écran :
    4 cercles donnaient 3 + 1 sur certains téléphones et 2 + 2 sur d'autres."""
    if count <= 0:
        return []
    rows = math.ceil(count / per_row)
    base, extra = divmod(count, rows)
    return [base + 1] * extra + [base] * (rows - extra)


def fitting_size(size: int, columns: int, width: float | None) -> int:
    """Diamètre au plus `size`, réduit pour que `columns` cases tiennent sur une ligne de `width`
    px (largeur inconnue : `size` tel quel). Jamais sous RING_SIZE : sur un écran vraiment trop
    étroit, la ligne passe alors à la ligne plutôt que d'avoir des cercles minuscules."""
    if not width or columns <= 0:
        return size
    cell = (width - (columns - 1) * GAP_HORIZONTAL) / columns
    return max(RING_SIZE, min(size, int(cell - CELL_EXTRA)))


def stroke_for(size: int) -> int:
    """Épaisseur du trait : proportionnelle au diamètre, jamais sous RING_STROKE."""
    return max(RING_STROKE, round(RING_STROKE * size / RING_SIZE))


def fit_size(text: str, width: float, size: float) -> int:
    """Taille de police pour que `text` tienne sur `width` px, sans dépasser `size` (une espace
    fine compte pour un demi-caractère)."""
    chars = max(len(text) - text.count(NARROW_SPACE) / 2, 1)
    return max(MIN_TEXT_SIZE, round(min(size, width / (chars * CHAR_WIDTH))))


def quantity_text(amount: float, unit: str) -> str:
    """« 17.8 g » (espace fine : plus court)."""
    return f"{fmt(amount)}{NARROW_SPACE}{unit}"


def center_lines(
    nutrient: dict, ratio: float | None, amount: float, reference: float | None
) -> list[tuple[str, float]]:
    """Les deux lignes écrites dans le cercle, avec leur taille de police (pour un cercle de
    RING_SIZE px) : le nom court (« Fe ») puis la quantité du jour et le repère (« 366/300 mg »,
    « 1.7/5 g max » pour un maximum, « sans repère » s'il n'y en a pas : la quantité est alors
    sous le cercle, à la place du pourcentage)."""
    if ratio is None:
        detail = "sans repère"
    else:
        suffix = f"{NARROW_SPACE}max" if nutrient["goal"] == GOAL_MAX else ""
        detail = f"{fmt(amount)}/{quantity_text(reference, nutrient['unit'])}{suffix}"
    return [(nutrient["short"], NAME_SIZE), (detail, DETAIL_SIZE)]


def headline(nutrient: dict, ratio: float | None, amount: float) -> str:
    """Le chiffre sous le cercle : la part du repère (« 91% »), ou la quantité du jour pour un
    nutriment sans repère (« 17.8 g »)."""
    return quantity_text(amount, nutrient["unit"]) if ratio is None else f"{ratio * 100:.0f}%"


def ring_center(lines: list[tuple[str, float]], size: int, inner: float) -> ft.Control:
    """Contenu d'un cercle de `size` px (`inner` = son diamètre intérieur) : la première ligne en
    gras, la suivante en gris. Les tailles de `lines` valent pour un cercle de
    RING_SIZE px : elles grandissent en proportion, et rapetissent si le texte ne tient pas."""
    width = inner * CENTER_WIDTH
    scale = size / RING_SIZE
    return ft.Column(
        [
            ft.Text(
                text,
                size=fit_size(text, width, base * scale),
                weight=ft.FontWeight.BOLD if i == 0 else None,
                color=None if i == 0 else COLOR_MUTED,
                no_wrap=True,
            )
            for i, (text, base) in enumerate(lines)
        ],
        spacing=0,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )


def nutrient_ring(
    nutrient: dict,
    amount: float,
    reference: float | None,
    size: int,
    on_click: Callable[[dict], None] | None = None,
) -> ft.Control:
    """Un cercle de la grille, selon le repère du nutriment (nutrition.intake_status) :
    - apport à atteindre : la progression, orange puis verte une fois atteint (pourcentage en vert) ;
    - maximum à ne pas dépasser : la part du maximum déjà consommée, puis tout rouge au-delà ;
    - sans repère : un cercle vide, et la quantité du jour dessous.
    Dans le cercle : le nom court et la quantité / le repère (center_lines) ; dessous : headline."""
    status = intake_status(nutrient, amount, reference)
    ratio = intake_ratio(amount, reference)
    color = status_color(status)
    filled = 1.0 if status == STATUS_OVER else min(ratio or 0.0, 1.0)
    stroke = stroke_for(size)
    headline_color = color if status in (STATUS_DONE, STATUS_OVER) else None  # atteint / dépassé
    center = ring_center(center_lines(nutrient, ratio, amount, reference), size, size - 2 * stroke)
    ring = ft.Stack(
        [
            ft.ProgressRing(
                value=filled,
                stroke_width=stroke,
                width=size,
                height=size,
                color=color,
                bgcolor=TRACK_COLOR,
            ),
            ft.Container(center, width=size, height=size, alignment=ft.Alignment.CENTER),
        ],
        width=size,
        height=size,
    )
    return ft.Container(
        ft.Column(
            [
                ring,
                ft.Container(height=stroke // 2 + PERCENT_GAP),  # le trait déborde aussi sous le cercle
                ft.Text(
                    headline(nutrient, ratio, amount),
                    weight=ft.FontWeight.BOLD,
                    size=PERCENT_SIZE,
                    color=headline_color,
                    no_wrap=True,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        ),
        width=cell_width(size),
        # Le trait du cercle déborde de moitié autour de son carré : sans cette marge, le bord
        # arrondi de la case (qui découpe ce qui dépasse) rognerait le cercle. Rien de plus en
        # haut et en bas : l'espace entre deux lignes de cercles est GAP_VERTICAL, et lui seul.
        padding=ft.Padding.only(left=stroke // 2 + CELL_MARGIN, right=stroke // 2 + CELL_MARGIN, top=stroke // 2),
        border_radius=12,
        ink=on_click is not None,
        on_click=(lambda e: on_click(nutrient)) if on_click else None,
        tooltip=f"{nutrient['label']} : voir le détail" if on_click else nutrient["label"],  # nom complet
    )


def rings_grid(
    nutrients: list[dict],
    totals: dict[str, float],
    recommended: dict[str, float | None],
    on_click: Callable[[dict], None] | None = None,
    width: float | None = None,
) -> ft.Control:
    """Les cercles de l'accueil : grille centrée aux lignes équilibrées (balanced_rows) s'ils tiennent
    sur RING_ROWS_MAX lignes, sinon bande qui défile horizontalement (rings_strip). `width` : largeur
    disponible (px), pour que la ligne la plus remplie tienne ; None = inconnue."""
    count = len(nutrients)
    if count > RINGS_PER_ROW * RING_ROWS_MAX:
        size = ring_size_for(count)
        rings = [nutrient_ring(n, totals[n["key"]], recommended[n["key"]], size, on_click) for n in nutrients]
        return rings_strip(rings, RING_ROWS_MAX)
    rows = balanced_rows(count, RINGS_PER_ROW)
    size = fitting_size(ring_size_for(count), max(rows, default=1), width)
    rings = [nutrient_ring(n, totals[n["key"]], recommended[n["key"]], size, on_click) for n in nutrients]
    lines, start = [], 0
    for length in rows:
        # wrap=True : filet de sécurité si l'écran est plus étroit que prévu (la ligne se coupe
        # au lieu de déborder à droite).
        lines.append(
            ft.Row(
                rings[start : start + length],
                wrap=True,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=GAP_HORIZONTAL,
                run_spacing=GAP_VERTICAL,
            )
        )
        start += length
    return ft.Container(
        ft.Column(lines, spacing=GAP_VERTICAL, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        alignment=ft.Alignment.TOP_CENTER,  # centrée dans la largeur de l'écran
    )


def rings_strip(rings: list[ft.Control], rows: int) -> ft.Control:
    """Bande de `rows` lignes qui défile horizontalement. Les cercles sont rangés colonne par
    colonne (1 et 2 dans la première colonne, 3 et 4 dans la deuxième...) : les premiers
    nutriments de la liste sont donc tous visibles sans faire défiler. La colonne coupée au bord
    droit, et une ligne d'aide dessous, montrent qu'il y en a d'autres."""
    columns = [ft.Column(rings[i : i + rows], spacing=GAP_VERTICAL) for i in range(0, len(rings), rows)]
    return ft.Column(
        [
            ft.Row(
                columns,
                scroll=ft.ScrollMode.AUTO,
                spacing=GAP_HORIZONTAL,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            ft.Row(
                [
                    ft.Text("Fais glisser pour voir tous les nutriments", size=TEXT_SMALL, color=COLOR_HINT),
                    ft.Icon(ft.Icons.SWIPE_LEFT_OUTLINED, size=ICONS["hint"], color=COLOR_HINT),
                ],
                alignment=ft.MainAxisAlignment.END,
                spacing=4,
            ),
        ],
        spacing=2,
    )


def segmented_ring(segments: list[tuple[float, str]], size: int, center: ft.Control | None = None) -> ft.Control:
    """Grand cercle dont la progression est une suite de segments colorés, dans l'ordre, en partant
    du haut et dans le sens des aiguilles d'une montre : `segments` = [(fraction du tour, couleur)].
    La somme des fractions (au plus 1) est la progression totale ; le reste du tour montre le rail."""
    stroke = stroke_for(size)
    inset = stroke / 2  # le trait est centré sur le cercle : on le rentre pour qu'il ne soit pas coupé
    box = {"x": inset, "y": inset, "width": size - stroke, "height": size - stroke}
    radius = (size - stroke) / 2
    gap = SEGMENT_GAP / radius if len(segments) > 1 else 0.0  # en radians

    def arc(start: float, sweep: float, color: str) -> cv.Arc:
        paint = ft.Paint(stroke_width=stroke, style=ft.PaintingStyle.STROKE, color=color)
        return cv.Arc(**box, start_angle=start, sweep_angle=sweep, use_center=False, paint=paint)

    shapes: list[cv.Shape] = [arc(0, 2 * math.pi, TRACK_COLOR)]
    start = -math.pi / 2  # midi
    for fraction, color in segments:
        sweep = 2 * math.pi * min(fraction, 1.0)
        if sweep > gap:
            shapes.append(arc(start + gap / 2, sweep - gap, color))
        start += sweep
    return ft.Stack(
        [
            cv.Canvas(shapes, width=size, height=size),
            ft.Container(center, width=size, height=size, alignment=ft.Alignment.CENTER),
        ],
        width=size,
        height=size,
    )
