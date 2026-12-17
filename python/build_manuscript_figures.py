from __future__ import annotations

import csv
import json
import math
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from matplotlib.colors import PowerNorm
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, PathPatch, Patch
from matplotlib.path import Path as MplPath
from matplotlib.ticker import ScalarFormatter
from scipy.io import loadmat


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent

RAW_MATRIX_DIR = Path(
    os.environ.get("CCP_MTE_RESULT_DIR", REPO_ROOT / "data" / "mte_results")
)
RESULT_DIR = REPO_ROOT / "reference_results" / "resultNEW"
NODE_RESULT = RESULT_DIR / "node_result.xlsx"
EDGE_RESULT = RESULT_DIR / "edge_result.xlsx"
GLOBAL_RESULT = RESULT_DIR / "GE_result.xlsx"
CLASSIFICATION_DELTA = (
    REPO_ROOT / "reference_results" / "classification" / "delta_results.xlsx"
)
FIGURE_OUTPUT_DIR = Path(
    os.environ.get("CCP_FIGURE_OUTPUT_DIR", REPO_ROOT / "figures" / "generated")
)
DATA_OUTPUT_DIR = REPO_ROOT / "reference_outputs"
DOCX_EN = REPO_ROOT / "outputs" / "unused_manuscript.docx"
DOCX_CN = REPO_ROOT / "outputs" / "unused_manuscript_cn.docx"

POSTURES = [
    ("sit", "Sit", "Sitting"),
    ("sta", "Stand", "Standing"),
    ("sup", "Supine", "Supine"),
    ("tilt", "Tilt", "80° tilt"),
]
POSTURE_SHORT = {key: short for key, short, _ in POSTURES}
POSTURE_LONG = {key: long for key, _, long in POSTURES}
POSTURE_COLORS = {
    "Sit": "#9ECAE1",
    "Stand": "#3182BD",
    "Supine": "#A1D99B",
    "Tilt": "#31A354",
}
GROUP_COLORS = {"Healthy": "#9ECAE1", "Stroke": "#2171B5"}
MODEL_ORDER = [
    "LogisticRegression",
    "KNN",
    "RandomForest",
    "SVM_RBF",
    "GradientBoosting",
    "AdaBoost",
    "MLP",
    "GaussianNB",
]
MODEL_LABELS = {
    "LogisticRegression": "LR",
    "KNN": "KNN",
    "RandomForest": "RF",
    "SVM_RBF": "SVM",
    "GradientBoosting": "GBDT",
    "AdaBoost": "AdaBoost",
    "MLP": "MLP",
    "GaussianNB": "GNB",
}
TASK_ORDER = [
    ("All_Postures", "All"),
    ("Posture_sit", "Sit"),
    ("Posture_sta", "Stand"),
    ("Posture_sup", "Supine"),
    ("Posture_tilt", "Tilt"),
]
TASK_COLORS = {
    "All": "#A6CEE3",
    "Sit": "#1F78B4",
    "Stand": "#B2DF8A",
    "Supine": "#33A02C",
    "Tilt": "#FB9A99",
}

NODE_IDS = [1, 2, 3, 4]
NODE_NAMES = {1: "ECG", 2: "ABP", 3: "MCA", 4: "RA"}
EDGE_IDS = ["1_2", "1_34", "1_5", "2_34", "2_5", "34_5"]
EDGE_NAMES = {
    "1_2": "ECG–ABP",
    "1_34": "ECG–MCA",
    "1_5": "ECG–RA",
    "2_34": "ABP–MCA",
    "2_5": "ABP–RA",
    "34_5": "MCA–RA",
}
EDGE_ID_FROM_LABEL = {
    "ECG_ABP": "1_2",
    "ECG_MCA": "1_34",
    "ECG_RA": "1_5",
    "ABP_MCA": "2_34",
    "ABP_RA": "2_5",
    "MCA_RA": "34_5",
}
GLOBAL_METRICS = [
    ("charpath_lambda", "L", "Characteristic path length"),
    ("efficiency_wei_global", "E_glob", "Global efficiency"),
    ("clustering_coef_wd_mean", "C", "Clustering coefficient"),
    ("efficiency_wei_local_mean", "E_loc", "Local efficiency"),
    ("modularity_Q", "Q", "Modularity"),
    ("strength_per_edge", "S_link", "Mean edge strength"),
]
GLOBAL_METRIC_KEYS = [item[0] for item in GLOBAL_METRICS]
POSTURE_PAIRS = [
    ("sit", "sta"),
    ("sit", "sup"),
    ("sit", "tilt"),
    ("sta", "sup"),
    ("sta", "tilt"),
    ("sup", "tilt"),
]

# These labels are transcribed from the original manuscript figures. They are
# retained where the original figure used an earlier significance calculation.
ORIGINAL_NODE_GROUP_STARS = {1: "*", 2: "**", 3: "*", 4: ""}
ORIGINAL_NODE_POSTURE_STARS = {
    1: {"sit": "", "sta": "*", "sup": "*", "tilt": "*"},
    2: {"sit": "**", "sta": "*", "sup": "*", "tilt": "**"},
    3: {"sit": "**", "sta": "*", "sup": "", "tilt": "*"},
    4: {"sit": "", "sta": "", "sup": "", "tilt": ""},
}
ORIGINAL_EDGE_GROUP_STARS = {
    "1_2": "*",
    "1_34": "*",
    "1_5": "",
    "2_34": "",
    "2_5": "***",
    "34_5": "***",
}
ORIGINAL_GLOBAL_POSTURE_STARS = {
    "charpath_lambda": {"sit": "*", "sta": "*", "sup": "", "tilt": "*"},
    "efficiency_wei_global": {"sit": "*", "sta": "*", "sup": "", "tilt": "**"},
    "clustering_coef_wd_mean": {"sit": "*", "sta": "*", "sup": "", "tilt": "*"},
    "efficiency_wei_local_mean": {"sit": "*", "sta": "*", "sup": "", "tilt": "*"},
    "modularity_Q": {"sit": "*", "sta": "*", "sup": "*", "tilt": "*"},
    "strength_per_edge": {"sit": "**", "sta": "**", "sup": "**", "tilt": "**"},
}


@dataclass(frozen=True)
class StatCell:
    mean: float
    std: float


@dataclass(frozen=True)
class GroupComparison:
    healthy: StatCell
    stroke: StatCell
    p_healthy_gt_stroke: float
    p_healthy_lt_stroke: float

    @property
    def p_significant(self) -> float:
        return min(self.p_healthy_gt_stroke, self.p_healthy_lt_stroke)


def natural_key(value: str) -> tuple[Any, ...]:
    return tuple(
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", value)
    )


def configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 8.0,
            "axes.titlesize": 9.0,
            "axes.labelsize": 8.5,
            "xtick.labelsize": 7.4,
            "ytick.labelsize": 7.2,
            "legend.fontsize": 7.0,
            "axes.linewidth": 0.75,
            "xtick.major.width": 0.7,
            "ytick.major.width": 0.7,
            "xtick.major.size": 2.6,
            "ytick.major.size": 2.6,
            "errorbar.capsize": 2.1,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "savefig.facecolor": "white",
        }
    )


def workbook_records(path: Path, sheet_name: str) -> list[dict[str, Any]]:
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    worksheet = workbook[sheet_name]
    rows = worksheet.iter_rows(values_only=True)
    headers = [str(value) if value is not None else "" for value in next(rows)]
    records: list[dict[str, Any]] = []
    for row in rows:
        if not any(value is not None for value in row):
            continue
        record: dict[str, Any] = {}
        for index, value in enumerate(row):
            key = headers[index]
            if key and key not in record:
                record[key] = value
        records.append(record)
    return records


def finite_float(value: Any) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite source value: {value!r}")
    return result


def is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def load_node_results() -> tuple[
    dict[int, StatCell],
    dict[int, dict[str, StatCell]],
    dict[int, dict[str, float]],
    dict[int, dict[str, float]],
    dict[int, dict[str, GroupComparison]],
]:
    group_rows = workbook_records(NODE_RESULT, "Group_NoPosture")
    posture_rows = workbook_records(NODE_RESULT, "Posture_All")
    posture_group_rows = workbook_records(NODE_RESULT, "Sheet1")

    group = {
        int(row["NodeID"]): GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
        for row in group_rows
        if row.get("NodeID") is not None
        and all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        )
    }

    posture: dict[int, dict[str, StatCell]] = {}
    posture_p: dict[int, dict[str, float]] = {}
    for row in posture_rows:
        node_id = int(row["NodeID"])
        if not all(
            is_finite_number(row.get(f"Mean_{key}"))
            and is_finite_number(row.get(f"Std_{key}"))
            for key, _, _ in POSTURES
        ):
            continue
        posture[node_id] = {
            key: StatCell(float(row[f"Mean_{key}"]), float(row[f"Std_{key}"]))
            for key, _, _ in POSTURES
        }
        posture_p[node_id] = {
            f"{left}_{right}": float(row[f"p_signrank_{left}_vs_{right}"])
            for left, right in POSTURE_PAIRS
        }

    posture_group: dict[int, dict[str, GroupComparison]] = {
        node_id: {} for node_id in NODE_IDS
    }
    posture_key_map = {
        "Sit": "sit",
        "Stand": "sta",
        "Supine": "sup",
        "Tilt": "tilt",
    }
    for row in posture_group_rows:
        posture_name = row.get("Posture")
        node_id = row.get("NodeID")
        if posture_name not in posture_key_map or node_id is None:
            continue
        if not all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        ):
            continue
        posture_group[int(node_id)][posture_key_map[posture_name]] = GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
    return group, posture, posture_p, {}, posture_group


