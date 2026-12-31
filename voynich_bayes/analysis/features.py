"""Word and sub-word features (stdlib only).

The affix lists are a fixed heuristic over common EVA word beginnings and endings, not an
established morphology of the script.
"""
from __future__ import annotations

PREFIXES = ("qo", "ol", "o", "y", "d", "s")
SUFFIXES = ("aiin", "ain", "iin", "in", "dy", "ol", "al", "or", "ar", "y")


def char_ngrams(word, ns=(2, 3)):
    """Boundary-marked character n-grams: 'ol' -> ^o, ol, l$, ^ol, ol$."""
    p = f"^{word}$"
    return [p[i:i + n] for n in ns for i in range(len(p) - n + 1)]


def decompose(word):
    """(prefix, core, suffix) by longest match; affixes never consume the whole word."""
    pre = max((p for p in PREFIXES if word.startswith(p) and len(word) > len(p)), key=len, default="")
    rest = word[len(pre):]
    suf = max((s for s in SUFFIXES if rest.endswith(s) and len(rest) > len(s)), key=len, default="")
    return pre, rest[:len(rest) - len(suf)], suf


def _affixes(word):
    pre, core, suf = decompose(word)
    return [f"p:{pre}", f"c:{core}", f"s:{suf}"]


_KINDS = {"word": lambda w: [f"w:{w}"], "ngram": lambda w: [f"g:{g}" for g in char_ngrams(w)],
          "affix": _affixes}


def featurize(tokens, kind="word"):
    """kind: 'word', 'ngram', 'affix', or a '+'-joined combination such as 'word+ngram'."""
    fns = [_KINDS[k] for k in kind.split("+")]
    return [f for w in tokens for fn in fns for f in fn(w)]
