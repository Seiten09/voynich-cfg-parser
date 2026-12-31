#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Blind semantic validation audit for voynich-cfg-parser outputs.

Input: the parser's JSON result object (with a flat "tokens" array), or its
CSV token records. IVTFF input to the parser is required to provide loci.
Only VALID_CFG records are included; all six slots are retained. The parser
does not export section labels.
Lexicon JSON: {"<core>": "<domain_tag>", ...}

Stage 1 writes blinded_eval_set.json and a private unblind_key.json.
Stage 4 runs a dictionary-shuffle null test over the real folios.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import random
import statistics
import sys
from collections import Counter, OrderedDict

SLOTS = ("prefix", "mantle", "gallows", "core", "tally", "suffix")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def _token(tok):
    slots = {}
    for slot in SLOTS:
        if slot not in tok or (tok[slot] is not None and not isinstance(tok[slot], str)):
            raise ValueError(f"missing or invalid {slot} slot")
        slots[slot] = tok[slot] or ""
    if not slots["core"]:
        raise ValueError("VALID_CFG record has no core")
    return slots


def load_folios(path):
    """Group valid parser records by IVTFF folio and locus."""
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as fh:
            records = list(csv.DictReader(fh))
    else:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict) or not isinstance(raw.get("tokens"), list):
            raise ValueError("parser JSON must contain a tokens array")
        records = raw["tokens"]

    folios = {}
    for record in records:
        if not isinstance(record, dict) or "status" not in record:
            raise ValueError("parser record is missing status")
        if record["status"] != "VALID_CFG":
            continue
        locus = record.get("locus")
        if not isinstance(locus, str):
            raise ValueError("valid parser records require an IVTFF locus")
        folio, separator, line = locus.partition(".")
        if not separator or not folio or not line:
            raise ValueError(f"invalid IVTFF locus: {locus!r}")
        token = _token(record)
        folios.setdefault(folio, OrderedDict()).setdefault(line, []).append(token)
    if not folios:
        raise ValueError("no folios or valid tokens loaded from parser output")
    return [
        {"folio": folio, "section": "", "lines": list(lines.values())}
        for folio, lines in sorted(folios.items())
    ]


def load_lexicon(path):
    with open(path, encoding="utf-8") as fh:
        return {str(k): str(v) for k, v in json.load(fh).items()}


def blind_id(seed, kind, folio):
    return hashlib.sha256(f"{seed}|{kind}|{folio}".encode("utf-8")).hexdigest()


def make_decoy(folio, rng):
    """Shuffle cores and nonempty suffixes while retaining six-slot grammar."""
    lines = [[dict(t) for t in line] for line in folio["lines"]]
    toks = [t for line in lines for t in line]
    cores = [t["core"] for t in toks]
    # Valid parser records have already passed the core-required grammar.
    # Shuffle only the Core values; Prefix, Mantle, Gallows, and Tally stay
    # byte-for-byte in their original slots. Keep standalone "o" out of bare
    # Core-only positions, since "o" is a standalone delimiter in this grammar.
    rng.shuffle(cores)
    for token, core in zip(toks, cores):
        token["core"] = core
    for i, token in enumerate(toks):
        bare = not any(token[slot] for slot in ("prefix", "mantle", "gallows", "tally", "suffix"))
        if bare and token["core"] == "o":
            replacement = next(
                (j for j, other in enumerate(toks)
                 if j != i
                 and other["core"] != "o"
                 and any(other[slot] for slot in ("prefix", "mantle", "gallows", "tally", "suffix"))),
                None,
            )
            if replacement is not None:
                toks[i]["core"], toks[replacement]["core"] = (
                    toks[replacement]["core"], toks[i]["core"]
                )
    with_suffix = [t for t in toks if t["suffix"]]
    sufs = [t["suffix"] for t in with_suffix]
    rng.shuffle(sufs)
    for t, s in zip(with_suffix, sufs):
        t["suffix"] = s
    return {"folio": folio["folio"], "section": folio["section"], "lines": lines}


def build_blinded_set(folios, seed, rng):
    """Return (blinded_eval_set, unblind_key). Folio IDs/sections are removed."""
    items = []
    for f in folios:
        items.append((False, f))
    for f in folios:
        items.append((True, make_decoy(f, rng)))
    entries = []
    for is_decoy, f in items:
        kind = "decoy" if is_decoy else "real"
        entries.append(
            {
                "id": blind_id(seed, kind, f["folio"]),
                "lines": f["lines"],
                "_key": {"folio": f["folio"], "section": f["section"], "is_decoy": is_decoy},
            }
        )
    rng.shuffle(entries)
    blinded = {"items": [{"id": e["id"], "lines": e["lines"]} for e in entries]}
    key = {e["id"]: e["_key"] for e in entries}
    return blinded, key


def folio_core_counts(folio):
    return Counter(t["core"] for line in folio["lines"] for t in line)


def coherence(counts, lexicon):
    """Probability that two distinct tagged core tokens in a folio share a domain."""
    tags = Counter()
    for core, n in counts.items():
        tag = lexicon.get(core)
        if tag is not None:
            tags[tag] += n
    total = sum(tags.values())
    if total < 2:
        return None
    same = sum(n * (n - 1) for n in tags.values())
    return same / (total * (total - 1))


