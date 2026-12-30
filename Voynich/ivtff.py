# SPDX-License-Identifier: MIT
"""Helpers for selecting and tokenizing IVTFF transcriptions."""

import re
from collections import OrderedDict
from typing import Dict, List, Optional

from voynich_cfg_parser import clean_token


_RECORD = re.compile(r"^<(f\d+[rv]\d*)\.([^>]*);([A-Za-z0-9])>\s*(.*)$")
_LINE_LOCATOR = re.compile(r"^<f\d+[rv]\d*\.[^>]*>")
_COMMENT = re.compile(r"<![^>]*>")
_PARAGRAPH_TAG = re.compile(r"<[%$]>")


def has_ivtff_records(text: str) -> bool:
    return any(_LINE_LOCATOR.match(line.strip()) for line in text.splitlines())


def clean_ivtff_line(text: str) -> List[str]:
    text = _COMMENT.sub("", text)
    text = _PARAGRAPH_TAG.sub("", text)
    unsupported = re.search(r"[^A-Za-z.\s=-]", text)
    if unsupported:
        raise ValueError(
            f"ambiguous or unsupported IVTFF notation {unsupported.group()!r}"
        )
    # Whitespace in interlinear records aligns transcriptions, not words.
    text = re.sub(r"\s+", "", text)
    return [
        token
        for word in re.split(r"[.=-]+", text)
        if (token := clean_token(word))
    ]


def parse_ivtff(
    text: str, transcriber: str = "H", folio: Optional[str] = None
) -> Dict[str, List[str]]:
    if len(transcriber) != 1 or not transcriber.isalnum():
        raise ValueError("transcriber must be a single alphanumeric code")

    for line in text.splitlines():
        if line.startswith("#=IVTFF"):
            fields = line.split()
            if len(fields) < 2 or fields[0] != "#=IVTFF" or fields[1] != "Eva-":
                raise ValueError("IVTFF header must specify the Eva- alphabet")

    folios: Dict[str, List[str]] = OrderedDict()
    available_transcribers = set()
    has_unlabelled_records = False

    for line_number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        match = _RECORD.match(line)
        if not match:
            has_unlabelled_records = has_unlabelled_records or bool(
                _LINE_LOCATOR.match(line)
            )
            continue
        record_folio, locus, code, transcription = match.groups()
        available_transcribers.add(code)
        if code == transcriber and (folio is None or folio == record_folio):
            try:
                number = locus.split(",", 1)[0]
                if not re.fullmatch(r"[0-9]{1,3}", number) or int(number) == 0:
                    raise ValueError("IVTFF locus number must be an integer from 1 to 999")
                tokens = clean_ivtff_line(transcription)
            except ValueError as exc:
                locator = line.split(">", 1)[0] + ">"
                raise ValueError(f"line {line_number} {locator}: {exc}") from exc
            folios.setdefault(record_folio, []).extend(tokens)

    if not available_transcribers:
        if has_unlabelled_records:
            raise ValueError(
                "IVTFF input has no recognizable transcriber codes; "
                "a transcriber-labelled IVTFF corpus is required"
            )
        raise ValueError("input does not contain IVTFF folio records")
    if transcriber not in available_transcribers:
        available = ", ".join(sorted(available_transcribers))
        raise ValueError(
            f"transcriber {transcriber!r} not found; available codes: {available}"
        )
    return folios


def load_ivtff(filepath: str, transcriber: str = "H") -> Dict[str, List[str]]:
    with open(filepath, "r", encoding="utf-8") as corpus:
        return parse_ivtff(corpus.read(), transcriber=transcriber)