def load_edge_results() -> tuple[
    dict[str, GroupComparison],
    dict[str, dict[str, StatCell]],
    dict[str, dict[str, float]],
    dict[str, dict[str, GroupComparison]],
]:
    group_rows = workbook_records(EDGE_RESULT, "Group_NoPosture")
    posture_rows = workbook_records(EDGE_RESULT, "Posture_All")
    posture_group_rows = workbook_records(EDGE_RESULT, "Group_By_Posture")

    group = {
        str(row["EdgePair"]): GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
        for row in group_rows
        if row.get("EdgePair") is not None
        and all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        )
    }

    posture: dict[str, dict[str, StatCell]] = {}
    posture_p: dict[str, dict[str, float]] = {}
    for row in posture_rows:
        edge_id = str(row["EdgePair"])
        if not all(
            is_finite_number(row.get(f"Mean_{key}"))
            and is_finite_number(row.get(f"Std_{key}"))
            for key, _, _ in POSTURES
        ):
            continue
        posture[edge_id] = {
            key: StatCell(float(row[f"Mean_{key}"]), float(row[f"Std_{key}"]))
            for key, _, _ in POSTURES
        }
        posture_p[edge_id] = {
            f"{left}_{right}": float(row[f"p_signrank_{left}_vs_{right}"])
            for left, right in POSTURE_PAIRS
        }

    posture_group: dict[str, dict[str, GroupComparison]] = {
        edge_id: {} for edge_id in EDGE_IDS
    }
    for row in posture_group_rows:
        edge_value = row.get("EdgePair")
        edge_id = EDGE_ID_FROM_LABEL.get(str(edge_value), edge_value)
        posture_key = row.get("Posture")
        if edge_id not in EDGE_IDS or posture_key not in POSTURE_SHORT:
            continue
        if not all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        ):
            continue
        posture_group[str(edge_id)][str(posture_key)] = GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
    return group, posture, posture_p, posture_group


def load_global_results() -> tuple[
    dict[str, GroupComparison],
    dict[str, dict[str, StatCell]],
    dict[str, dict[str, float]],
    dict[str, dict[str, GroupComparison]],
]:
    group_rows = workbook_records(GLOBAL_RESULT, "Group_NoPosture")
    posture_rows = workbook_records(GLOBAL_RESULT, "Posture_All")
    posture_group_rows = workbook_records(GLOBAL_RESULT, "Sheet1")

    group = {
        str(row["Metric"]): GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
        for row in group_rows
        if row.get("Metric") is not None
        and all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        )
    }

    posture: dict[str, dict[str, StatCell]] = {}
    posture_p: dict[str, dict[str, float]] = {}
    for row in posture_rows:
        metric = str(row["Metric"])
        if not all(
            is_finite_number(row.get(f"Mean_{key}"))
            and is_finite_number(row.get(f"Std_{key}"))
            for key, _, _ in POSTURES
        ):
            continue
        posture[metric] = {
            key: StatCell(float(row[f"Mean_{key}"]), float(row[f"Std_{key}"]))
            for key, _, _ in POSTURES
        }
        posture_p[metric] = {
            f"{left}_{right}": float(row[f"p_signrank_{left}_vs_{right}"])
            for left, right in POSTURE_PAIRS
        }

    posture_group: dict[str, dict[str, GroupComparison]] = {
        metric: {} for metric in GLOBAL_METRIC_KEYS
    }
    posture_name_map = {
        "sit": "sit",
        "sta": "sta",
        "stand": "sta",
        "sup": "sup",
        "supine": "sup",
        "tilt": "tilt",
    }
    for row in posture_group_rows:
        metric = row.get("Metric")
        posture_name = row.get("Posture")
        if metric not in GLOBAL_METRIC_KEYS or posture_name is None:
            continue
        posture_key = posture_name_map.get(str(posture_name).lower())
        if posture_key is None:
            continue
        if not all(
            is_finite_number(row.get(key))
            for key in (
                "Mean_Healthy",
                "Std_Healthy",
                "Mean_Stroke",
                "Std_Stroke",
                "p_Healthy_gt_Stroke",
                "p_Healthy_lt_Stroke",
            )
        ):
            continue
        posture_group[str(metric)][posture_key] = GroupComparison(
            healthy=StatCell(float(row["Mean_Healthy"]), float(row["Std_Healthy"])),
            stroke=StatCell(float(row["Mean_Stroke"]), float(row["Std_Stroke"])),
            p_healthy_gt_stroke=float(row["p_Healthy_gt_Stroke"]),
            p_healthy_lt_stroke=float(row["p_Healthy_lt_Stroke"]),
        )
    return group, posture, posture_p, posture_group


def load_classification_delta() -> dict[tuple[str, str], dict[str, float]]:
    rows = workbook_records(CLASSIFICATION_DELTA, "Sheet1")
    data: dict[tuple[str, str], dict[str, float]] = {}
    for row in rows:
        task = row.get("Task")
        model = row.get("Model")
        if task is None or model is None:
            continue
        metric_keys = (
            "Accuracy_mean",
            "AUC_mean",
            "F1_mean",
            "Precision_mean",
            "Recall_mean",
        )
        if not all(is_finite_number(row.get(key)) for key in metric_keys):
            continue
        data[(str(task), str(model))] = {
            "Accuracy": float(row["Accuracy_mean"]),
            "AUC": float(row["AUC_mean"]),
            "F1": float(row["F1_mean"]),
            "Precision": float(row["Precision_mean"]),
            "Recall": float(row["Recall_mean"]),
        }
    return data


def save_figure(fig: plt.Figure, stem: str) -> None:
    FIGURE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    png_path = FIGURE_OUTPUT_DIR / f"{stem}.png"
    pdf_path = FIGURE_OUTPUT_DIR / f"{stem}.pdf"
    svg_path = FIGURE_OUTPUT_DIR / f"{stem}.svg"
    fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.025)
    fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.025)
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.025)
    plt.close(fig)


def panel_label(ax: plt.Axes, label: str, x: float = -0.15, y: float = 1.08) -> None:
    ax.text(
        x,
        y,
        f"({label})",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=9.2,
        fontweight="bold",
        clip_on=False,
    )


