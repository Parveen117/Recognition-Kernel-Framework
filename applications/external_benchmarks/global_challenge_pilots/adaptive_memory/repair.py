"""Past-only forecast repair. A calendar day advances the clock even without a label."""
from collections import deque
from statistics import median

import numpy as np

from learner import MIN_ROWS, WINDOW

LAMBDA = 0.1 / 14
PENALTY = np.diag([LAMBDA]*14 + [1.0]*7)


def weekday_change(history):
    """Same transition in each of the preceding twelve weeks, in level units."""
    t = len(history)
    pairs = [(history[i], history[i-1]) for i in range(t-7, max(0, t-85), -7)]
    changes = [y-x for y, x in pairs if x is not None and y is not None]
    return round(median(changes)) if len(changes) >= 4 else 0


def design(past, phase):
    if len(past) != 14 or None in past or sum(past) == 0:
        return None
    scale = sum(past)/14
    x = np.zeros(21)
    x[:14] = np.array(past[::-1])/scale-1
    x[14+phase] = 1
    return x, scale


def fit(history):
    xs, ys = [], []
    for t in range(max(14, len(history)-WINDOW), len(history)):
        pair = design(history[t-14:t], t % 7)
        if pair is None or history[t] is None:
            continue
        x, scale = pair
        xs.append(x)
        ys.append((history[t]-history[t-1])/scale)
    if len(ys) < MIN_ROWS:
        return None
    x, y = np.array(xs), np.array(ys)

    def estimate(weight):
        weighted = x.T * weight
        return np.linalg.solve(weighted @ x + PENALTY, weighted @ y)

    plain = robust = estimate(np.ones(len(y)))
    for _ in range(3):
        residual = y - x @ robust
        mad = np.median(abs(residual-np.median(residual)))
        bound = 1.345*max(1e-6, 1.4826*mad)
        robust = estimate(np.minimum(1.0, bound/np.maximum(abs(residual), 1e-12)))
    return plain, robust


def supported_fraction(records, day, agrees, ordered=True):
    """Weighted absolute-error minimizer on [0,1]. Lower endpoint on ties."""
    votes = [(1.0, 0.05)]
    for t, same, delta, response, scale in records:
        age = day-t
        if age < 1:
            raise ValueError("outcome has not matured")
        if age > 84 or not delta:
            continue
        factor = (2.0 if same == agrees else 1.0)*2**(-(age-1)/28) if ordered else 1.0
        votes.append((response/delta, factor*abs(delta)/scale))
    cutoff = sum(w for _, w in votes)/2
    mass = 0.0
    for ratio, weight in sorted(votes):
        mass += weight
        if mass >= cutoff:
            return min(1.0, max(0.0, ratio))
    raise ArithmeticError("invalid vote weights")


class Repair:
    def __init__(self):
        self.records = deque(maxlen=84)
        self.first = None
        self.expected = None
        self.pending = None

    def issue(self, history):
        day = len(history)
        if self.pending is not None or (self.expected is not None and self.expected != day):
            raise ValueError("settle once and advance by one calendar day")
        if day < 14:
            raise ValueError("need a 14-day calendar prefix")
        if self.first is None:
            self.first = day
        if (day-self.first) % 7 == 0:
            self.coefs = fit(history)
        self.pending = (day, None)
        p = history[-1]
        if p is None:
            return None, dict(status="request_origin")
        seasonal = weekday_change(history)
        phase_level = max(0, p+seasonal)
        pair = design(history[-14:], day % 7)
        if pair is None or self.coefs is None:
            mode = "weekday_or_persistence"
            plain = joint = phase_level
            scale = max(1, p)
        else:
            mode = "full"
            x, scale = pair
            plain, joint = [max(0, round(p+scale*float(x @ b))) for b in self.coefs]
        delta = joint-p
        agrees = delta*seasonal > 0
        a = supported_fraction(self.records, day, agrees)
        b = supported_fraction(self.records, day, agrees, ordered=False)
        self.pending = (day, (agrees, delta, p, scale))
        preds = dict(v2=round(p+a*delta), unordered=round(p+b*delta),
                     uncalibrated=joint, phase_ridge=plain, weekday_change=phase_level)
        return preds, dict(status=mode, agreement=agrees, gain=round(a, 12),
                           unordered_gain=round(b, 12))

    def settle(self, actual):
        if self.pending is None:
            raise ValueError("issue first")
        t, record = self.pending
        if record is not None and actual is not None:
            agree, delta, p, scale = record
            self.records.append((t, agree, delta, actual-p, scale))
        self.expected = t+1
        self.pending = None
