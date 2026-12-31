"""Deterministic loader for IVTFF transliteration files in the EVA alphabet (stdlib only).

Cleaning rules (IVTFF format 2.0):
  .  <->  <~>        word break
  ,                  uncertain word break; see `uncertain_space`
  <!...> <%> <$>     comments and paragraph marks, removed
  <@X=y>             text tag, recorded on the line
  [a:o]              uncertain reading: 'primary' keeps the first option, 'strict' drops the word
  {ch}               ligature braces removed, contents kept
  @192;              rare glyph, kept as ONE private-use character, chr(0xE000 + 192)
  ?                  illegible: the word is dropped in both modes
  /                  line wrap, rejoined
  !  (locator)       locus for text that does not exist, skipped

Dropping a word makes its neighbours adjacent, which matters for n-gram statistics.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

ILLUSTRATION_TYPES = {
    "A": "astronomical", "B": "biological", "C": "cosmological", "H": "herbal",
    "P": "pharmaceutical", "S": "stars", "T": "text", "Z": "zodiac",
}
_CATEGORY_VARS = {"illustration": "I", "language": "L", "hand": "H", "scribe": "H", "quire": "Q"}

_PAGE = re.compile(r"^<(f[A-Za-z0-9]+)>\s*(.*)$")
_LOCUS = re.compile(r"^<(f[A-Za-z0-9]+)\.(\d+),([@+*=&~/!])([A-Z][a-z0-9])(?:;([^>]))?>(.*)$")
_VAR = re.compile(r"\$([A-Z])=([^\s>])")
_TAG = re.compile(r"<@([A-Z])=([^>])>")
_UNCERTAIN = re.compile(r"\[([^\[\]]*)\]")
_HIGH = re.compile(r"@(\d{3});")
_WORD = re.compile(r"(?:[A-Za-z']|[\ue080-\ue0ff])+")
_DROP = "\x00"  # marks a word containing an uncertain reading in strict mode


class IVTFFError(ValueError):
    pass


@dataclass(frozen=True)
class Line:
    number: int
    locator: str
    locus_type: str  # e.g. "P0", "Lz", "Cc"
    tokens: tuple[str, ...]
    variables: dict[str, str]  # page variables overlaid with text tags in force on this line


@dataclass
class Folio:
    """One page as named by IVTFF (f1r, f1v, fRos, ...)."""
    id: str
    variables: dict[str, str]
    lines: list[Line] = field(default_factory=list)

    @property
    def tokens(self) -> list[str]:
        return [t for line in self.lines for t in line.tokens]

    @property
    def leaf(self) -> str:
        """Physical leaf shared by recto, verso and foldout panels: f85r1 -> f85."""
        m = re.match(r"f\d+", self.id)
        return m.group() if m else self.id

    def value(self, var: str) -> str | None:
        """Value of a page variable; None if unset or if text tags make it mixed."""
        v = self.variables.get(var)
        seen = {ln.variables.get(var) for ln in self.lines if ln.tokens} or {v}
        value = seen.pop() if len(seen) == 1 else None
        return None if value == "@" else value

    @property
    def quire(self) -> int | None:
        """Quire number 1-20, from the $Q letter (A-T)."""
        q = self.value("Q")
        return ord(q) - ord("A") + 1 if q and "A" <= q <= "T" else None

    @property
    def scribe(self) -> int | None:
        """Lisa Fagin Davis hand 1-5, from $H (IVTFF 1.7+; earlier files used $H for Currier hand)."""
        h = self.value("H")
        return int(h) if h in ("1", "2", "3", "4", "5") else None

    @property
    def currier_language(self) -> str | None:
        return self.value("L")

    @property
    def section(self) -> str | None:
        code = self.value("I")
        return ILLUSTRATION_TYPES.get(code, code)


@dataclass
class Corpus:
    folios: dict[str, Folio]  # file order
    dropped: Counter  # words discarded: "illegible", "uncertain", "invalid"

    def split_inputs(self, by: str = "illustration") -> tuple[dict[str, list[str]], dict[str, str]]:
        """(folios, categories) in the shape expected by validation.heldout.split_folios.

        by: 'illustration', 'language' (Currier A/B), 'scribe' (alias 'hand') or 'quire'.
        Pages with no tokens or no value for `by` are left out of both.
        """
        var = _CATEGORY_VARS[by]
        folios, cats = {}, {}
        for fid, f in self.folios.items():
            label = f.section if var == "I" else f.value(var)
            if label is not None and f.tokens:
                folios[fid], cats[fid] = f.tokens, label
        return folios, cats


def _logical_lines(text: str):
    """Yield (source line number, line) with '/' wraps rejoined and comment lines removed."""
    pending, start = None, 0
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if pending is not None:
            if not line.startswith("/"):
                raise IVTFFError(f"line {n}: expected continuation line starting with '/'")
            line = pending + line[1:].lstrip()
        elif not line or line.startswith("#"):
            continue
        else:
            start = n
        if line.endswith("/"):
            pending = line[:-1].rstrip()
        else:
            pending = None
            yield start, line
    if pending is not None:
        raise IVTFFError(f"line {start}: file ends inside a wrapped line")


def _tokenise(text: str, mode: str, uncertain_space: str, dropped: Counter, where: str) -> tuple[str, ...]:
    text = re.sub(r"<![^>]*>", "", text)
    text = re.sub(r"<[-~]>", ".", _TAG.sub("", text)).replace("<%>", "").replace("<$>", "")
    if "<" in text or ">" in text:
        raise IVTFFError(f"{where}: unknown or unterminated <...> markup")
    text = "".join(text.split())  # whitespace carries no meaning in IVTFF

    def high(m):
        code = int(m.group(1))
        if not 128 <= code <= 255:
            raise IVTFFError(f"{where}: high-ascii code {code} outside 128-255")
        return chr(0xE000 + code)

    text = _HIGH.sub(high, text)
    text = _UNCERTAIN.sub(
        lambda m: _DROP if mode == "strict" else re.split(r"[:|]", m.group(1))[0], text)
    text = re.sub(r"\{([^{}]*)\}", r"\1", text)
    if any(c in text for c in "[]{}@;:|/"):
        raise IVTFFError(f"{where}: unbalanced or misplaced special character")
    text = text.replace(",", "." if uncertain_space == "split" else "")

    words = []
    for w in filter(None, text.split(".")):
        if "?" in w:
            dropped["illegible"] += 1
        elif _DROP in w:
            dropped["uncertain"] += 1
        elif not _WORD.fullmatch(w):
            dropped["invalid"] += 1
        else:
            words.append(w)
    return tuple(words)


def parse_ivtff(text: str, mode: str = "primary", uncertain_space: str = "split",
                locus_types: str | None = None, transcriber: str | None = None) -> Corpus:
    """Parse the contents of an IVTFF EVA file.

    mode: 'primary' or 'strict' handling of uncertain readings.
    uncertain_space: 'split' treats ',' as a word break, 'join' ignores it.
    locus_types: generic types to keep, e.g. "P" for paragraph text only, "PL" to add labels.
    transcriber: transcriber ID, required for interlinear files with several.
    """
    if mode not in ("primary", "strict"):
        raise ValueError("mode must be 'primary' or 'strict'")
    if uncertain_space not in ("split", "join"):
        raise ValueError("uncertain_space must be 'split' or 'join'")
    text = text.removeprefix("\ufeff")
    header = text.split("\n", 1)[0].split()
    if len(header) < 2 or header[0] != "#=IVTFF":
        raise IVTFFError("line 1: missing '#=IVTFF' file header")
    if header[1] not in ("Eva-", "EvaT"):
        raise IVTFFError(f"line 1: alphabet {header[1]!r} is not EVA")

    folios: dict[str, Folio] = {}
    dropped: Counter = Counter()
    page, tags, seen_transcribers = None, {}, set()
    for n, line in _logical_lines(text):
        where = f"line {n}"
        if m := _LOCUS.match(line):
            fid, num, locator, ltype, who, body = m.groups()
            if page is None or fid != page.id:
                raise IVTFFError(f"{where}: locus for {fid} is not under its page header")
            if transcriber is not None and who not in (None, transcriber):
                continue
            if who is not None and transcriber is None:
                seen_transcribers.add(who)
                if len(seen_transcribers) > 1:
                    raise IVTFFError(f"{where}: several transcribers; pass transcriber=")
            tags.update(_TAG.findall(body))  # tags persist even on lines that are filtered out
            if locator == "!" or (locus_types and ltype[0] not in locus_types):
                continue
            tokens = _tokenise(body, mode, uncertain_space, dropped, where)
            page.lines.append(Line(int(num), locator, ltype, tokens, {**page.variables, **tags}))
        elif m := _PAGE.match(line):
            fid, rest = m.groups()
            if fid in folios:
                raise IVTFFError(f"{where}: duplicate page {fid}")
            page = folios[fid] = Folio(fid, dict(_VAR.findall(rest)))
            tags = {}
        else:
            raise IVTFFError(f"{where}: unrecognised line")
    return Corpus(folios, dropped)


def load_ivtff(path, **options) -> Corpus:
    """Read and parse an IVTFF file; options as for parse_ivtff."""
    with open(path, encoding="utf-8-sig") as fh:
        return parse_ivtff(fh.read(), **options)