def style_axis(ax: plt.Axes, grid_axis: str | None = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid_axis:
        ax.grid(axis=grid_axis, color="#D9D9D9", linewidth=0.45, zorder=0)
        ax.set_axisbelow(True)


def star_text(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return ""


def significance_bracket(
    ax: plt.Axes,
    x1: float,
    x2: float,
    y: float,
    height: float,
    stars: str,
    fontsize: float = 6.5,
) -> None:
    if not stars:
        return
    ax.plot(
        [x1, x1, x2, x2],
        [y, y + height, y + height, y],
        color="#404040",
        linewidth=0.62,
        clip_on=False,
        zorder=20,
    )
    ax.text(
        (x1 + x2) / 2,
        y + height * 1.05,
        stars,
        ha="center",
        va="bottom",
        fontsize=fontsize,
        color="#202020",
        clip_on=False,
        zorder=21,
    )


def expand_ylim_for_brackets(ax: plt.Axes, top: float, base: float = 1.0) -> None:
    lower, upper = ax.get_ylim()
    needed = top * 1.02 if lower >= 0 else top * 1.03
    if needed > upper:
        ax.set_ylim(lower, needed)


def assign_bracket_levels(
    significant: list[tuple[int, int, int, float, str]]
) -> list[tuple[int, int, int, float, str, int]]:
    """Assign overlapping intervals to separate vertical levels."""
    ordered = sorted(significant, key=lambda item: (item[0], item[1], item[2]))
    occupied: list[list[tuple[int, int]]] = []
    assigned: list[tuple[int, int, int, float, str, int]] = []
    for span, left_index, right_index, top, stars in ordered:
        level = 0
        while level < len(occupied) and any(
            not (right_index < existing_left or left_index > existing_right)
            for existing_left, existing_right in occupied[level]
        ):
            level += 1
        if level == len(occupied):
            occupied.append([])
        occupied[level].append((left_index, right_index))
        assigned.append((span, left_index, right_index, top, stars, level))
    return assigned


def add_group_stars(
    ax: plt.Axes,
    positions: Iterable[float],
    comparisons: Iterable[GroupComparison],
    bar_width: float,
    bracket_scale: float = 0.03,
) -> None:
    y_span = ax.get_ylim()[1] - ax.get_ylim()[0]
    for index, (position, comparison) in enumerate(
        zip(positions, comparisons, strict=True)
    ):
        stars = star_text(comparison.p_significant)
        if not stars:
            continue
        top = max(
            comparison.healthy.mean + comparison.healthy.std,
            comparison.stroke.mean + comparison.stroke.std,
        )
        base = top + y_span * (0.025 + 0.045 * (index % 2))
        significance_bracket(
            ax,
            position - bar_width / 2,
            position + bar_width / 2,
            base,
            y_span * bracket_scale,
            stars,
        )


def add_posture_comparison_brackets(
    ax: plt.Axes,
    group_centers: list[float],
    posture_offsets: list[float],
    cells: dict[str, StatCell],
    p_values: dict[str, float],
    bracket_height: float,
) -> None:
    lower, upper = ax.get_ylim()
    y_span = upper - lower
    significant = []
    posture_keys = [key for key, _, _ in POSTURES]
    for left, right in POSTURE_PAIRS:
        p_value = p_values[f"{left}_{right}"]
        stars = star_text(p_value)
        if not stars:
            continue
        left_index = posture_keys.index(left)
        right_index = posture_keys.index(right)
        top = max(
            cells[left].mean + cells[left].std,
            cells[right].mean + cells[right].std,
        )
        significant.append(
            (
                abs(right_index - left_index),
                left_index,
                right_index,
                top,
                stars,
            )
        )
    significant = assign_bracket_levels(significant)
    max_level = 0
    for span, left_index, right_index, top, stars, level in significant:
        x1 = group_centers[0] + posture_offsets[left_index]
        x2 = group_centers[0] + posture_offsets[right_index]
        base = top + y_span * (0.035 + 0.075 * level)
        significance_bracket(
            ax,
            x1,
            x2,
            base,
            bracket_height,
            stars,
            fontsize=6.3,
        )
        max_level = max(max_level, level)
    if significant:
        max_top = max(item[3] for item in significant)
        expand_ylim_for_brackets(
            ax,
            max_top + y_span * (0.08 + 0.08 * max_level),
        )


def merge_node_34(matrix_5: np.ndarray) -> np.ndarray:
    old_groups = [[0], [1], [2, 3], [4]]
    matrix_4 = np.zeros((4, 4), dtype=np.float64)
    for new_row in range(4):
        for new_column in range(4):
            submatrix = matrix_5[
                np.ix_(old_groups[new_row], old_groups[new_column])
            ]
            matrix_4[new_row, new_column] = float(np.mean(submatrix))
    return matrix_4


def load_figure_1_matrices() -> tuple[
    dict[str, np.ndarray],
    dict[str, np.ndarray],
    dict[str, Any],
]:
    pattern = re.compile(
        r"^binnue_MultivAnalysis_a_(sit|sta|sup|tilt)_(c\d+|s\d+)_(\d+)\.mat$"
    )
    matrix_paths = sorted(RAW_MATRIX_DIR.glob("*.mat"), key=lambda p: natural_key(p.name))
    sums: dict[tuple[str, str], np.ndarray] = {}
    window_counts: dict[tuple[str, str], int] = {}
    subject_posture_windows: dict[tuple[str, str], set[int]] = {}

    for matrix_path in matrix_paths:
        match = pattern.match(matrix_path.name)
        if match is None:
            continue
        posture, subject, window_text = match.groups()
        matrix_5 = np.asarray(
            loadmat(matrix_path)["outputToStore"]["reshapedMtx"][0, 0],
            dtype=np.float64,
        )
        if matrix_5.shape != (5, 5):
            raise ValueError(f"Unexpected matrix shape in {matrix_path.name}")
        if not np.allclose(np.diag(matrix_5), 0.0):
            raise ValueError(f"Nonzero diagonal in {matrix_path.name}")
        key = (subject, posture)
        sums[key] = sums.get(key, np.zeros((5, 5), dtype=np.float64)) + matrix_5
        window_counts[key] = window_counts.get(key, 0) + 1
        subject_posture_windows.setdefault(key, set()).add(int(window_text))

    subjects = sorted({subject for subject, _ in sums}, key=natural_key)
    healthy_subjects = [subject for subject in subjects if subject.startswith("c")]
    stroke_subjects = [subject for subject in subjects if subject.startswith("s")]
    if len(subjects) != 58 or len(healthy_subjects) != 26 or len(stroke_subjects) != 32:
        raise ValueError("Source matrices do not contain the expected 58 subjects")
    if len(matrix_paths) != 6960:
        raise ValueError(f"Expected 6960 source matrices, found {len(matrix_paths)}")
    if any(count != 30 for count in window_counts.values()):
        raise ValueError("Every subject-posture cell must contain exactly 30 windows")
    if any(windows != set(range(1, 31)) for windows in subject_posture_windows.values()):
        raise ValueError("Unexpected window identifiers in source matrices")

    def average_keys(keys: list[tuple[str, str]]) -> np.ndarray:
        return np.mean([sums[key] for key in keys], axis=0)

    five_node_example = {
        "Control": average_keys(
            [
                (subject, posture)
                for subject in healthy_subjects
                for posture, _, _ in POSTURES
            ]
        )
    }
    matrices = {
        "Control": merge_node_34(
            average_keys(
                [
                    (subject, posture)
                    for subject in healthy_subjects
                    for posture, _, _ in POSTURES
                ]
            )
        ),
        "Stroke": merge_node_34(
            average_keys(
                [
                    (subject, posture)
                    for subject in stroke_subjects
                    for posture, _, _ in POSTURES
                ]
            )
        ),
    }
    for posture_key, posture_short, _ in POSTURES:
        matrices[posture_short] = merge_node_34(
            average_keys(
                [(subject, posture_key) for subject in subjects]
            )
        )

    audit = {
        "source_directory": str(RAW_MATRIX_DIR),
        "matrix_files": len(matrix_paths),
        "subjects": len(subjects),
        "healthy_subjects": len(healthy_subjects),
        "stroke_subjects": len(stroke_subjects),
        "subject_posture_cells": len(sums),
        "windows_per_subject_posture": sorted(set(window_counts.values())),
        "matrix_shape_before_merge": [5, 5],
        "matrix_shape_after_merge": [4, 4],
        "merge_groups_zero_based": [[0], [1], [2, 3], [4]],
        "five_node_example": (
            "Healthy control group average across all 26 subjects and four postures."
        ),
        "aggregation": (
            "Sum 30 windows per subject-posture, average the resulting matrices "
            "across the relevant subjects/postures, then replace bilateral MCA "
            "nodes by the arithmetic mean of the corresponding 2 x 2 submatrices."
        ),
    }
    return matrices, five_node_example, audit


def write_figure_1_data(
    matrices: dict[str, np.ndarray],
    five_node_example: dict[str, np.ndarray],
) -> None:
    labels = {0: "ECG", 1: "ABP", 2: "MCA", 3: "RA"}
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_OUTPUT_DIR / "Figure_1_Merged_4x4_Matrices.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["Network", "TargetRow", "SourceColumn", "Weight"])
        for network, matrix in matrices.items():
            for row in range(4):
                for column in range(4):
                    writer.writerow(
                        [
                            network,
                            labels[row],
                            labels[column],
                            format(float(matrix[row, column]), ".17g"),
                        ]
                    )
    labels_5 = {
        0: "ECG",
        1: "ABP",
        2: "L-MCA",
        3: "R-MCA",
        4: "RA",
    }
    with (DATA_OUTPUT_DIR / "Figure_1_FiveNode_Example_Matrix.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["Network", "TargetRow", "SourceColumn", "Weight"])
        for network, matrix in five_node_example.items():
            for row in range(5):
                for column in range(5):
                    writer.writerow(
                        [
                            network,
                            labels_5[row],
                            labels_5[column],
                            format(float(matrix[row, column]), ".17g"),
                        ]
                    )


def draw_self_loop(
    ax: plt.Axes,
    position: np.ndarray,
    weight: float,
    maximum_weight: float,
) -> None:
    x, y = position
    path = MplPath(
        [
            (x + 0.085, y + 0.18),
            (x + 0.45, y + 0.47),
            (x + 0.53, y - 0.47),
            (x + 0.085, y - 0.18),
        ],
        [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4],
    )
    relative = weight / maximum_weight if maximum_weight else 0.0
    ax.add_patch(
        PathPatch(
            path,
            fill=False,
            edgecolor="#555555",
            linewidth=0.55 + 3.3 * relative,
            zorder=1,
        )
    )
    ax.add_patch(
        FancyArrowPatch(
            path=path,
            arrowstyle="-|>",
            mutation_scale=6.0 + 5.0 * relative,
            linewidth=0,
            color="#555555",
            zorder=2,
        )
    )
    ax.text(
        x + 0.36,
        y,
        f"{weight:.3f}",
        fontsize=6.5,
        ha="left",
        va="center",
        color="#303030",
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.84, "pad": 0.3},
        zorder=8,
    )


def draw_network(
    ax: plt.Axes,
    matrix: np.ndarray,
    title: str,
    cmap,
    norm,
    labels: list[str],
    positions: np.ndarray,
    node_size: float,
    node_font_size: float,
    curvature: float,
    arrow_width: float,
) -> None:
    colors = ["#4C72B0", "#DD8452", "#55A868", "#8172B3"]
    if len(labels) == 5:
        colors = ["#4C72B0", "#DD8452", "#55A868", "#8172B3", "#CC79A7"]
    x_span = float(np.ptp(positions[:, 0]))
    y_span = float(np.ptp(positions[:, 1]))
    x_padding = max(0.48, x_span * 0.28)
    y_padding = max(0.44, y_span * 0.24)
    ax.set_xlim(float(positions[:, 0].min() - x_padding), float(positions[:, 0].max() + x_padding))
    ax.set_ylim(float(positions[:, 1].min() - y_padding), float(positions[:, 1].max() + y_padding))
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=8.7, fontweight="bold", pad=2.0)

    n_nodes = matrix.shape[0]
    for row in range(n_nodes):
        for column in range(n_nodes):
            weight = float(matrix[row, column])
            if weight <= 0 or row == column:
                continue

            source = positions[column]
            target = positions[row]
            arrow = FancyArrowPatch(
                posA=source,
                posB=target,
                arrowstyle="-|>",
                connectionstyle=f"arc3,rad={curvature}",
                mutation_scale=7.0,
                linewidth=arrow_width,
                color=cmap(norm(weight)),
                shrinkA=12,
                shrinkB=12,
                alpha=0.96,
                zorder=2,
            )
            ax.add_patch(arrow)

    for label, color, position in zip(labels, colors, positions, strict=True):
        ax.scatter(
            [position[0]],
            [position[1]],
            s=node_size,
            c=[color],
            edgecolors="#333333",
            linewidths=0.70,
            zorder=6,
        )
        ax.text(
            position[0],
            position[1],
            label,
            ha="center",
            va="center",
            fontsize=node_font_size,
            fontweight="bold",
            color="white",
            zorder=8,
        )


def draw_figure_1(
    matrices: dict[str, np.ndarray],
    five_node_example: dict[str, np.ndarray],
) -> None:
    displayed_matrices = list(matrices.values()) + list(five_node_example.values())
    maximum_weight = max(
        float(matrix[row, column])
        for matrix in displayed_matrices
        for row in range(matrix.shape[0])
        for column in range(matrix.shape[0])
        if row != column
    )
    cmap = plt.get_cmap("viridis")
    norm = PowerNorm(gamma=0.68, vmin=0.0, vmax=maximum_weight)

    positions_4 = np.array(
        [[0.0, 1.0], [1.0, 0.0], [0.0, -1.0], [-1.0, 0.0]],
        dtype=float,
    )
    positions_5 = np.array(
        [
            [0.0, 1.45],    # ECG
            [-1.05, 0.40],  # ABP
            [1.05, 0.40],   # L-MCA
            [0.72, -1.02],  # R-MCA
            [-0.72, -1.02], # RA
        ],
        dtype=float,
    )

    fig = plt.figure(figsize=(7.20, 7.25), facecolor="white")
    outer_grid = fig.add_gridspec(
        2,
        1,
        left=0.035,
        right=0.905,
        top=0.955,
        bottom=0.045,
        height_ratios=[1.00, 1.24],
        hspace=0.24,
    )
    top_grid = outer_grid[0].subgridspec(
        1,
        2,
        width_ratios=[0.95, 1.42],
        wspace=0.16,
    )
    b_grid = top_grid[0, 1].subgridspec(1, 2, wspace=0.015)
    c_grid = outer_grid[1].subgridspec(1, 4, wspace=0.015)

    ax_a = fig.add_subplot(top_grid[0, 0])
    ax_b_control = fig.add_subplot(b_grid[0, 0])
    ax_b_stroke = fig.add_subplot(b_grid[0, 1])
    c_axes = [fig.add_subplot(c_grid[0, index]) for index in range(4)]

    labels_5 = ["ECG", "ABP", "L-MCA", "R-MCA", "RA"]
    labels_4 = ["ECG", "ABP", "MCA", "RA"]
    draw_network(
        ax_a,
        five_node_example["Control"],
        "(a) Five-node example (control)",
        cmap,
        norm,
        labels_5,
        positions_5,
        node_size=430,
        node_font_size=6.2,
        curvature=0.12,
        arrow_width=0.85,
    )
    draw_network(
        ax_b_control,
        matrices["Control"],
        "(b) Control (n = 26)",
        cmap,
        norm,
        labels_4,
        positions_4,
        node_size=390,
        node_font_size=6.4,
        curvature=0.22,
        arrow_width=0.95,
    )
    draw_network(
        ax_b_stroke,
        matrices["Stroke"],
        "Stroke (n = 32)",
        cmap,
        norm,
        labels_4,
        positions_4,
        node_size=390,
        node_font_size=6.4,
        curvature=0.22,
        arrow_width=0.95,
    )
    posture_titles = [
        "(c) Sitting (n = 58)",
        "Standing (n = 58)",
        "Supine (n = 58)",
        "80° tilt (n = 58)",
    ]
    posture_keys = ["Sit", "Stand", "Supine", "Tilt"]
    for ax, title, key in zip(
        c_axes,
        posture_titles,
        posture_keys,
        strict=True,
    ):
        draw_network(
            ax,
            matrices[key],
            title,
            cmap,
            norm,
            labels_4,
            positions_4,
            node_size=315,
            node_font_size=5.7,
            curvature=0.24,
            arrow_width=0.82,
        )

    top_bottom = min(
        ax_a.get_position().y0,
        ax_b_control.get_position().y0,
        ax_b_stroke.get_position().y0,
    )
    bottom_top = max(ax.get_position().y1 for ax in c_axes)
    horizontal_separator_y = (top_bottom + bottom_top) / 2
    fig.add_artist(
        Line2D(
            [0.038, 0.902],
            [horizontal_separator_y, horizontal_separator_y],
            transform=fig.transFigure,
            color="#707070",
            linewidth=0.72,
            linestyle=(0, (4.0, 4.0)),
            zorder=20,
        )
    )
    a_right = ax_a.get_position().x1
    b_left = ax_b_control.get_position().x0
    vertical_separator_x = (a_right + b_left) / 2
    top_y0 = min(
        ax_a.get_position().y0,
        ax_b_control.get_position().y0,
        ax_b_stroke.get_position().y0,
    )
    top_y1 = max(
        ax_a.get_position().y1,
        ax_b_control.get_position().y1,
        ax_b_stroke.get_position().y1,
    )
    fig.add_artist(
        Line2D(
            [vertical_separator_x, vertical_separator_x],
            [top_y0, top_y1],
            transform=fig.transFigure,
            color="#707070",
            linewidth=0.72,
            linestyle=(0, (4.0, 4.0)),
            zorder=20,
        )
    )

    colorbar_axis = fig.add_axes([0.928, 0.15, 0.017, 0.72])
    scalar_mappable = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    scalar_mappable.set_array([])
    colorbar = fig.colorbar(scalar_mappable, cax=colorbar_axis)
    colorbar.set_label("MTE weight", fontsize=8.2)
    colorbar.ax.tick_params(labelsize=7.2, width=0.6, length=2.4)
    colorbar.outline.set_linewidth(0.6)
    save_figure(fig, "Figure_1_FourNode_Network_v2")


def draw_figure_2(
    node_group: dict[int, GroupComparison],
    node_posture: dict[int, dict[str, StatCell]],
    node_posture_p: dict[int, dict[str, float]],
) -> None:
    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(7.20, 3.34),
        gridspec_kw={"wspace": 0.25},
    )
    centers = np.arange(len(NODE_IDS))
    width = 0.32
    ax1.bar(
        centers - width / 2,
        [node_group[node].healthy.mean for node in NODE_IDS],
        width,
        yerr=[node_group[node].healthy.std for node in NODE_IDS],
        color=GROUP_COLORS["Healthy"],
        edgecolor="#555555",
        linewidth=0.55,
        capsize=2.2,
        error_kw={"elinewidth": 0.65, "ecolor": "#444444"},
        label="Healthy",
    )
    ax1.bar(
        centers + width / 2,
        [node_group[node].stroke.mean for node in NODE_IDS],
        width,
        yerr=[node_group[node].stroke.std for node in NODE_IDS],
        color=GROUP_COLORS["Stroke"],
        edgecolor="#555555",
        linewidth=0.55,
        capsize=2.2,
        error_kw={"elinewidth": 0.65, "ecolor": "#333333"},
        label="Stroke",
    )
    ax1.set_xticks(centers, [NODE_NAMES[node] for node in NODE_IDS])
    ax1.set_ylabel("Node importance")
    ax1.set_ylim(0, 0.40)
    ax1.legend(
        frameon=False,
        ncol=2,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
    )
    style_axis(ax1)
    panel_label(ax1, "a")
    for index, node in enumerate(NODE_IDS):
        stars = ORIGINAL_NODE_GROUP_STARS[node]
        if not stars:
            continue
        top = max(
            node_group[node].healthy.mean + node_group[node].healthy.std,
            node_group[node].stroke.mean + node_group[node].stroke.std,
        )
        significance_bracket(
            ax1,
            index - width / 2,
            index + width / 2,
            top + 0.018,
            0.008,
            stars,
        )

    posture_width = 0.18
    offsets = np.array([-1.5, -0.5, 0.5, 1.5]) * posture_width
    for posture_key, posture_short, _ in POSTURES:
        ax2.bar(
            centers + offsets[[item[0] for item in POSTURES].index(posture_key)],
            [node_posture[node][posture_key].mean for node in NODE_IDS],
            posture_width,
            yerr=[node_posture[node][posture_key].std for node in NODE_IDS],
            color=POSTURE_COLORS[posture_short],
            edgecolor="#555555",
            linewidth=0.45,
            capsize=1.8,
            error_kw={"elinewidth": 0.55, "ecolor": "#444444"},
            label=posture_short,
        )
    ax2.set_xticks(centers, [NODE_NAMES[node] for node in NODE_IDS])
    ax2.set_ylabel("Node importance")
    ax2.set_ylim(0, 0.40)
    ax2.legend(
        frameon=False,
        ncol=4,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
        columnspacing=1.0,
        handlelength=1.4,
    )
    style_axis(ax2)
    panel_label(ax2, "b")

    for node_index, node in enumerate(NODE_IDS):
        significant = []
        posture_keys = [key for key, _, _ in POSTURES]
        for left, right in POSTURE_PAIRS:
            stars = star_text(node_posture_p[node][f"{left}_{right}"])
            if not stars:
                continue
            left_index = posture_keys.index(left)
            right_index = posture_keys.index(right)
            top = max(
                node_posture[node][left].mean + node_posture[node][left].std,
                node_posture[node][right].mean + node_posture[node][right].std,
            )
            significant.append(
                (
                    abs(right_index - left_index),
                    left_index,
                    right_index,
                    top,
                    stars,
                )
            )
        significant = assign_bracket_levels(significant)
        max_top = 0.0
        for span, left_index, right_index, top, stars, level in significant:
            x1 = centers[node_index] + offsets[left_index]
            x2 = centers[node_index] + offsets[right_index]
            significance_bracket(
                ax2,
                x1,
                x2,
                top + 0.012 + level * 0.016,
                0.007,
                stars,
                fontsize=6.2,
            )
            max_top = max(max_top, top + 0.012 + level * 0.016)
        if significant:
            expand_ylim_for_brackets(ax2, max_top + 0.026)
    save_figure(fig, "Figure_2_Node_Importance_v2")


