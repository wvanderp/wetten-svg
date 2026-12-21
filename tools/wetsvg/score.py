"""Fidelity and simplicity scores, 0-1, higher is better (SPEC §7.2). Stub."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .config import LawConfig
from .project import Project

if TYPE_CHECKING:
    import numpy as np


def register(render: np.ndarray, source: np.ndarray) -> np.ndarray:
    """Fit the render onto the figure's bounding box in the source (SPEC §7.2).

    Scale and translation only. Every fidelity score runs on the registered render, because
    the viewBox is the class grid and not the size of the source.
    """
    raise NotImplementedError("registration (SPEC §7.2)")


def blurred_ssim(registered: np.ndarray, source: np.ndarray) -> float:
    """SSIM after a Gaussian blur that hides anti-aliasing and JPEG noise (SPEC §7.2)."""
    raise NotImplementedError("blurred SSIM (SPEC §7.2)")


def shape_distance(registered: np.ndarray, source: np.ndarray) -> tuple[float, float]:
    """Scores from the symmetric chamfer and 95th-percentile Hausdorff distance (SPEC §7.2).

    Measured between edges and normalized to the diagonal.
    """
    raise NotImplementedError("shape distance (SPEC §7.2)")


def simplicity(svg: Path, config: LawConfig) -> float:
    """Weighted score of size and complexity against the class budget (SPEC §7.2)."""
    raise NotImplementedError("simplicity (SPEC §7.2)")


def score_file(svg: Path, project: Project) -> dict[str, float]:
    """Compute all scores of one SVG and write them to ``qa.last_score`` (SPEC §7.2).

    The keys are those of ``qa.last_score.values`` in the sidecar schema.
    """
    raise NotImplementedError("score (SPEC §7.2)")
