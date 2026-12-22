"""One calm chart style for the whole course. Colours stay readable for colour-blind people."""

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
YELLOW, MAGENTA, GREEN = "#f2a600", "#ee7fac", "#008a17"
VIOLET, RED, GREY = "#6a4ce2", "#ec4647", "#b5b5b5"


def use_course_style() -> None:
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "figure.figsize": (7.5, 3.8),
            "figure.dpi": 110,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#b5b5b5",
            "axes.labelcolor": "#666666",
            "axes.titlelocation": "left",
            "axes.titleweight": "bold",
            "axes.titlesize": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "axes.prop_cycle": mpl.cycler(
                color=[BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
            ),
            "grid.color": "#ececec",
            "text.color": "#191919",
            "xtick.color": "#666666",
            "ytick.color": "#666666",
            "lines.linewidth": 2,
            "legend.frameon": False,
        }
    )