def draw_grouped_posture_panel(
    ax: plt.Axes,
    comparison: dict[str, GroupComparison],
    ylabel: str,
    title: str,
    star_map: dict[str, str] | None = None,
    scientific: bool = False,
    panel_letter: str | None = None,
) -> None:
    centers = np.arange(len(POSTURES))
    width = 0.32
    ax.bar(
        centers - width / 2,
        [comparison[key].healthy.mean for key, _, _ in POSTURES],
        width,
        yerr=[comparison[key].healthy.std for key, _, _ in POSTURES],
        color=GROUP_COLORS["Healthy"],
        edgecolor="#555555",
        linewidth=0.5,
        capsize=1.9,
        error_kw={"elinewidth": 0.58, "ecolor": "#444444"},
    )
    ax.bar(
        centers + width / 2,
        [comparison[key].stroke.mean for key, _, _ in POSTURES],
        width,
        yerr=[comparison[key].stroke.std for key, _, _ in POSTURES],
        color=GROUP_COLORS["Stroke"],
        edgecolor="#555555",
        linewidth=0.5,
        capsize=1.9,
        error_kw={"elinewidth": 0.58, "ecolor": "#333333"},
    )
    ax.set_xticks(centers, [short for _, short, _ in POSTURES], rotation=28, ha="right")
    ax.set_ylabel(ylabel)
    title_text = f"({panel_letter}) {title}" if panel_letter else title
    ax.set_title(title_text, fontweight="bold", pad=4, loc="left")
    style_axis(ax)
    if scientific:
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_powerlimits((-2, 2))
        ax.yaxis.set_major_formatter(formatter)
    for index, (posture_key, _, _) in enumerate(POSTURES):
        stars = ""
        if star_map is not None:
            stars = star_map.get(posture_key, "")
        else:
            stars = star_text(comparison[posture_key].p_significant)
        if not stars:
            continue
        top = max(
            comparison[posture_key].healthy.mean + comparison[posture_key].healthy.std,
            comparison[posture_key].stroke.mean + comparison[posture_key].stroke.std,
        )
        significance_bracket(
            ax,
            index - width / 2,
            index + width / 2,
            top,
            (ax.get_ylim()[1] - ax.get_ylim()[0]) * 0.035,
            stars,
            fontsize=6.2,
        )
    lower, upper = ax.get_ylim()
    ax.set_ylim(lower, upper + (upper - lower) * 0.15)