def mean_coherence(all_counts, lexicon):
    vals = [v for v in (coherence(c, lexicon) for c in all_counts) if v is not None]
    return statistics.fmean(vals) if vals else 0.0


def scored_lexicon(lexicon, include_uninterpreted=False):
    if include_uninterpreted:
        return dict(lexicon)
    return {core: tag for core, tag in lexicon.items() if tag != "uninterpreted_core"}


def permute_lexicon(lexicon, rng):
    cores = sorted(lexicon)
    tags = [lexicon[c] for c in cores]
    rng.shuffle(tags)
    return dict(zip(cores, tags))


def null_test(folios, lexicon, trials, seed, exact=False):
    if trials < 1:
        raise ValueError("trials must be at least 1")
    if not lexicon:
        raise ValueError("no interpreted cores available for scoring")
    if exact and len(lexicon) > 8:
        raise ValueError("exact enumeration supports at most 8 scored cores")
    rng = random.Random(seed)
    all_counts = [folio_core_counts(f) for f in folios]
    scored = [c for c in all_counts if coherence(c, lexicon) is not None]
    if not scored:
        raise ValueError("no folios contain at least two scored core tokens")
    observed = mean_coherence(scored, lexicon)
    if exact:
        cores = sorted(lexicon)
        tags = [lexicon[core] for core in cores]
        null = [
            mean_coherence(scored, dict(zip(cores, permutation)))
            for permutation in itertools.permutations(tags)
        ]
    else:
        null = [mean_coherence(scored, permute_lexicon(lexicon, rng)) for _ in range(trials)]
    mean = statistics.fmean(null) if null else 0.0
    sd = statistics.pstdev(null) if len(null) > 1 else 0.0
    z = (observed - mean) / sd if sd > 0 else None
    ge = sum(1 for v in null if v >= observed - 1e-12)
    return {
        "observed_coherence": round(observed, 12),
        "null_mean": round(mean, 12),
        "null_std": round(sd, 12),
        "z_score": round(z, 9) if z is not None else None,
        "empirical_p_value": ge / len(null) if exact else (ge + 1) / (trials + 1),
        "trials": len(null),
        "requested_trials": trials,
        "exact_enumeration": exact,
        "total_permutations": math.factorial(len(lexicon)) if exact else None,
        "folios_scored": len(scored),
        "folios_excluded_insufficient_tagged_tokens": len(all_counts) - len(scored),
    }


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
        fh.write("\n")


def run(parsed_path, lexicon_path, out_dir, seed=42, trials=1000,
        include_uninterpreted=False, exact=False):
    os.makedirs(out_dir, exist_ok=True)
    folios = load_folios(parsed_path)
    full_lexicon = load_lexicon(lexicon_path)
    lexicon = scored_lexicon(full_lexicon, include_uninterpreted)
    core_counts = Counter(
        token["core"] for folio in folios
        for line in folio["lines"] for token in line
    )
    blinded, key = build_blinded_set(folios, seed, random.Random(seed))
    blinded_path = os.path.join(out_dir, "blinded_eval_set.json")
    key_path = os.path.join(out_dir, "unblind_key.json")
    write_json(blinded_path, blinded)
    write_json(key_path, key)
    report = {
        "seed": seed,
        "inputs": {
            "parsed_sha256": sha256_file(parsed_path),
            "lexicon_sha256": sha256_file(lexicon_path),
        },
        "stage1": {
            "real_folios": len(folios),
            "decoy_folios": len(folios),
            "blinded_eval_set_sha256": sha256_file(blinded_path),
            "unblind_key_sha256": sha256_file(key_path),
        },
        "stage4": null_test(folios, lexicon, trials, seed, exact=exact),
        "scoring": {
            "include_uninterpreted": include_uninterpreted,
            "cores": [
                {
                    "core": core,
                    "frequency": core_counts[core],
                    "domain_tag": full_lexicon.get(core),
                    "scored": core in lexicon,
                }
                for core in sorted(set(full_lexicon) | set(core_counts))
            ],
        },
    }
    write_json(os.path.join(out_dir, "audit_report.json"), report)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--parsed", required=True, help="parsed folio JSON/CSV")
    p.add_argument("--lexicon", required=True, help="core -> domain_tag JSON")
    p.add_argument("--out-dir", default="audit_out")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--trials", type=int, default=1000)
    p.add_argument(
        "--exact", action="store_true",
        help="Enumerate all assignments for at most 8 scored cores instead of sampling.",
    )
    p.add_argument(
        "--include-uninterpreted",
        action="store_true",
        help="Include cores tagged uninterpreted_core in the coherence test (not recommended).",
    )
    a = p.parse_args(argv)
    if a.trials < 1:
        p.error("--trials must be at least 1")
    try:
        report = run(a.parsed, a.lexicon, a.out_dir, a.seed, a.trials,
                     a.include_uninterpreted, a.exact)
    except ValueError as exc:
        p.error(str(exc))
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
