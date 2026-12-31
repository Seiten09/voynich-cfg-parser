"""Deterministic synthetic corpus with a known topic signal, for testing the evaluation code."""
from __future__ import annotations

import random

DOMAINS = (("bot", "botanical"), ("zod", "astronomical"), ("med", "medical"))


def structured_corpus(leaves_per_domain=15, tokens_per_page=48, noise=0.1, seed=0):
    """(folios, categories, truth): one recto page per leaf.

    Each domain has its own cores (bot0, bot1, ...) plus a few shared cores; `noise` is the
    share of tokens drawn from the shared pool. truth maps each domain-specific core to its domain.
    """
    rng = random.Random(seed)
    shared = [f"common{i}" for i in range(4)]
    folios, categories, truth = {}, {}, {}
    leaf = 0
    for prefix, domain in DOMAINS:
        cores = [f"{prefix}{i}" for i in range(6)]
        truth.update(dict.fromkeys(cores, domain))
        for _ in range(leaves_per_domain):
            leaf += 1
            n_noise = round(tokens_per_page * noise)
            body = [cores[i % len(cores)] for i in range(tokens_per_page - n_noise)]
            tokens = body + [rng.choice(shared) for _ in range(n_noise)]
            rng.shuffle(tokens)
            page = f"f{leaf}r"
            folios[page], categories[page] = tokens, domain
    return folios, categories, truth
