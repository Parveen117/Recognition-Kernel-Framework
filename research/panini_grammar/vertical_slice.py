"""One source-bounded cross-family Pāṇinian derivation.

Compose the existing T63 nominal, T64 verbal, T68 kāraka and T67 junction
engines. The semantic frame and boundary are explicit inputs. This is a
generation profile, not a general Sanskrit parser or a new sūtra compiler.
Run with Python 3.12: python3.12 -m research.panini_grammar.vertical_slice
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from proof_lab import karaka_vibhakti_carrier as karaka
from proof_lab import lat_atmanepada as middle
from proof_lab import pada_to_line_external_sandhi as junction
from proof_lab import sup_vibhakti_resolver_ladder as nominal
from proof_lab import ting_lat_parasmaipada as verbal

NUMBER_SLOTS = {"singular": ("1s", "3s"), "dual": ("1d", "3d"), "plural": ("1p", "3p")}
ADMITTED_VOICED_ONSETS = {"g", "bh", "l"}  # gam, bhU and labh in this profile only


def _r_8_3_17_long_a_before_selected_onset(line: junction.Line) -> junction.Line | None:
    """The ru → y edge of 8.3.17, only for the two selected voiced onsets."""
    for i, pada in enumerate(line[:-1]):
        if pada[-2:] == ("A", "ru") and line[i + 1][:1] and line[i + 1][0] in ADMITTED_VOICED_ONSETS:
            return line[:i] + (pada[:-1] + ("y",),) + line[i + 1:]
    return None


def _r_8_3_22_long_a_before_selected_onset(line: junction.Line) -> junction.Line | None:
    """The following y-lopa under 8.3.22, on those two admitted seams."""
    for i, pada in enumerate(line[:-1]):
        if pada[-2:] == ("A", "y") and line[i + 1][:1] and line[i + 1][0] in ADMITTED_VOICED_ONSETS:
            return line[:i] + (pada[:-1],) + line[i + 1:]
    return None


PROFILE_JUNCTION_RULES = junction.RULES + [
    ("8.3.17", _r_8_3_17_long_a_before_selected_onset),
    ("8.3.22", _r_8_3_22_long_a_before_selected_onset),
]

_GAM_ORACLE = {
    # The code derives these independently. They check the finite source
    # contract, and a failed comparison refuses the licensed result.
    "singular": {"pre": "rAmas", "pause": "rAmaH", "verb": "gacchati",
                 "joined": "rAmo gacchati", "junction": ["8.2.66", "6.1.114", "6.1.87"]},
    "dual": {"pre": "rAmau", "pause": "rAmau", "verb": "gacchataH",
             "joined": "rAmau gacchataH", "junction": []},
    "plural": {"pre": "rAmAs", "pause": "rAmAH", "verb": "gacchanti",
               "joined": "rAmA gacchanti", "junction": ["8.2.66", "8.3.17", "8.3.22"]},
}
SOURCE_ORACLE = {
    "gam": _GAM_ORACLE,
    "bhU": {
        "singular": {"pre": "rAmas", "pause": "rAmaH", "verb": "bhavati",
                     "joined": "rAmo bhavati", "junction": ["8.2.66", "6.1.114", "6.1.87"]},
        "dual": {"pre": "rAmau", "pause": "rAmau", "verb": "bhavataH",
                 "joined": "rAmau bhavataH", "junction": []},
        "plural": {"pre": "rAmAs", "pause": "rAmAH", "verb": "bhavanti",
                   "joined": "rAmA bhavanti", "junction": ["8.2.66", "8.3.17", "8.3.22"]},
    },
    "labh": {
        "singular": {"pre": "rAmas", "pause": "rAmaH", "verb": "labhate",
                     "joined": "rAmo labhate", "junction": ["8.2.66", "6.1.114", "6.1.87"]},
        "dual": {"pre": "rAmau", "pause": "rAmau", "verb": "labhete",
                 "joined": "rAmau labhete", "junction": []},
        "plural": {"pre": "rAmAs", "pause": "rAmAH", "verb": "labhante",
                   "joined": "rAmA labhante", "junction": ["8.2.66", "8.3.17", "8.3.22"]},
    },
}


DEFAULT_REQUEST = {
    "input_kind": "lexical_frame",
    "register": "Classical_unaccented",
    "agent_lexeme": "rAma",
    "agent_role": "agent",
    "agent_number": "singular",
    "root_lexeme": "gam",
    "root_sense": "motion",
    "preverb": "",
    "voice": "kartari",
    "lakara": "laT",
    "person": "prathama",
    "verb_number": "singular",
    "boundary": "samhita",
}


def _iast(s: str) -> str:
    """Only the Roman tokens admitted by this single profile occur here."""
    return s.translate(str.maketrans({"A": "ā", "H": "ḥ"}))


def _result(status: str, reason: str, request: dict[str, Any]) -> dict[str, Any]:
    return {"status": status, "reason": reason, "request": request}


def _snapshot(state: tuple, renderer: Callable[[tuple], str]) -> dict[str, Any]:
    result: dict[str, Any] = {"surface": _iast(renderer(state))}
    if len(state) == 3 and isinstance(state[-1], frozenset):
        result["phones"] = [list(p) for p in state[:2]]
        result["features"] = sorted(state[-1])
    elif len(state) == 4 and isinstance(state[-1], frozenset):
        result["phones"] = [list(p) for p in state[:3]]
        result["features"] = sorted(state[-1])
    else:
        result["padas"] = [list(p) for p in state]
    return result


def _replay(initial: tuple, rules: list[tuple[str, Callable]], path: list[str],
            renderer: Callable[[tuple], str], source: str) -> tuple[tuple, list[dict[str, Any]]]:
    by_id = dict(rules)
    if len(by_id) != len(rules):
        raise ValueError("this profile requires unique rule IDs per phase")
    state = initial
    events = []
    for sid in path:
        successor = by_id[sid](state)
        if successor is None or successor == state:
            raise AssertionError(f"source path is not replayable at {sid}")
        events.append({"rule": sid, "source": source,
                       "before": _snapshot(state, renderer),
                       "after": _snapshot(successor, renderer)})
        state = successor
    return state, events


def generate(request: dict[str, Any], *,
             sandhi_rules: list[tuple[str, Callable]] | None = None) -> dict[str, Any]:
    """Return a licensed derivation, an unsupported domain or a rejected frame.

    The optional rule set is an audit hook for the junction, not an extension
    to the published linguistic domain. It lets a missing-rule control fail.
    """
    if not isinstance(request, dict):
        return _result("unsupported", "a complete lexical-frame object is required", {})
    extra = set(request) - set(DEFAULT_REQUEST)
    missing = set(DEFAULT_REQUEST) - set(request)
    if missing or extra:
        return _result("unsupported", f"frame fields missing={sorted(missing)} extra={sorted(extra)}", request)
    if not all(isinstance(value, str) for value in request.values()):
        return _result("unsupported", "every frame field must be a string", request)
    if request["input_kind"] != "lexical_frame":
        return _result("unsupported", "surface analysis is outside this generation profile", request)
    for field, admitted in DEFAULT_REQUEST.items():
        if field not in {"boundary", "agent_number", "verb_number", "root_lexeme", "root_sense"} and request[field] != admitted:
            return _result("unsupported", f"{field}={request[field]!r} is outside this profile", request)
    if (request["root_lexeme"], request["root_sense"]) not in {("gam", "motion"), ("bhU", "being"), ("labh", "obtain")}:
        return _result("unsupported", "root and sense must be selected gam/motion, bhU/being or labh/obtain", request)
    if request["agent_number"] not in {"singular", "dual", "plural"} or request["verb_number"] not in {"singular", "dual", "plural"}:
        return _result("unsupported", "number must be singular, dual or plural", request)
    if request["agent_number"] != request["verb_number"]:
        return _result("rejected", "agent and finite verb number disagree in this strict frame", request)
    if request["boundary"] not in {"samhita", "avasana"}:
        return _result("unsupported", "boundary must be samhita or avasana", request)
    number = request["agent_number"]
    noun_slot, verb_slot = NUMBER_SLOTS[number]
    oracle = SOURCE_ORACLE[request["root_lexeme"]][number]

    role_frame = {
        "verb": {"form": f"selected {request['root_lexeme']} laT", "voice": "kartari", "person": "prathama"},
        "nominals": [{"stem": request["agent_lexeme"], "rel": request["agent_role"]}],
    }
    role = karaka.assign(role_frame)["rAma"]
    if role["saṃjñā"] != "kartā" or role["vibhakti"] != 1 or not role["abhihita"]:
        raise AssertionError("the inherited kāraka/vibhakti contract changed")

    # T63's pause rules are deliberately withheld until the boundary is known.
    pre_pausal = [r for r in nominal.RULES if r[0] not in {"8.2.66", "8.3.15"}]
    noun_initial = nominal.inputs()[noun_slot]
    noun_pre, noun_path = nominal.derive(noun_initial, pre_pausal)
    noun_replayed, noun_events = _replay(noun_initial, pre_pausal, noun_path,
                                         nominal.surface, "T63/PG1")
    if noun_pre != noun_replayed or nominal.surface(noun_pre) != oracle["pre"]:
        raise AssertionError("the nominative has lost its pre-pause su history")

    verb_engine = middle if request["root_lexeme"] == "labh" else verbal
    verb_inputs = verb_engine.inputs()
    verb_initial = verb_inputs[f"{request['root_lexeme']}:{verb_slot}"]
    domains = (middle.grammar_wide(verb_inputs, middle.RULES) if verb_engine is middle
               else verbal.grammar_wide_domains(verb_inputs, nominal))
    verb, verb_path = verb_engine.derive(verb_initial, verb_engine.RULES, dom=domains)
    verb_replayed, verb_events = _replay(verb_initial, verb_engine.RULES, verb_path,
                                        verb_engine.surface, "T66/PG1" if verb_engine is middle else "T64/PG1")
    if verb != verb_replayed or verb_engine.surface(verb) != oracle["verb"]:
        raise AssertionError("the selected present derivation changed")

    event_paths = {
        "karaka": [
            {"rule": role["saṃjñā_sūtra"], "source": "T68", "result": role["saṃjñā"]},
            {"rule": "3.4.69/2.3.1", "source": "T68", "result": "kartā expressed by tiṅ"},
            {"rule": role["vibhakti_sūtra"], "source": "T68", "result": "nominative"},
        ],
        "nominal": noun_events,
        "verbal": verb_events,
        "junction": [],
    }
    if request["boundary"] == "avasana":
        paused, pause_path = nominal.derive(noun_initial, nominal.RULES)
        pause_replayed, pause_events = _replay(noun_initial, nominal.RULES,
                                               pause_path, nominal.surface, "T63/PG1")
        if paused != pause_replayed or nominal.surface(paused) != oracle["pause"]:
            raise AssertionError("the avasāna readout changed")
        if pause_path[:len(noun_path)] != noun_path:
            raise AssertionError("the pre-pause nominal path is not a prefix")
        event_paths["junction"] = pause_events[len(noun_events):]
        readout = {"nominal": _iast(nominal.surface(paused)),
                   "verb": _iast(verb_engine.surface(verb)), "joined": None}
    else:
        line_initial = (junction.tok(nominal.surface(noun_pre)),
                        junction.tok(verb_engine.surface(verb)))
        chosen_rules = PROFILE_JUNCTION_RULES if sandhi_rules is None else sandhi_rules
        line, line_path = junction.derive(line_initial, chosen_rules)
        replayed, line_events = _replay(line_initial, chosen_rules, line_path,
                                        junction.render, "T67/6.1.114")
        if line != replayed:
            raise AssertionError("the junction path is not replayable")
        if junction.render(line) != oracle["joined"] or line_path != oracle["junction"]:
            raise AssertionError("the composed path disagrees with the independent source profile")
        event_paths["junction"] = line_events
        readout = {"nominal": None, "verb": _iast(verb_engine.surface(verb)),
                   "joined": _iast(junction.render(line))}

    return {
        "status": "licensed", "request": request, "readout": readout,
        "events": event_paths,
        "source_boundary": "T63/T64/T66/T68/T67 on three declared Classical roots; no parser or global grammar claim",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, help="JSON lexical-frame object; omit for the declared example")
    args = parser.parse_args()
    request = json.loads(args.request.read_text(encoding="utf-8")) if args.request else DEFAULT_REQUEST.copy()
    print(json.dumps(generate(request), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
