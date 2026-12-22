"""Learn lag contrasts and trial them on the following block. No I/O or live actions."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge

PAIRS = tuple(combinations(range(1, 15), 2))
LEFT, RIGHT = np.array(PAIRS).T - 1
BLOCK, WINDOW, MIN_ROWS = 28, 168, 84


def features(history):
    """Only the prefix preceding the target is visible. Order is newest first."""
    past = history[-14:]
    if len(past) < 14 or None in past or sum(past) <= 0:
        return None
    z = np.array(past[::-1], dtype=float)
    scale = float(z.mean())
    return (z[LEFT] - z[RIGHT]) / scale, scale


def examples(history):
    xs, ys = [], []
    for t in range(max(14, len(history)-WINDOW), len(history)):
        if history[t] is None:
            continue
        f = features(history[t-14:t])
        if f is not None:
            x, scale = f
            xs.append(x)
            ys.append((history[t] - history[t-7]) / scale)
    return np.asarray(xs), np.asarray(ys)


@dataclass(frozen=True)
class Rule:
    name: str
    terms: tuple = ()

    def level(self, history, f):
        if self.name == "persistence" or len(history) < 7 or history[-7] is None:
            return history[-1]
        if self.name == "weekly":
            return history[-7]
        if f is None:
            return history[-1]
        x, scale = f
        return adjusted(history, scale, sum(w*x[j] for j, w in self.terms))

    def describe(self):
        return [self.name, [[*PAIRS[j], round(w, 12)] for j, w in self.terms]]


PERSIST, WEEK = Rule("persistence"), Rule("weekly")


def adjusted(history, scale, delta):
    return max(0, round(history[-7] + scale * float(delta)))


def discover(x, y):
    """Greedy normalized matching pursuit, refitting the selected span each step."""
    if len(y) < MIN_ROWS:
        return None
    norm = np.linalg.norm(x, axis=0)
    usable = norm > 1e-12
    chosen, residual, weights = [], y, []
    for _ in range(3):
        score = np.divide(abs(x.T @ residual), norm,
                          out=np.zeros(len(norm)), where=usable)
        j = int(score.argmax())
        if score[j] <= 1e-12:
            break
        chosen.append(j)
        usable[j] = False
        weights = np.linalg.lstsq(x[:, chosen], y, rcond=1e-10)[0]
        residual = y - x[:, chosen] @ weights
    return Rule("learned", tuple(zip(chosen, map(float, weights)))) if chosen else WEEK


def decide(active, shadow, sums, n):
    """Only matured, common-date trial losses may replace the active rule."""
    if n < 21 or shadow is None:
        return active, "insufficient"
    options = (active, PERSIST, WEEK, shadow)
    k = min(range(4), key=sums.__getitem__)
    if sums[k] >= sums[0] or 100*sums[k] > 99*sums[0]:
        return active, "retain"
    new = options[k]
    action = "adopt" if new.name == "learned" else "fallback_" + new.name
    return new, action


class Trial:
    """Issue once then settle once. A new shadow never competes on its fitting rows."""
    def __init__(self, frozen):
        self.frozen = frozen
        self.active = PERSIST
        self.shadow = None
        self.pending = None
        self.online = np.zeros(len(PAIRS))
        self.age = 0
        self.loss = [0]*4
        self.count = 0

    def refit(self, history):
        action = "start"
        if self.age:
            self.active, action = decide(self.active, self.shadow, self.loss, self.count)
        x, y = examples(history)
        self.shadow = discover(x, y)
        event = dict(action=action, paired=self.count, losses=self.loss,
                     active=self.active.describe(), rows=len(y),
                     shadow=self.shadow.describe() if self.shadow is not None else None)
        self.loss, self.count = [0]*4, 0
        if self.shadow is not None:
            self.ridge = Ridge(alpha=0.1, fit_intercept=False).fit(x, y)
            self.boost = GradientBoostingRegressor(
                n_estimators=32, learning_rate=0.05, max_depth=2, random_state=17
            ).fit(x, y)
        return event

    def issue(self, history, legacy):
        if self.pending is not None:
            raise RuntimeError("unsettled forecast")
        event = self.refit(history) if self.age % BLOCK == 0 else None
        self.pending = (None, None, None)
        if not history or history[-1] is None:
            return None, "request_origin", event
        if legacy is None:
            raise ValueError("missing legacy forecast for available origin")
        f = features(history)
        p = history[-1]
        weekly = WEEK.level(history, f)
        frozen = self.frozen.level(history, f)
        immediate = (self.shadow or PERSIST).level(history, f)
        active = self.active.level(history, f)
        change = p if len(history) < 8 or None in (history[-7], history[-8]) else max(
            0, weekly + p - history[-8])
        ridge = boost = online = p
        if f is not None:
            x, scale = f
            online = adjusted(history, scale, x @ self.online)
            if self.shadow is not None:
                ridge = adjusted(history, scale, self.ridge.predict(x[None])[0])
                boost = adjusted(history, scale, self.boost.predict(x[None])[0])
        levels = (active, p, weekly, immediate) if self.shadow is not None else None
        self.pending = (levels, f, weekly)
        out = dict(gated=active, persistence=p, weekly=weekly, weekly_change=change,
                   legacy11=legacy, frozen_de=frozen,
                   uniform=round((p+weekly+frozen+immediate)/4),
                   immediate=immediate, ridge=ridge, boost=boost, online=online)
        status = ("incomplete_lags" if f is None else
                  "insufficient_training" if self.shadow is None else "issued")
        return out, status, event

    def settle(self, actual):
        if self.pending is None:
            raise RuntimeError("no issued forecast")
        levels, f, weekly = self.pending
        if actual is not None and f is not None:
            x, scale = f
            err = (actual-weekly)/scale - x @ self.online
            self.online += 0.25 * err * x / (1e-8 + x @ x)
        if actual is not None and levels is not None:
            self.count += 1
            self.loss = [a+abs(b-actual) for a, b in zip(self.loss, levels, strict=True)]
        self.pending = None
        self.age += 1
