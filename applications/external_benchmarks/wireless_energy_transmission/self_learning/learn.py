"""WPT-04 offline contextual learning. Integer energy in pJ. Python 3.12."""
import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

TRAIN_D, TRAIN_P = (5, 10, 20, 40), (10, 50, 100, 300)
TEST_D, TEST_P = (60, 100, 200, 500), (150, 500, 1000)
FAMILIES = ("clear", "variable", "obstructed", "fast", "reversed")
POLICIES = ("recognition", "matched", "global", "unpooled", "discounted",
            "always", "never", "bound", "oracle")
UNIT = 10**12


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n"


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def sample(rng, family, previous):
    switch = (4, 22, 12, 75, 22)[family]
    latent = previous ^ int(rng.randrange(100) < switch)
    hint = latent ^ int(rng.randrange(100) < 12) ^ int(family == 4)
    a = rng.choice((0, 8, 16, 24, 32, 40, 48))
    b = rng.randrange(25, 51) if latent else rng.randrange(0, 18)
    b = min(b, next_limit[a])
    if family == 3 and rng.randrange(2):
        b = rng.randrange(next_limit[a] + 1)
    error = rng.randrange(-3, 4)
    real = 50 + a
    measured = 50 + b if b + error - 3 > a else real
    require(a*a + b*b <= 2500 and real <= measured <= 100, "passivity")
    return latent, hint, real, measured


next_limit = {a: max(b for b in range(51) if b*b+a*a <= 2500)
              for a in range(0, 49, 8)}


def train_batch(model, rng, size, state):
    for _ in range(size):
        family = rng.randrange(2)
        state[family], hint, real, measured = sample(rng, family, state[family])
        distance, power = rng.choice(TRAIN_D), rng.choice(TRAIN_P)
        key = f"{hint}/{real}"
        delta = measured - real
        row = model["memory"].setdefault(key, [0, 0])
        row[0] += delta
        row[1] += 1
        pair = model["classical"].setdefault(key, [0, 0, 0])
        pair[0] += real
        pair[1] += measured
        pair[2] += 1
        local = model["cells"].setdefault(f"{key}/{distance}/{power}", [0, 0])
        local[0] += delta
        local[1] += 1
        old = model["discounted"].get(key, delta * 10000)
        model["discounted"][key] = (31 * old + delta * 10000 + 16) // 32
        model["global"][0] += delta
        model["global"][1] += 1


def train(seconds=0, count=None, sustained=False):
    seed = 41029 if sustained else 41017
    rng, state = random.Random(seed), [0, 1]
    model = dict(seed=seed, memory={}, classical={}, cells={}, discounted={},
                 **{"global": [0, 0]})
    start = time.monotonic_ns()
    logs = []
    boundary = 600
    while True:
        steps = model["global"][1]
        if count is not None and steps >= count:
            break
        elapsed = time.monotonic_ns() - start
        if seconds and len(logs) == 12:
            break
        size = min(4096, count-steps) if count is not None else 4096
        train_batch(model, rng, size, state)
        if seconds and time.monotonic_ns()-start >= boundary*10**9:
            logs.append(dict(target_s=boundary, elapsed_ns=time.monotonic_ns()-start,
                             steps=model["global"][1], model_sha256=digest(model)))
            print(encode(logs[-1]), flush=True)
            boundary += 600
    elapsed = time.monotonic_ns()-start
    if seconds:
        require(len(logs) == 12 and elapsed >= seconds*10**9, "incomplete sustained run")
    return model, dict(training_ns=elapsed, checkpoints=logs)


def decisions(model, hint, real, distance, power):
    key = f"{hint}/{real}"
    # A pilot consumes 6% of the input plus 0.4 J in a one-second slot.
    cost = 6*power + 40
    free = 100*power - cost
    def pays(row):
        gain, n = row
        return free*gain > cost*real*n
    x, y, n = model["classical"][key]
    a = real - 50
    return dict(recognition=pays(model["memory"][key]),
                matched=free*y > 100*power*x,
                **{"global": pays(model["global"])},
                unpooled=pays(model["cells"].get(f"{key}/{distance}/{power}",
                                                  model["global"])),
                discounted=pays((model["discounted"][key], 10000)),
                always=True, never=False,
                bound=(2500-a*a)*free*free > (real*100*power-50*free)**2)


