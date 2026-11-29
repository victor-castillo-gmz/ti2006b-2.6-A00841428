"""Estilo visual único para todas las gráficas estáticas (docs, reporte, notebooks).

Paleta categórica validada (orden fijo, nunca ciclado), secuencial de un solo tono
y colores de estado reservados. Las gráficas de la app web usan los mismos hex.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import config  # noqa: E402

CATEGORICA = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SECUENCIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
ESTADO = {"bueno": "#0ca30c", "alerta": "#fab219", "serio": "#ec835a", "critico": "#d03b3b"}
NEUTRO = "#b8b7b1"
TEXTO = "#0b0b0b"
TEXTO_2 = "#52514e"
SUPERFICIE = "#fcfcfb"
GRID = "#e6e5e0"

# Color fijo por país (sigue a la entidad, no al rango).
COLOR_PAIS = {"México": CATEGORICA[0], "Colombia": CATEGORICA[1], "Guatemala": CATEGORICA[2]}


def setup() -> None:
    plt.rcParams.update({
        "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE, "savefig.facecolor": SUPERFICIE,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXTO_2, "axes.titlecolor": TEXTO,
        "axes.titlesize": 12, "axes.titleweight": "semibold", "axes.titlelocation": "left",
        "axes.labelsize": 10, "xtick.color": TEXTO_2, "ytick.color": TEXTO_2,
        "xtick.labelsize": 9, "ytick.labelsize": 9, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "axes.prop_cycle": matplotlib.cycler(color=CATEGORICA), "lines.linewidth": 2.0,
        "legend.frameon": False, "legend.fontsize": 9, "font.family": "DejaVu Sans", "figure.dpi": 110,
    })


def save(fig, name: str, folder: Path | None = None) -> Path:
    folder = folder or config.DOCS_IMG
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    return path


def fmt_mxn(x: float) -> str:
    if abs(x) >= 1e9:
        return f"${x/1e9:,.2f} mil M"
    if abs(x) >= 1e6:
        return f"${x/1e6:,.1f} M"
    if abs(x) >= 1e3:
        return f"${x/1e3:,.0f} k"
    return f"${x:,.0f}"


setup()
