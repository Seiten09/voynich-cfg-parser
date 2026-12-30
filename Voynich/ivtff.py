"""Helpers for selecting and tokenizing IVTFF transcriptions."""

import re
from collections import OrderedDict
from typing import Dict, List

from voynich_cfg_parser import clean_token


_RECORD = re.compile(r"^<(f\d+[rv]\d*)\.[^>]*;([A-Za-z0-9])>\s*(.*)$")
_LINE_LOCATOR = re.compile(r"^<f\d+[rv]\d*\.[^>]*>")
_TAG = re.compile(r"<[^>]*>")


def has_ivtff_records(text: str) -> bool:
    return any(_LINE_LOCATOR.match(line.strip()) for line in text.splitlines())


def clean_ivtff_line(text: str) -> List[str]:
    text = re.sub(r"<![^>]*>", "", text)
    text = _TAG.sub("", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\{[^}]*\}", "", text)
    return [
        token
        for word in re.split(r"[.\s,=+-]+", text)
        if (token := clean_token(word))
    ]


def parse_ivtff(text: str, transcriber: str = "H") -> Dict[str, List[str]]:
    if len(transcriber) != 1 or not transcriber.isalnum():
        raise ValueError("transcriber must be a single alphanumeric code")

    folios: Dict[str, List[str]] = OrderedDict()
    available_transcribers = set()
    has_unlabelled_records = False

    for line in text.splitlines():
        line = line.strip()
        match = _RECORD.match(line)
        if not match:
            has_unlabelled_records = has_unlabelled_records or bool(
                _LINE_LOCATOR.match(line)
            )
            continue
        folio, code, transcription = match.groups()
        available_transcribers.add(code)
        if code == transcriber:
            folios.setdefault(folio, []).extend(clean_ivtff_line(transcription))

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