def evaluate(model):
    before = digest(model)
    require(set(TRAIN_D).isdisjoint(TEST_D) and set(TRAIN_P).isdisjoint(TEST_P), "split")
    require(sum(v[1] for v in model["memory"].values()) == model["global"][1], "counts")
    for k, (delta, n) in model["memory"].items():
        x, y, m = model["classical"][k]
        require((delta, n) == (y-x, m) and n > 0, "matched learner")
    groups = {}
    def empty():
        return {p: dict(input_pJ=0, useful_pJ=0, pilot_pJ=0, probes=0,
                        below_1mJ=0, wins_vs_recognition=0, ties=0, losses_vs_recognition=0)
                for p in POLICIES}
    for family, name in enumerate(FAMILIES):
        for d in TEST_D:
            for power in TEST_P:
                rng = random.Random(model["seed"]*10**8 + family*10**6 + d*1000 + power)
                state = rng.randrange(2)
                rows = empty()
                for _ in range(256):
                    state, hint, real, post = sample(rng, family, state)
                    flags = decisions(model, hint, real, d, power)
                    require(flags["recognition"] == flags["matched"], "matched flag")
                    tx = power*UNIT
                    pilot = tx*6//100 + 4*UNIT//10
                    # All policies have the same capped source-conversion factor.
                    attenuation = (100, 75, 25, 65, 75)[family]
                    conversion = 80 if power <= 300 else 70 if power <= 500 else 55
                    def delivered(budget, capture):
                        return budget*capture*attenuation*conversion//(100**3*d*d)
                    stop = delivered(tx, real)
                    buy = delivered(tx-pilot, post)
                    flags["oracle"] = buy > stop
                    require(flags["bound"] or buy <= stop, "bound missed a gain")
                    reference = buy if flags["recognition"] else stop
                    for policy, probe in flags.items():
                        val = buy if probe else stop
                        spent = pilot if probe else 0
                        require(0 <= val <= tx-spent, "energy balance")
                        r = rows[policy]
                        r["input_pJ"] += tx
                        r["useful_pJ"] += val
                        r["pilot_pJ"] += spent
                        r["probes"] += int(probe)
                        r["below_1mJ"] += int(val < 10**9)
                        r["wins_vs_recognition"] += int(val > reference)
                        r["ties"] += int(val == reference)
                        r["losses_vs_recognition"] += int(val < reference)
                groups[f"{name}/{d}/{power}"] = rows
    require(digest(model) == before, "model changed during evaluation")
    def sum_rows(subset):
        totals = empty()
        for group in subset:
            for p, r in group.items():
                for k, v in r.items():
                    totals[p][k] += v
        return totals
    overall = sum_rows(groups.values())
    require(overall["recognition"] == overall["matched"], "matched totals")
    from fractions import Fraction
    macro = {p: str(sum(Fraction(v[p]["useful_pJ"], v[p]["input_pJ"])
                        for v in groups.values())/len(groups)) for p in POLICIES}
    return dict(schema="WPT-04.1", model_sha256=before, training_steps=model["global"][1],
                cases=len(groups)*256, pooled=overall, mean_case_efficiency=macro,
                families={name: sum_rows([v for k,v in groups.items() if k.startswith(name+"/")])
                          for name in FAMILIES}, cells=groups)


def main():
    require(sys.version_info[:2] == (3,12), "requires Python 3.12")
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["short", "sustained", "check", "replay"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    def read(name):
        return json.loads((root/name).read_text())
    if args.mode in ("short", "sustained"):
        root.mkdir(parents=True, exist_ok=False)
        long_run = args.mode == "sustained"
        model, timing = train(7200 if long_run else 0, None if long_run else 7200, long_run)
        (root/"model.json").write_text(encode(model))
        start = time.monotonic_ns()
        certificate = evaluate(read("model.json"))
        timing["evaluation_ns"] = time.monotonic_ns()-start
        (root/"certificate.json").write_text(encode(certificate))
        (root/"timing.json").write_text(encode(timing))
    model, timing = read("model.json"), read("timing.json")
    require(model["seed"] in (41017,41029), "seed")
    sustained = model["seed"] == 41029
    if sustained:
        logs = timing["checkpoints"]
        require([v["target_s"] for v in logs] == list(range(600,7201,600)), "schedule")
        prev = 0
        for row in logs:
            require(row["steps"] > prev and row["target_s"]*10**9 <= row["elapsed_ns"]
                    <= timing["training_ns"], "checkpoint timing")
            prev = row["steps"]
        require(prev == model["global"][1] and logs[-1]["model_sha256"] == digest(model), "last")
    else:
        require(model["global"][1] == 7200 and not timing["checkpoints"], "short")
    if args.mode == "replay":
        regenerated, _ = train(count=model["global"][1], sustained=sustained)
        require(regenerated == model, "retraining mismatch")
    require(encode(evaluate(model)) == (root/"certificate.json").read_text(), "certificate")
    print("PASS", model["global"][1], digest(model), timing["training_ns"], flush=True)


if __name__ == "__main__":
    main()