def draw_figure_3(node_posture_group: dict[int, dict[str, GroupComparison]]) -> None:
    fig, axes = plt.subplots(1, 4, figsize=(7.20, 2.72), sharey=False)
    for ax, node in zip(axes, NODE_IDS, strict=True):
        draw_grouped_posture_panel(
            ax,
            node_posture_group[node],
            "Node importance",
            NODE_NAMES[node],
            star_map=ORIGINAL_NODE_POSTURE_STARS[node],
            panel_letter=chr(ord("a") + node - 1),
        )
    handles = [
        Patch(facecolor=GROUP_COLORS["Healthy"], edgecolor="#555555", label="Healthy"),
        Patch(facecolor=GROUP_COLORS["Stroke"], edgecolor="#555555", label="Stroke"),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 0.985),
    )
    fig.subplots_adjust(left=0.065, right=0.992, bottom=0.20, top=0.82, wspace=0.36)
    save_figure(fig, "Figure_3_Posture_Node_Importance_v2")


def draw_figure_4(
    edge_group: dict[str, GroupComparison],
    edge_posture: dict[str, dict[str, StatCell]],
    edge_posture_p: dict[str, dict[str, float]],
) -> None:
    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(7.20, 3.58),
        gridspec_kw={"wspace": 0.24},
    )
    centers = np.arange(len(EDGE_IDS))
    width = 0.32
    ax1.bar(
        centers - width / 2,
        [edge_group[edge_id].healthy.mean for edge_id in EDGE_IDS],
        width,
        yerr=[edge_group[edge_id].healthy.std for edge_id in EDGE_IDS],
        color=GROUP_COLORS["Healthy"],
        edgecolor="#555555",
        linewidth=0.5,
        capsize=2.0,
        error_kw={"elinewidth": 0.62, "ecolor": "#444444"},
        label="Healthy",
    )
    ax1.bar(
        centers + width / 2,
        [edge_group[edge_id].stroke.mean for edge_id in EDGE_IDS],
        width,
        yerr=[edge_group[edge_id].stroke.std for edge_id in EDGE_IDS],
        color=GROUP_COLORS["Stroke"],
        edgecolor="#555555",
        linewidth=0.5,
        capsize=2.0,
        error_kw={"elinewidth": 0.62, "ecolor": "#333333"},
        label="Stroke",
    )
    ax1.set_xticks(centers, [EDGE_NAMES[edge_id] for edge_id in EDGE_IDS], rotation=18, ha="right")
    ax1.set_ylabel("Information-transfer strength")
    ax1.set_ylim(0, 0.80)
    ax1.legend(frameon=False, ncol=2, loc="upper left")
    style_axis(ax1)
    panel_label(ax1, "a")
    for index, edge_id in enumerate(EDGE_IDS):
        stars = ORIGINAL_EDGE_GROUP_STARS[edge_id]
        if not stars:
            continue
        top = max(
            edge_group[edge_id].healthy.mean + edge_group[edge_id].healthy.std,
            edge_group[edge_id].stroke.mean + edge_group[edge_id].stroke.std,
        )
        significance_bracket(
            ax1,
            index - width / 2,
            index + width / 2,
            top + 0.015,
            0.008,
            stars,
        )

    posture_width = 0.18
    offsets = np.array([-1.5, -0.5, 0.5, 1.5]) * posture_width
    posture_keys = [key for key, _, _ in POSTURES]
    for posture_index, (posture_key, posture_short, _) in enumerate(POSTURES):
        ax2.bar(
            centers + offsets[posture_index],
            [edge_posture[edge_id][posture_key].mean for edge_id in EDGE_IDS],
            posture_width,
            yerr=[edge_posture[edge_id][posture_key].std for edge_id in EDGE_IDS],
            color=POSTURE_COLORS[posture_short],
            edgecolor="#555555",
            linewidth=0.42,
            capsize=1.5,
            error_kw={"elinewidth": 0.50, "ecolor": "#444444"},
            label=posture_short,
        )
    ax2.set_xticks(centers, [EDGE_NAMES[edge_id] for edge_id in EDGE_IDS], rotation=18, ha="right")
    ax2.set_ylabel("Information-transfer strength")
    ax2.set_ylim(0, 0.80)
    ax2.legend(frameon=False, ncol=2, loc="upper left")
    style_axis(ax2)
    panel_label(ax2, "b")
    for edge_index, edge_id in enumerate(EDGE_IDS):
        significant = []
        for left, right in POSTURE_PAIRS:
            stars = star_text(edge_posture_p[edge_id][f"{left}_{right}"])
            if not stars:
                continue
            left_index = posture_keys.index(left)
            right_index = posture_keys.index(right)
            top = max(
                edge_posture[edge_id][left].mean + edge_posture[edge_id][left].std,
                edge_posture[edge_id][right].mean + edge_posture[edge_id][right].std,
            )
            significant.append(
                (
                    abs(right_index - left_index),
                    left_index,
                    right_index,
                    top,
                    stars,
                )
            )
        significant = assign_bracket_levels(significant)
        max_top = 0.0
        for span, left_index, right_index, top, stars, level in significant:
            significance_bracket(
                ax2,
                centers[edge_index] + offsets[left_index],
                centers[edge_index] + offsets[right_index],
                top + 0.015 + level * 0.025,
                0.008,
                stars,
                fontsize=6.2,
            )
            max_top = max(max_top, top + 0.015 + level * 0.025)
        if significant:
            expand_ylim_for_brackets(ax2, max_top + 0.045)
    save_figure(fig, "Figure_4_Edge_Strength_v2")


def draw_figure_5(
    edge_posture_group: dict[str, dict[str, GroupComparison]],
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(7.20, 4.25))
    for ax, edge_id in zip(axes.flat, EDGE_IDS, strict=True):
        draw_grouped_posture_panel(
            ax,
            edge_posture_group[edge_id],
            "Information-transfer strength",
            EDGE_NAMES[edge_id],
            panel_letter=chr(ord("a") + EDGE_IDS.index(edge_id)),
        )
    handles = [
        Patch(facecolor=GROUP_COLORS["Healthy"], edgecolor="#555555", label="Healthy"),
        Patch(facecolor=GROUP_COLORS["Stroke"], edgecolor="#555555", label="Stroke"),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 0.985),
    )
    fig.subplots_adjust(left=0.075, right=0.993, bottom=0.12, top=0.84, wspace=0.35, hspace=0.55)
    save_figure(fig, "Figure_5_Posture_Edge_Strength_v2")


