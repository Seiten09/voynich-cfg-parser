#!/usr/bin/env python3
"""
audit_controls.py
Negative-Control & Shuffle Benchmark Suite for the Currier-Stolfi-CFG (v2.1.1)
Voynich Manuscript (Beinecke MS 408) Operational Grammar.

Supports running against the full Zandbergen-Landini IVTFF transliteration
corpus (ZL3b-n.txt) via CLI flags or falling back to the built-in flagship
folio excerpt when no external file is supplied.

Usage:
    python audit_controls.py --corpus path/to/ZL3b-n.txt --trials 1000 --seed 42
    python audit_controls.py --trials 500
"""

import argparse
import os
import random
import re
import statistics
import sys

PREFIXES = ("qo", "o", "y", "d", "a")
MANTLES = ("c", "s", "l")
GALLOWS = ("cfh", "cph", "ckh", "cth", "ch", "sh", "f", "p", "k", "t")
CORES = ("eeo", "eol", "eor", "aiin", "ain", "ol", "or", "al", "ar", "ee", "eo", "e", "a", "o")
TALLIES = ("iii", "ii", "i", "r", "l")
SUFFIXES = ("dy", "am", "y", "s", "m", "n")
STANDALONE_DELIMITERS = {"s", "o", "y"}

CFG_REGEX = re.compile(
    r"^(?P<prefix>qo|o|y|d|a)?"
    r"(?P<mantle>c|s|l)?"
    r"(?P<gallows>cfh|cph|ckh|cth|ch|sh|f|p|k|t)?"
    r"(?P<core>eeo|eol|eor|aiin|ain|ol|or|al|ar|ee|eo|e|a|o)"
    r"(?P<tally>iii|ii|i|r|l)?"
    r"(?P<suffix>dy|am|y|s|m|n)?$"
)

VOYNICH_BENCHMARK = (
    "fachys ykal ar ataiin shol shory cthres y kor sholdy "
    "sory ckhar or y kair chtaiin shar are cthar cthar dan "
    "pcheol cthor cphol cheody qokchdy dain cthor s dain ctheey "
    "qokedy shedy qokain shedy chcthy qokedy otedy qotedy dar chedy qokeedy "
    "otaly okeody otal okaiin okary okeeos okeoly okody osary otalam otaldy otary otoly "
    "okolo opor qokeedy sholdy pchedy polaiin fchedy shedy qokedy"
).split()

LATIN_CONTROL = (
    "in principio erat verbum et verbum erat apud deum et deus erat verbum "
    "hoc erat in principio apud deum omnia per ipsum facta sunt et sine ipso "
    "factum est nihil quod factum est in ipso vita erat et vita erat lux hominum "
    "et lux in tenebris lucet et tenebrae eam non comprehenderunt fuit homo missus "
    "a deo cui nomen erat iohannes hic venit in testimonium ut testimonium perhiberet"
).split()

GERMAN_RECIPE_CONTROL = (
    "so nim salbei und rauten und wermut und siede das in gutem wein "
    "und gib es dem siechen zu trinken des morgens nuechtern und des abends "
    "so wird er gesund von aller unreinigkeit des magens und des herzens "
    "darnach nim rosenwasser und mische es mit gestossenem galgant und honig"
).split()


