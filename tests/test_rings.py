"""Tests de la disposition des cercles de l'accueil (ui/rings.py) : lignes équilibrées."""

import pytest

from ui.rings import CELL_EXTRA, GAP_HORIZONTAL, RING_SIZE, balanced_rows, fitting_size


@pytest.mark.parametrize(
    "count, per_row, expected",
    [
        (0, 3, []),
        (1, 3, [1]),
        (3, 3, [3]),
        (4, 3, [2, 2]),  # un carré, quelle que soit la largeur de l'écran (et non 3 + 1)
        (5, 3, [3, 2]),
        (6, 3, [3, 3]),
        (7, 4, [4, 3]),
        (9, 4, [3, 3, 3]),
    ],
)
def test_balanced_rows(count, per_row, expected):
    assert balanced_rows(count, per_row) == expected


def test_fitting_size_shrinks_rings_to_fit_the_screen():
    assert fitting_size(100, 3, None) == 100  # largeur inconnue : inchangé
    assert fitting_size(100, 2, 1000) == 100  # assez de place : inchangé
    size = fitting_size(100, 3, 330)  # petit téléphone : 3 cases doivent tenir
    assert 3 * (size + CELL_EXTRA) + 2 * GAP_HORIZONTAL <= 330
    assert fitting_size(100, 3, 100) == RING_SIZE  # jamais sous le minimum