def draw_global_group_panel(
    ax: plt.Axes,
    metric: str,
    comparison: GroupComparison,
    display_symbol: str,
) -> None:
    width = 0.48
    ax.bar(
        0 - width / 2,
        comparison.healthy.mean,
        width,
        yerr=comparison.healthy.std,
        color=GROUP_COLORS["Healthy"],
        edgecolor="#555555",
        linewidth=0.48,
        capsize=1.8,
        error_kw={"elinewidth": 0.55, "ecolor": "#444444"},
    )
    ax.bar(
        0 + width / 2,
        comparison.stroke.mean,
        width,
        yerr=comparison.stroke.std,
        color=GROUP_COLORS["Stroke"],
        edgecolor="#555555",
        linewidth=0.48,
        capsize=1.8,
        error_kw={"elinewidth": 0.55, "ecolor": "#333333"},
    )
    ax.set_xticks([-width / 2, width / 2], ["H", "S"])
    ax.set_title(f"${display_symbol}$", fontweight="bold", pad=4)
    style_axis(ax)
    if metric in {"efficiency_wei_global", "clustering_coef_wd_mean", "efficiency_wei_local_mean"}:
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_powerlimits((-2, 2))
        ax.yaxis.set_major_formatter(formatter)
    stars = star_text(comparison.p_significant)
    if stars:
        top = max(
            comparison.healthy.mean + comparison.healthy.std,
            comparison.stroke.mean + comparison.stroke.std,
        )
        span = ax.get_ylim()[1] - ax.get_ylim()[0]
        significance_bracket(
            ax,
            -width / 2,
            width / 2,
            top,
            span * 0.065,
            stars,
            fontsize=6.0,
        )
        ax.set_ylim(ax.get_ylim()[0], top + span * 0.22)


def draw_global_posture_panel(
    ax: plt.Axes,
    metric: str,
    cells: dict[str, StatCell],
    p_values: dict[str, float],
    display_symbol: str,
) -> None:
    centers = np.arange(4)
    width = 0.62
    ax.bar(
        centers,
        [cells[key].mean for key, _, _ in POSTURES],
        width,
        yerr=[cells[key].std for key, _, _ in POSTURES],
        color=[POSTURE_COLORS[short] for _, short, _ in POSTURES],
        edgecolor="#555555",
        linewidth=0.44,
        capsize=1.4,
        error_kw={"elinewidth": 0.48, "ecolor": "#444444"},
    )
    ax.set_xticks(centers, ["Sit", "Sta", "Sup", "Tilt"], rotation=38, ha="right")
    ax.set_title(f"${display_symbol}$", fontweight="bold", pad=4)
    style_axis(ax)
    if metric in {"efficiency_wei_global", "clustering_coef_wd_mean", "efficiency_wei_local_mean"}:
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_powerlimits((-2, 2))
        ax.yaxis.set_major_formatter(formatter)
    significant = []
    posture_keys = [key for key, _, _ in POSTURES]
    for left, right in POSTURE_PAIRS:
        stars = star_text(p_values[f"{left}_{right}"])
        if not stars:
            continue
        left_index = posture_keys.index(left)
        right_index = posture_keys.index(right)
        top = max(
            cells[left].mean + cells[left].std,
            cells[right].mean + cells[right].std,
        )
        significant.append(
            (abs(right_index - left_index), left_index, right_index, top, stars)
        )
    significant = assign_bracket_levels(significant)
    span_y = ax.get_ylim()[1] - ax.get_ylim()[0]
    max_top = 0.0
    for span, left_index, right_index, top, stars, level in significant:
        base = top + span_y * (0.045 + level * 0.09)
        significance_bracket(
            ax,
            left_index,
            right_index,
            base,
            span_y * 0.06,
            stars,
            fontsize=5.7,
        )
        max_top = max(max_top, base)
    if significant:
        expand_ylim_for_brackets(ax, max_top + span_y * 0.12)


def draw_figure_6(
    global_group: dict[str, GroupComparison],
    global_posture: dict[str, dict[str, StatCell]],
    global_posture_p: dict[str, dict[str, float]],
) -> None:
    fig, axes = plt.subplots(
        2,
        6,
        figsize=(7.20, 4.55),
        gridspec_kw={"wspace": 0.61, "hspace": 0.62},
    )
    for column, (metric, symbol, _) in enumerate(GLOBAL_METRICS):
        draw_global_group_panel(axes[0, column], metric, global_group[metric], symbol)
        draw_global_posture_panel(
            axes[1, column],
            metric,
            global_posture[metric],
            global_posture_p[metric],
            symbol,
        )
    fig.text(0.006, 0.86, "(a)", fontsize=10, fontweight="bold", va="center")
    fig.text(0.006, 0.39, "(b)", fontsize=10, fontweight="bold", va="center")
    handles = [
        Patch(facecolor=GROUP_COLORS["Healthy"], edgecolor="#555555", label="Healthy"),
        Patch(facecolor=GROUP_COLORS["Stroke"], edgecolor="#555555", label="Stroke"),
    ]
    fig.legend(
        handles=handles,
        loc="upper right",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.99, 0.995),
    )
    fig.subplots_adjust(left=0.055, right=0.995, bottom=0.13, top=0.91)
    save_figure(fig, "Figure_6_Global_Topology_v2")


def draw_figure_7(
    global_posture_group: dict[str, dict[str, GroupComparison]],
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(7.20, 4.22))
    for ax, (metric, symbol, title) in zip(axes.flat, GLOBAL_METRICS, strict=True):
        draw_grouped_posture_panel(
            ax,
            global_posture_group[metric],
            "Measure value",
            title,
            star_map=ORIGINAL_GLOBAL_POSTURE_STARS[metric],
            scientific=metric
            in {
                "efficiency_wei_global",
                "clustering_coef_wd_mean",
                "efficiency_wei_local_mean",
            },
            panel_letter=chr(
                ord("a")
                + GLOBAL_METRICS.index((metric, symbol, title))
            ),
        )
    handles = [
        Patch(facecolor=GROUP_COLORS["Healthy"], edgecolor="#555555", label="Healthy"),
        Patch(facecolor=GROUP_COLORS["Stroke"], edgecolor="#555555", label="Stroke"),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 0.985),
    )
    fig.subplots_adjust(left=0.070, right=0.993, bottom=0.12, top=0.84, wspace=0.36, hspace=0.58)
    save_figure(fig, "Figure_7_Posture_Global_Topology_v2")


def draw_figure_8(delta_data: dict[tuple[str, str], dict[str, float]]) -> None:
    metrics = [
        ("Accuracy", r"$\Delta$Accuracy"),
        ("AUC", r"$\Delta$AUC"),
        ("F1", r"$\Delta$F1"),
        ("Precision", r"$\Delta$Precision"),
        ("Recall", r"$\Delta$Recall"),
    ]
    fig, axes = plt.subplots(
        2,
        3,
        figsize=(7.20, 4.70),
        gridspec_kw={"wspace": 0.34, "hspace": 0.52},
    )
    model_centers = np.arange(len(MODEL_ORDER))
    width = 0.15
    colors = [TASK_COLORS[label] for _, label in TASK_ORDER]
    for panel_index, (metric_key, title) in enumerate(metrics):
        ax = axes.flat[panel_index]
        for task_index, (task_key, task_label) in enumerate(TASK_ORDER):
            values = [
                delta_data.get((task_key, model), {}).get(metric_key, 0.0)
                for model in MODEL_ORDER
            ]
            ax.bar(
                model_centers + (task_index - 2) * width,
                values,
                width,
                color=TASK_COLORS[task_label],
                edgecolor="#555555",
                linewidth=0.30,
                label=task_label,
            )
        ax.axhline(0, color="#333333", linewidth=0.65)
        ax.set_xticks(
            model_centers,
            [MODEL_LABELS[model] for model in MODEL_ORDER],
            rotation=50,
            ha="right",
        )
        ax.set_title(title, fontweight="bold", pad=4)
        ax.set_ylabel("Network − conventional")
        style_axis(ax)
        panel_label(ax, chr(ord("a") + panel_index), x=-0.20, y=1.10)

    legend_axis = axes[1, 2]
    legend_axis.axis("off")
    handles = [
        Patch(facecolor=TASK_COLORS[label], edgecolor="#555555", label=label)
        for _, label in TASK_ORDER
    ]
    legend_axis.legend(
        handles=handles,
        loc="center",
        frameon=True,
        fancybox=False,
        edgecolor="#777777",
        title="Task",
        ncol=1,
    )
    fig.subplots_adjust(left=0.070, right=0.993, bottom=0.17, top=0.94)
    save_figure(fig, "Figure_8_Classification_Gains_v2")


