"""Choose sites for 10 GW now; the rule for the sea becomes known later.

First step: capacity x_i in cells of rule R1. When the rule is known, capacity in area that the rule closes is lost
together with its development cost and is built elsewhere, later and dearer. Two-stage linear programme, solved by
HiGHS. In any block of 3 x 3 cells at most the area of five cells may be built (wakes, assumed).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, vstack

RULES = ("r1", "r2", "r3")


@dataclass
class Problem:
    cap: np.ndarray              # GW per cell under R1
    open_: np.ndarray            # rules x cells, share of this capacity that the rule leaves
    value: np.ndarray            # worlds x cells, billion EUR per GW, net present value for society
    rule: np.ndarray             # rule index of every world
    late: float = 0.6            # billion EUR per GW: later and dearer replacement, assumed
    sunk: float = 0.168          # billion EUR per GW: development cost of lost sites (catalogue)
    blocks: list | None = None   # lists of cells; at most the area of five may be built
    target: float = 10.0


def solve(p: Problem, worlds=None, mode: str = "expected", best: np.ndarray | None = None, fix: np.ndarray | None = None, room_gw: float = np.inf) -> dict:
    """Variables: x (GW now), z (GW replaced, per world, only where the rule leaves room), t (largest regret).

    room_gw: in every world only the best cells with this much room are offered for replacement, which keeps the
    problem with all worlds small. evaluate() always offers all cells, so its values are exact for the plan found.
    """
    S = list(range(len(p.value))) if worlds is None else list(worlds)
    n = len(p.cap)
    X, at, Z, room = np.arange(n), n, {}, {}
    for s in S:
        w = np.flatnonzero(p.cap * p.open_[p.rule[s]] > 1e-9)
        w = w[np.argsort(-p.value[s][w], kind="stable")]
        room[s] = np.sort(w[np.r_[0, np.cumsum((p.cap * p.open_[p.rule[s]])[w])[:-1]] < room_gw])
        Z[s] = np.arange(at, at + len(room[s])); at += len(room[s])
    N = at + 1
    r, c, v, lo, hi = [], [], [], [], []
    def row(cols, vals, a, b):
        i = len(lo); r.extend([i] * len(cols)); c.extend(cols); v.extend(vals); lo.append(a); hi.append(b)
    row(X, np.ones(n), p.target, p.target)
    gain, ub = np.zeros((len(S), N)), np.r_[p.cap, np.zeros(N - n)]
    ub[-1] = np.inf
    for b in p.blocks or []:
        row(X[b], 1 / p.cap[b], -np.inf, 5)
    for a, s in enumerate(S):
        o, w = p.open_[p.rule[s]], room[s]
        row(np.r_[X, Z[s]], np.r_[o, np.ones(len(w))], p.target, p.target)
        for i, z in zip(w, Z[s]):
            row([X[i], z], [o[i], 1], -np.inf, p.cap[i] * o[i])
        gain[a, X] = p.value[s] * o - p.sunk * (1 - o)
        gain[a, Z[s]] = p.value[s][w] - p.late
        ub[Z[s]] = (p.cap * o)[w]
        place = np.full(n, -1); place[w] = Z[s]
        for b in p.blocks or []:
            q = place[b] >= 0
            if not q.any():
                continue                                     # nothing is added here, the rule for x is enough
            row(np.r_[X[b], place[b][q]], np.r_[o[b] / p.cap[b], 1 / p.cap[b][q]], -np.inf, 5)
        if mode == "minimax":
            q = np.flatnonzero(gain[a]); row(np.r_[q, N - 1], np.r_[gain[a, q], 1], best[s], np.inf)
    cost = np.zeros(N)
    if mode == "minimax":
        cost[-1] = 1; cost -= 1e-4 * gain.mean(0)            # among equal plans the better one on average
    else:
        cost = -gain.mean(0)
    lb = np.zeros(N)
    if fix is not None:
        lb[X], ub[X] = np.maximum(fix - 1e-9, 0), fix + 1e-9
    A, lo, hi = coo_matrix((v, (r, c)), shape=(len(lo), N)).tocsr(), np.array(lo), np.array(hi)
    eq, up, low = lo == hi, np.isfinite(hi) & (lo != hi), np.isfinite(lo) & (lo != hi)
    m = linprog(cost, A_ub=vstack([A[up], -A[low]]), b_ub=np.r_[hi[up], -lo[low]], A_eq=A[eq], b_eq=hi[eq], bounds=np.c_[lb, ub], method="highs-ipm" if len(S) > 1 else "highs")
    if m.status != 0:
        raise RuntimeError(m.message)
    return {"x": m.x[X], "value": gain @ m.x, "status": m.status}


def evaluate(p: Problem, x: np.ndarray) -> np.ndarray:
    """Value of a plan in every world with the best replacement."""
    return np.array([solve(p, [s], fix=x)["value"][0] for s in range(len(p.value))])
