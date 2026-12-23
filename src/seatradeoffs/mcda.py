"""Ranking of cells with several aims: weighted sum and TOPSIS over many random weights."""
from __future__ import annotations

import numpy as np


def normalise(x: np.ndarray, better: np.ndarray) -> np.ndarray:
    """0 is the worst and 1 the best value of each criterion; better is +1 for more, -1 for less."""
    x = np.asarray(x, float) * better
    r = x.max(0) - x.min(0)
    return (x - x.min(0)) / np.where(r > 0, r, 1)


def weighted_sum(n: np.ndarray, w: np.ndarray) -> np.ndarray:
    return n @ w.T


def topsis(n: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Closeness to the ideal cell; one column per weight set."""
    w2 = w.T**2
    up, down = np.sqrt((1 - n) ** 2 @ w2), np.sqrt(n**2 @ w2)
    return down / (up + down)


def weights(n: int = 5000, k: int = 4, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).dirichlet(np.ones(k), n)


def frequency(score: np.ndarray, share: float = 0.10) -> np.ndarray:
    """How often a cell is among the best 10%."""
    k = int(np.ceil(share * len(score)))
    top = np.argpartition(-score, k - 1, axis=0)[:k]
    return np.bincount(top.ravel(), minlength=len(score)) / score.shape[1]