def write_data_tables(
    node_group: dict[int, GroupComparison],
    node_posture: dict[int, dict[str, StatCell]],
    node_posture_p: dict[int, dict[str, float]],
    node_posture_group: dict[int, dict[str, GroupComparison]],
    edge_group: dict[str, GroupComparison],
    edge_posture: dict[str, dict[str, StatCell]],
    edge_posture_p: dict[str, dict[str, float]],
    edge_posture_group: dict[str, dict[str, GroupComparison]],
    global_group: dict[str, GroupComparison],
    global_posture: dict[str, dict[str, StatCell]],
    global_posture_p: dict[str, dict[str, float]],
    global_posture_group: dict[str, dict[str, GroupComparison]],
    delta_data: dict[tuple[str, str], dict[str, float]],
) -> None:
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_OUTPUT_DIR / "Figure_2_3_Node_Importance_Data.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "Figure",
                "Panel",
                "Outcome",
                "Condition",
                "Mean_Healthy",
                "SD_Healthy",
                "Mean_Stroke",
                "SD_Stroke",
                "p_healthy_gt_stroke",
                "p_healthy_lt_stroke",
                "annotation",
            ]
        )
        for node in NODE_IDS:
            comparison = node_group[node]
            writer.writerow(
                [
                    "Figure 2",
                    "a",
                    NODE_NAMES[node],
                    "All postures",
                    format(comparison.healthy.mean, ".17g"),
                    format(comparison.healthy.std, ".17g"),
                    format(comparison.stroke.mean, ".17g"),
                    format(comparison.stroke.std, ".17g"),
                    format(comparison.p_healthy_gt_stroke, ".17g"),
                    format(comparison.p_healthy_lt_stroke, ".17g"),
                    ORIGINAL_NODE_GROUP_STARS[node],
                ]
            )
            for posture_key, _, posture_long in POSTURES:
                comparison = node_posture_group[node][posture_key]
                writer.writerow(
                    [
                        "Figure 3",
                        NODE_NAMES[node],
                        NODE_NAMES[node],
                        posture_long,
                        format(comparison.healthy.mean, ".17g"),
                        format(comparison.healthy.std, ".17g"),
                        format(comparison.stroke.mean, ".17g"),
                        format(comparison.stroke.std, ".17g"),
                        format(comparison.p_healthy_gt_stroke, ".17g"),
                        format(comparison.p_healthy_lt_stroke, ".17g"),
                        ORIGINAL_NODE_POSTURE_STARS[node][posture_key],
                    ]
                )
            for posture_key, _, posture_long in POSTURES:
                cell = node_posture[node][posture_key]
                writer.writerow(
                    [
                        "Figure 2",
                        "b",
                        NODE_NAMES[node],
                        posture_long,
                        "",
                        "",
                        format(cell.mean, ".17g"),
                        format(cell.std, ".17g"),
                        "",
                        "",
                        "",
                    ]
                )
        writer.writerow([])
        writer.writerow(["Posture pairwise p values for Figure 2b"])
        writer.writerow(["Node", "Posture 1", "Posture 2", "p_signrank"])
        for node in NODE_IDS:
            for left, right in POSTURE_PAIRS:
                writer.writerow(
                    [
                        NODE_NAMES[node],
                        POSTURE_SHORT[left],
                        POSTURE_SHORT[right],
                        format(node_posture_p[node][f"{left}_{right}"], ".17g"),
                    ]
                )

    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_OUTPUT_DIR / "Figure_4_5_Edge_Strength_Data.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "Figure",
                "Panel",
                "Edge",
                "Condition",
                "Mean_Healthy",
                "SD_Healthy",
                "Mean_Stroke",
                "SD_Stroke",
                "p_healthy_gt_stroke",
                "p_healthy_lt_stroke",
                "annotation",
            ]
        )
        for edge_id in EDGE_IDS:
            comparison = edge_group[edge_id]
            writer.writerow(
                [
                    "Figure 4",
                    "a",
                    EDGE_NAMES[edge_id],
                    "All postures",
                    format(comparison.healthy.mean, ".17g"),
                    format(comparison.healthy.std, ".17g"),
                    format(comparison.stroke.mean, ".17g"),
                    format(comparison.stroke.std, ".17g"),
                    format(comparison.p_healthy_gt_stroke, ".17g"),
                    format(comparison.p_healthy_lt_stroke, ".17g"),
                    ORIGINAL_EDGE_GROUP_STARS[edge_id],
                ]
            )
            for posture_key, _, posture_long in POSTURES:
                comparison = edge_posture_group[edge_id][posture_key]
                writer.writerow(
                    [
                        "Figure 5",
                        EDGE_NAMES[edge_id],
                        EDGE_NAMES[edge_id],
                        posture_long,
                        format(comparison.healthy.mean, ".17g"),
                        format(comparison.healthy.std, ".17g"),
                        format(comparison.stroke.mean, ".17g"),
                        format(comparison.stroke.std, ".17g"),
                        format(comparison.p_healthy_gt_stroke, ".17g"),
                        format(comparison.p_healthy_lt_stroke, ".17g"),
                        star_text(comparison.p_significant),
                    ]
                )
            for posture_key, _, posture_long in POSTURES:
                cell = edge_posture[edge_id][posture_key]
                writer.writerow(
                    [
                        "Figure 4",
                        "b",
                        EDGE_NAMES[edge_id],
                        posture_long,
                        "",
                        "",
                        format(cell.mean, ".17g"),
                        format(cell.std, ".17g"),
                        "",
                        "",
                        "",
                    ]
                )
        writer.writerow([])
        writer.writerow(["Posture pairwise p values for Figure 4b"])
        writer.writerow(["Edge", "Posture 1", "Posture 2", "p_signrank"])
        for edge_id in EDGE_IDS:
            for left, right in POSTURE_PAIRS:
                writer.writerow(
                    [
                        EDGE_NAMES[edge_id],
                        POSTURE_SHORT[left],
                        POSTURE_SHORT[right],
                        format(edge_posture_p[edge_id][f"{left}_{right}"], ".17g"),
                    ]
                )

    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_OUTPUT_DIR / "Figure_6_7_Global_Topology_Data.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "Figure",
                "Metric",
                "Condition",
                "Mean_Healthy",
                "SD_Healthy",
                "Mean_Stroke",
                "SD_Stroke",
                "p_healthy_gt_stroke",
                "p_healthy_lt_stroke",
                "annotation",
            ]
        )
        for metric, symbol, _ in GLOBAL_METRICS:
            comparison = global_group[metric]
            writer.writerow(
                [
                    "Figure 6",
                    symbol,
                    "All postures",
                    format(comparison.healthy.mean, ".17g"),
                    format(comparison.healthy.std, ".17g"),
                    format(comparison.stroke.mean, ".17g"),
                    format(comparison.stroke.std, ".17g"),
                    format(comparison.p_healthy_gt_stroke, ".17g"),
                    format(comparison.p_healthy_lt_stroke, ".17g"),
                    star_text(comparison.p_significant),
                ]
            )
            for posture_key, _, posture_long in POSTURES:
                comparison = global_posture_group[metric][posture_key]
                writer.writerow(
                    [
                        "Figure 7",
                        symbol,
                        posture_long,
                        format(comparison.healthy.mean, ".17g"),
                        format(comparison.healthy.std, ".17g"),
                        format(comparison.stroke.mean, ".17g"),
                        format(comparison.stroke.std, ".17g"),
                        format(comparison.p_healthy_gt_stroke, ".17g"),
                        format(comparison.p_healthy_lt_stroke, ".17g"),
                        ORIGINAL_GLOBAL_POSTURE_STARS[metric][posture_key],
                    ]
                )
        writer.writerow([])
        writer.writerow(["Posture means/SDs and pairwise p values for Figure 6b"])
        writer.writerow(
            ["Metric", "Posture", "Mean", "SD", "Pair 1", "Pair 2", "p_signrank"]
        )
        for metric, symbol, _ in GLOBAL_METRICS:
            for posture_key, _, posture_long in POSTURES:
                cell = global_posture[metric][posture_key]
                writer.writerow(
                    [
                        symbol,
                        posture_long,
                        format(cell.mean, ".17g"),
                        format(cell.std, ".17g"),
                        "",
                        "",
                        "",
                    ]
                )
            for left, right in POSTURE_PAIRS:
                writer.writerow(
                    [
                        symbol,
                        "",
                        "",
                        "",
                        POSTURE_SHORT[left],
                        POSTURE_SHORT[right],
                        format(global_posture_p[metric][f"{left}_{right}"], ".17g"),
                    ]
                )

    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (SCRIPT_FILE := DATA_OUTPUT_DIR / "Figure_8_Classification_Gains_Data.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["Task", "Model", "Delta_Accuracy", "Delta_AUC", "Delta_F1", "Delta_Precision", "Delta_Recall"]
        )
        for task_key, task_label in TASK_ORDER:
            for model in MODEL_ORDER:
                values = delta_data[(task_key, model)]
                writer.writerow(
                    [
                        task_label,
                        MODEL_LABELS[model],
                        format(values["Accuracy"], ".17g"),
                        format(values["AUC"], ".17g"),
                        format(values["F1"], ".17g"),
                        format(values["Precision"], ".17g"),
                        format(values["Recall"], ".17g"),
                    ]
                )


def remove_table_borders(table: Any) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        child = borders.find(qn(tag))
        if child is None:
            child = OxmlElement(tag)
            borders.append(child)
        child.set(qn("w:val"), "nil")


