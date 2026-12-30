# SPDX-License-Identifier: MIT
"""Seeded null models and structural outlier summaries."""

from collections import Counter, defaultdict
import statistics


def outlier_summary(records):
    counts = Counter()
    tokens = Counter()
    for record in records:
        if record["status"] != "VALID_CFG":
            counts[record["failure_reason"]] += 1
            tokens[record["token"]] += 1
    total = len(records)
    return {
        "count": sum(counts.values()),
        "failure_counts": dict(sorted(counts.items())),
        "failure_rates": {key: value / total for key, value in sorted(counts.items())} if total else {},
        "top_tokens": [
            {"token": token, "count": count}
            for token, count in sorted(tokens.items(), key=lambda item: (-item[1], item[0]))[:20]
        ],
    }


def null_controls(tokens, trials, rng, is_valid):
    if not tokens:
        raise ValueError("--null-trials requires at least one token")
    starts = [token[0] for token in tokens]
    transitions = defaultdict(list)
    for token in tokens:
        for left, right in zip(token, token[1:]):
            transitions[left].append(right)
        transitions[token[-1]].append(None)

    def markov_word():
        char = rng.choice(starts)
        word = [char]
        while True:
            char = rng.choice(transitions[char])
            if char is None:
                return "".join(word)
            word.append(char)

    observed = sum(is_valid(token) for token in tokens) / len(tokens)
    rates = {"character_shuffle": [], "markov_chain": []}
    for _ in range(trials):
        shuffled = []
        for token in tokens:
            chars = list(token)
            rng.shuffle(chars)
            shuffled.append("".join(chars))
        generated = [markov_word() for _ in tokens]
        rates["character_shuffle"].append(sum(is_valid(t) for t in shuffled) / len(tokens))
        rates["markov_chain"].append(sum(is_valid(t) for t in generated) / len(tokens))
    result = {}
    for name, values in sorted(rates.items()):
        mean = statistics.mean(values)
        sd = statistics.stdev(values) if len(values) > 1 else 0.0
        result[name] = {
            "null_mean": mean,
            "null_sd": sd,
            "z_score": (observed - mean) / sd if sd else None,
            "empirical_p_value": (sum(value >= observed for value in values) + 1) / (trials + 1),
        }
    return result
