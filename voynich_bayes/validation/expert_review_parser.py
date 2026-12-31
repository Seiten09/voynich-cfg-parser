"""Blinded expert review of proposed core->domain glosses: packet, ratings, agreement."""
from __future__ import annotations

import csv
import random
from collections import Counter


def make_review_packet(pairs, seed=0):
    """(packet, key). Items get shuffled ids; key maps id -> (core, proposed_domain)."""
    order = list(pairs)
    random.Random(seed).shuffle(order)
    packet, key = [], {}
    for i, (core, domain) in enumerate(order):
        item_id = f"H{i}"
        packet.append({"id": item_id, "core": core, "proposed_domain": domain})
        key[item_id] = (core, domain)
    return packet, key


def unblind(labels, key):
    """[(id, core, label)] for {id: label}, in id order."""
    return [(i, key[i][0], labels[i]) for i in sorted(labels, key=lambda s: (len(s), s))]


def parse_ratings_csv(path):
    """Read rater,item_id,label rows into {item_id: {rater: label}}."""
    ratings = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            ratings.setdefault(row["item_id"], {})[row["rater"]] = row["label"]
    return ratings


def majority_labels(ratings):
    """{item: most common label}; ties go to the alphabetically first label."""
    out = {}
    for item, by_rater in ratings.items():
        counts = Counter(by_rater.values())
        out[item] = min(counts, key=lambda lab: (-counts[lab], lab))
    return out


def _complete_items(ratings):
    raters = set.intersection(*(set(r) for r in ratings.values()))
    if len(raters) < 2:
        raise ValueError("agreement needs at least two raters who rated every item")
    return [[r[x] for x in sorted(raters)] for r in ratings.values()]


def _fleiss(rows):
    n = len(rows[0])
    po = sum((sum(c * c for c in Counter(r).values()) - n) / (n * (n - 1)) for r in rows) / len(rows)
    totals = Counter(lab for r in rows for lab in r)
    pe = sum((c / (n * len(rows))) ** 2 for c in totals.values())
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def agreement(ratings, n_boot=1000, seed=0):
    """Percent agreement (mean pairwise), Fleiss' kappa and a bootstrap 95% CI over items."""
    rows = _complete_items(ratings)
    n = len(rows[0])
    pct = sum((sum(c * c for c in Counter(r).values()) - n) / (n * (n - 1)) for r in rows) / len(rows)
    rng = random.Random(seed)
    boots = sorted(_fleiss([rng.choice(rows) for _ in rows]) for _ in range(n_boot))
    lo, hi = boots[int(0.025 * (n_boot - 1))], boots[int(round(0.975 * (n_boot - 1)))]
    return {"percent_agreement": pct, "kappa": _fleiss(rows), "kappa_ci": (lo, hi),
            "n_items": len(rows), "n_raters": n}


def replication_convergence(first, second):
    """Agreement between two independent {core: label} runs over their shared cores."""
    shared = sorted(set(first) & set(second))
    same = sum(first[c] == second[c] for c in shared)
    return {"percent_agreement": same / len(shared) if shared else 0.0, "n": len(shared)}