def replace_docx_figures() -> None:
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.shared import Cm

    figure_paths = [
        SCRIPT_DIR / "Figure_1_FourNode_Network_v2.png",
        SCRIPT_DIR / "Figure_2_Node_Importance_v2.png",
        SCRIPT_DIR / "Figure_3_Posture_Node_Importance_v2.png",
        SCRIPT_DIR / "Figure_4_Edge_Strength_v2.png",
        SCRIPT_DIR / "Figure_5_Posture_Edge_Strength_v2.png",
        SCRIPT_DIR / "Figure_6_Global_Topology_v2.png",
        SCRIPT_DIR / "Figure_7_Posture_Global_Topology_v2.png",
        SCRIPT_DIR / "Figure_8_Classification_Gains_v2.png",
    ]
    for path in figure_paths:
        if not path.exists():
            raise FileNotFoundError(path)

    doc = Document(DOCX_EN)
    figure_table_indices = [0, 1, 2, 3, 4, 5, 6, 8]
    figure_tables = [doc.tables[index] for index in figure_table_indices]
    if len(figure_tables) != 8:
        raise ValueError("Expected eight single-cell figure tables in the manuscript")

    for table in figure_tables:
        remove_table_borders(table)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        cell = table.cell(0, 0)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        tc_pr = cell._tc.get_or_add_tcPr()
        for tag in ("w:shd", "w:tcBorders"):
            element = tc_pr.find(qn(tag))
            if element is not None:
                tc_pr.remove(element)
        for child in list(cell._tc):
            if child.tag != qn("w:tcPr"):
                cell._tc.remove(child)
        cell.add_paragraph()

    used_image_rids: set[str] = set()
    for paragraph in doc.paragraphs:
        used_image_rids.update(
            value
            for value in paragraph._p.xpath(".//a:blip/@r:embed")
            if value
        )
    for table in doc.tables:
        used_image_rids.update(
            value
            for value in table._tbl.xpath(".//a:blip/@r:embed")
            if value
        )
    for relationship_id, relationship in list(doc.part.rels.items()):
        if relationship.reltype == RT.IMAGE and relationship_id not in used_image_rids:
            doc.part.drop_rel(relationship_id)

    for table, image_path in zip(figure_tables, figure_paths, strict=True):
        cell = table.cell(0, 0)
        paragraph = cell.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_before = Cm(0)
        paragraph.paragraph_format.space_after = Cm(0)
        paragraph.add_run().add_picture(str(image_path), width=Cm(15.5))

    caption_updates = {
        "Fig. 1.": (
            "Fig. 1. Five- and four-node cardio–cerebrovascular–peripheral networks. "
            "(a) Representative five-node network from the original analysis, shown as "
            "the healthy control group average. (b) Four-node group averages for controls "
            "and participants with stroke. (c) Four-node averages across all participants "
            "in sitting, standing, supine, and 80° head-up tilt. The four-node networks "
            "contain ECG, ABP, combined bilateral MCA, and RA. Each direction is shown as "
            "a separate curved arrow, and arrow color encodes the merged MTE weight on the "
            "common scale shown by the color bar. Self-loops are not displayed."
        ),
        "Fig. 2.": (
            "Fig. 2. Differences in physiological subsystem node importance between groups "
            "and across postures. (a) Comparison between the stroke and healthy control "
            "groups. (b) Comparison across postures. Bars show mean ± SD; asterisks "
            "indicate significant comparisons at α = 0.05."
        ),
        "Fig. 3.": (
            "Fig. 3. Between-group comparisons of node importance in different postures. "
            "(a) ECG. (b) ABP. (c) MCA. (d) RA. Bars show mean ± SD; asterisks indicate "
            "significant comparisons at α = 0.05."
        ),
        "Fig. 4.": (
            "Fig. 4. Comparisons of the strength of information exchange between "
            "physiological subsystems by group and posture. (a) Comparison between healthy "
            "controls and the stroke group. (b) Comparison across postures. Bars show "
            "mean ± SD; asterisks indicate significant comparisons at α = 0.05."
        ),
        "Fig. 5.": (
            "Fig. 5. Between-group comparisons of information exchange strength for each "
            "edge in different postures. (a) ECG–ABP. (b) ECG–MCA. (c) ECG–RA. "
            "(d) ABP–MCA. (e) ABP–RA. (f) MCA–RA. Bars show mean ± SD; asterisks "
            "indicate significant comparisons at α = 0.05."
        ),
        "Fig. 6.": (
            "Fig. 6. Comparisons of global topological measures of the "
            "cardio–cerebrovascular–peripheral interaction network by group and posture. "
            "(a) Comparison of each global measure between healthy controls and the stroke "
            "group. (b) Comparison of each global measure across postures. Bars show "
            "mean ± SD; asterisks indicate significant comparisons at α = 0.05."
        ),
        "Fig. 7.": (
            "Fig. 7. Between-group comparisons of global network topology in healthy "
            "controls and participants with stroke in different postures. "
            "(a) Characteristic path length. (b) Global efficiency. (c) Clustering "
            "coefficient. (d) Local efficiency. (e) Modularity. (f) Mean edge strength. "
            "Bars show mean ± SD; asterisks indicate significant comparisons at α = 0.05."
        ),
        "Fig. 8.": (
            "Fig. 8. Gains in classification performance with network topological features "
            "relative to conventional features. Differences in (a) accuracy, (b) AUC, "
            "(c) F1 score, (d) precision, and (e) recall. Positive values indicate better "
            "performance with network features; negative values indicate lower performance."
        ),
    }
    for paragraph in doc.paragraphs:
        for prefix, replacement in caption_updates.items():
            if paragraph.text.strip().startswith(prefix):
                paragraph.text = replacement
                break

    DOCX_EN.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        suffix=".docx", prefix="BSPC_Main_Manuscript_v2_", delete=False, dir=DOCX_EN.parent
    ) as handle:
        temporary_path = Path(handle.name)
    try:
        doc.save(temporary_path)
        os.replace(temporary_path, DOCX_EN)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    shutil.copy2(DOCX_EN, DOCX_CN)


def update_figure_readme() -> None:
    content = """# BSPC Version 2 Figures

All eight manuscript figures were regenerated from the original analysis data.
Each figure is supplied as a 600 dpi PNG for Word insertion, vector PDF, and
editable SVG. Figure widths are 15.5 cm in the manuscript.

| Figure | File stem | Data source |
|---|---|---|
| 1 | `Figure_1_FourNode_Network_v2` | 6,960 raw five-node MTE matrices and `mergeNode34` |
| 2 | `Figure_2_Node_Importance_v2` | `resultNEW/node_result.xlsx` |
| 3 | `Figure_3_Posture_Node_Importance_v2` | `resultNEW/node_result.xlsx` |
| 4 | `Figure_4_Edge_Strength_v2` | `resultNEW/edge_result.xlsx` |
| 5 | `Figure_5_Posture_Edge_Strength_v2` | `resultNEW/edge_result.xlsx` |
| 6 | `Figure_6_Global_Topology_v2` | `resultNEW/GE_result.xlsx` |
| 7 | `Figure_7_Posture_Global_Topology_v2` | `resultNEW/GE_result.xlsx` |
| 8 | `Figure_8_Classification_Gains_v2` | `classification/result/delta_results.xlsx` |

Exact panel values and p values are provided in the corresponding CSV files:

- `Figure_1_Merged_4x4_Matrices.csv`
- `Figure_1_FiveNode_Example_Matrix.csv`
- `Figure_2_3_Node_Importance_Data.csv`
- `Figure_4_5_Edge_Strength_Data.csv`
- `Figure_6_7_Global_Topology_Data.csv`
- `Figure_8_Classification_Gains_Data.csv`

Figure 1 contains a representative five-node control network, four-node control
and stroke networks, and four posture-specific four-node networks. Directed
edges use a common color scale shown by the color bar instead of numeric labels.
Only off-diagonal directed edges are displayed; no self-loop is drawn.

`build_manuscript_figures_v2.py` regenerates every image, the audit tables, and
the Word manuscripts.
"""
    (SCRIPT_DIR / "README.md").write_text(content, encoding="utf-8")


def main() -> None:
    configure_style()
    FIGURE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (
        node_group,
        node_posture,
        node_posture_p,
        _,
        node_posture_group,
    ) = load_node_results()
    (
        edge_group,
        edge_posture,
        edge_posture_p,
        edge_posture_group,
    ) = load_edge_results()
    (
        global_group,
        global_posture,
        global_posture_p,
        global_posture_group,
    ) = load_global_results()
    delta_data = load_classification_delta()
    matrices, five_node_example, audit = load_figure_1_matrices()

    write_figure_1_data(matrices, five_node_example)
    (DATA_OUTPUT_DIR / "Figure_1_Aggregation_Audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_data_tables(
        node_group,
        node_posture,
        node_posture_p,
        node_posture_group,
        edge_group,
        edge_posture,
        edge_posture_p,
        edge_posture_group,
        global_group,
        global_posture,
        global_posture_p,
        global_posture_group,
        delta_data,
    )

    draw_figure_1(matrices, five_node_example)
    draw_figure_2(node_group, node_posture, node_posture_p)
    draw_figure_3(node_posture_group)
    draw_figure_4(edge_group, edge_posture, edge_posture_p)
    draw_figure_5(edge_posture_group)
    draw_figure_6(global_group, global_posture, global_posture_p)
    draw_figure_7(global_posture_group)
    draw_figure_8(delta_data)
    print("Generated Figures 1-8.")
    for path in sorted(FIGURE_OUTPUT_DIR.glob("Figure_*_v2.png")):
        print(path.name)


if __name__ == "__main__":
    main()