def load_ivtff_corpus(filepath: str, transcriber: str = "H"):
    """
    Parse an IVTFF-formatted transliteration file (such as ZL3b-n.txt).
    Extracts word tokens from lines matching the target transcriber code
    (default 'H' for Takahashi, or accepts un-tagged/all primary lines if none match).
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"Corpus file not found: {filepath}")

    selected_tokens = []
    fallback_tokens = []

    tag_pattern = re.compile(r"^<f\d+[rv]\d*\.[^>]+;([A-Za-z0-9])>\s*(.*)$")

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            m = tag_pattern.match(line)
            if m:
                code, text_part = m.group(1), m.group(2)
                cleaned = clean_ivtff_line(text_part)
                if code == transcriber:
                    selected_tokens.extend(cleaned)
                fallback_tokens.extend(cleaned)
            elif line.startswith("<f"):
                text_part = re.sub(r"^<[^>]+>\s*", "", line)
                fallback_tokens.extend(clean_ivtff_line(text_part))

    return selected_tokens if selected_tokens else fallback_tokens


def clean_ivtff_line(text: str):
    """Strip inline IVTFF tags, comments, uncertainty markers, and split on dots/spaces."""
    text = re.sub(r"<![^>]*>", "", text)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\{[^}]*\}", "", text)
    raw_words = re.split(r"[.\s,=+-]+", text)
    tokens = []
    for w in raw_words:
        w_clean = re.sub(r"[^a-zA-Z]", "", w).lower()
        if w_clean:
            tokens.append(w_clean)
    return tokens


def is_valid_cfg_match(token: str) -> bool:
    """Enforce v2.1.1 six-slot CFG compliance with mandatory core guard."""
    t = token.strip().lower()
    if not t or t in STANDALONE_DELIMITERS:
        return False
    m = CFG_REGEX.match(t)
    if not m:
        return False
    return bool(m.group("core"))


def evaluate_corpus(tokens):
    clean = [re.sub(r"[^a-z]", "", tok.lower()) for tok in tokens]
    clean = [t for t in clean if t]
    if not clean:
        return {"total": 0, "cfg_rate": 0.0, "dy_rate": 0.0, "qo_rate": 0.0, "delimiter_rate": 0.0}
    cfg_hits = sum(1 for t in clean if is_valid_cfg_match(t))
    dy_hits = sum(1 for t in clean if t.endswith("dy"))
    qo_hits = sum(1 for t in clean if t.startswith("qo"))
    delim_hits = sum(1 for t in clean if t in STANDALONE_DELIMITERS)
    n = len(clean)
    return {
        "total": n,
        "cfg_rate": round(100.0 * cfg_hits / n, 2),
        "dy_rate": round(100.0 * dy_hits / n, 2),
        "qo_rate": round(100.0 * qo_hits / n, 2),
        "delimiter_rate": round(100.0 * delim_hits / n, 2),
    }


def shuffle_within_words(tokens, rng):
    shuffled = []
    for tok in tokens:
        chars = list(tok)
        if len(chars) > 1:
            rng.shuffle(chars)
        shuffled.append("".join(chars))
    return shuffled


def generate_markov_text(tokens, n_tokens, rng):
    transitions = {}
    starts = []
    for tok in tokens:
        if not tok:
            continue
        starts.append(tok[0])
        for a, b in zip(tok, tok[1:]):
            transitions.setdefault(a, []).append(b)
        transitions.setdefault(tok[-1], []).append("<END>")
    out = []
    for _ in range(n_tokens):
        ch = rng.choice(starts)
        word = [ch]
        while len(word) < 12:
            nxt = rng.choice(transitions.get(ch, ["<END>"]))
            if nxt == "<END>":
                break
            word.append(nxt)
            ch = nxt
        out.append("".join(word))
    return out


def run_benchmark(voynich_tokens, label: str, trials: int = 1000, seed: int = 42):
    rng = random.Random(seed)
    real_stats = evaluate_corpus(voynich_tokens)

    shuffle_rates = []
    for _ in range(trials):
        shuf = shuffle_within_words(voynich_tokens, rng)
        shuffle_rates.append(evaluate_corpus(shuf)["cfg_rate"])
    shuf_mean = round(statistics.mean(shuffle_rates), 2)
    shuf_sd = round(statistics.stdev(shuffle_rates), 2) if trials > 1 else 0.0
    z_score = round((real_stats["cfg_rate"] - shuf_mean) / (shuf_sd if shuf_sd > 0 else 1.0), 2)

    markov_n = min(len(voynich_tokens) * 5, 50000)
    markov_tokens = generate_markov_text(voynich_tokens, markov_n, rng)
    markov_stats = evaluate_corpus(markov_tokens)
    latin_stats = evaluate_corpus(LATIN_CONTROL)
    german_stats = evaluate_corpus(GERMAN_RECIPE_CONTROL)

    rows = [
        (label, real_stats["total"], f"{real_stats['cfg_rate']}%", f"{real_stats['dy_rate']}%", f"{real_stats['qo_rate']}%", f"z = +{z_score}"),
        (f"Intra-Word Char Shuffle ({trials}x)", real_stats["total"], f"{shuf_mean}% +/- {shuf_sd}%", "N/A", "N/A", "Null Baseline"),
        ("1st-Order Markov Voynichese", markov_stats["total"], f"{markov_stats['cfg_rate']}%", f"{markov_stats['dy_rate']}%", f"{markov_stats['qo_rate']}%", "Synthetic Control"),
        ("Medieval Latin Prose (Vulgate)", latin_stats["total"], f"{latin_stats['cfg_rate']}%", f"{latin_stats['dy_rate']}%", f"{latin_stats['qo_rate']}%", "Natural Lang Control"),
        ("15th-C. German Arzneibuch", german_stats["total"], f"{german_stats['cfg_rate']}%", f"{german_stats['dy_rate']}%", f"{german_stats['qo_rate']}%", "Vernacular Control"),
    ]

    header = f"| {'Corpus / Control Condition':<36} | {'Tokens':>7} | {'Strict CFG %':>17} | {'P_-dy':>7} | {'P_qo-':>7} | {'Diagnostic Note':<20} |"
    sep = "|" + "-" * 38 + "|" + "-" * 9 + "|" + "-" * 19 + "|" + "-" * 9 + "|" + "-" * 9 + "|" + "-" * 22 + "|"
    print(header)
    print(sep)
    for r in rows:
        print(f"| {r[0]:<36} | {r[1]:>7} | {r[2]:>17} | {r[3]:>7} | {r[4]:>7} | {r[5]:<20} |")


def main():
    parser = argparse.ArgumentParser(
        description="Run negative-control & shuffle validation benchmarks for the Voynich v2.1.1 CFG parser."
    )
    parser.add_argument(
        "--corpus",
        type=str,
        default=None,
        help="Path to IVTFF transliteration file (e.g., ZL3b-n.txt). Uses built-in excerpt if omitted."
    )
    parser.add_argument(
        "--transcriber",
        type=str,
        default="H",
        help="IVTFF transcriber code to extract (default: 'H' for Takahashi)."
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=1000,
        help="Number of intra-word character shuffle trials (default: 1000)."
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible Monte Carlo shuffles (default: 42)."
    )
    args = parser.parse_args()

    if args.corpus:
        tokens = load_ivtff_corpus(args.corpus, transcriber=args.transcriber)
        label = f"IVTFF Corpus ({os.path.basename(args.corpus)})"
    else:
        tokens = VOYNICH_BENCHMARK
        label = "Voynich Benchmark (Built-In)"

    run_benchmark(tokens, label=label, trials=args.trials, seed=args.seed)


if __name__ == "__main__":
    main()
