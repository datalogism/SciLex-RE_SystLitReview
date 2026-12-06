"""One graphic chart for every figure of the article.

Usage, right after importing pyplot:

    import sys; from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import figstyle; figstyle.apply()

Palette (warm, assigned by role, not by order):
    MAIN   #E07B00  orange           main series / highlighted value
    REF    #5E5852  dark warm grey    reference, baseline, "first version"
    S2     #D9A900  mustard           2nd series
    S3     #9C3F00  brown-orange      3rd series / strongest level
    OTHER  #A8A096  light warm grey   "others", context, not coded
    S4     #7D6200  dark ochre        4th series
Ink and structure: INK (text), INK2 (secondary text), MUTED (axes, notes), GRID, SHADE (background bands).
"""

from __future__ import annotations

MAIN, REF, S2, S3, OTHER, S4 = "#E07B00", "#5E5852", "#D9A900", "#9C3F00", "#A8A096", "#7D6200"
CATEGORICAL = [MAIN, REF, S2, S3, S4, OTHER]
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
SHADE, SHADE2, LIGHT = "#F6EEE4", "#F3F2EF", "#C9C3BA"

# Tints of the palette, for boxes and large areas (face, edge)
TINT = {"main": ("#FBE3C7", MAIN), "ref": ("#E2DFDB", REF), "s2": ("#F7ECC2", S2), "s3": ("#EDD5C4", S3),
        "s4": ("#EAE3C7", S4), "other": ("#F0EEEA", OTHER), "none": ("#FFFFFF", LIGHT)}


def alpha_cmap():
    """Sequential map for agreement values (low = light grey, high = dark brown-orange)."""
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("warm_alpha", ["#D6D0C7", "#F2C99A", MAIN, S3])


def apply(base_size: float | None = None) -> None:
    import matplotlib as mpl
    rc = {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "text.color": INK, "axes.labelcolor": INK, "axes.titlecolor": INK,
        "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
        "xtick.color": INK2, "ytick.color": INK2, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": False, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.prop_cycle": mpl.cycler(color=CATEGORICAL),
        "legend.frameon": False,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "pdf.fonttype": 42,
    }
    if base_size:
        rc["font.size"] = base_size
    mpl.rcParams.update(rc)


# Old colours of the scripts -> palette (used once to migrate the scripts; kept for reference)
MIGRATION = {
    # categorical slots of the blue/orange/green palette
    "#2a78d6": MAIN, "#eb6834": S2, "#1baf7a": S3, "#6250d6": S4,
    # first version vs added, and their tints
    "#1a7a3a": REF, "#2c7fb8": MAIN, "#74c476": MUTED, "#a1d99b": OTHER, "#c7e9c0": "#D6D0C7", "#bdd7e7": "#F2C99A",
    # accepted / corrected / rejected, thresholds, misc
    "#fd8d3c": MAIN, "#cb181d": S3, "#4f81bd": S2, "#1f3b5a": S3, "#d95f02": S2, "#7570b3": S4,
    "#c6dbf3": "#FBE3C7", "#7fb0e8": "#F2C99A",
    # inks and greys
    "#0b0b0b": INK, "#222222": INK, "#333333": INK, "#2b2b2b": INK, "#52514e": INK2, "#444444": INK2, "#555555": INK2,
    "#8a8984": MUTED, "#6b6b6b": MUTED, "#8a8580": MUTED, "#e4e3df": GRID, "#dddddd": GRID, "#e3dfda": GRID,
    "#c3c2b7": LIGHT, "#b9b8b2": LIGHT, "#bbbbbb": LIGHT, "#bdbdbd": LIGHT, "#9e9e9e": OTHER, "#f4f3f0": SHADE2,
}
