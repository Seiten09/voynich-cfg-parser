# SPDX-License-Identifier: MIT
"""Token ingestion and record serialization for the primary parser."""

import csv
import io
import json
import logging
import re

from ivtff import clean_ivtff_line, parse_ivtff

FIELDS = ("locus", "token", "status", "prefix", "mantle", "gallows",
          "core", "tally", "suffix", "failure_reason")
RECORD = re.compile(r"^<(f\d+[rv]\d*)\.([^>]*);([A-Za-z0-9])>\s*(.*)$")
TAGS = re.compile(r"<[^>]*>|\[[^\]]*\]|\{[^}]*\}")
LOGGER = logging.getLogger(__name__)


def plain_records(text, clean_token):
    records = []
    for line in text.splitlines():
        line = TAGS.sub("", line).split("#", 1)[0]
        for raw in re.split(r"[.\s,=+-]+", line):
            if raw:
                records.append((None, clean_token(raw) or raw))
    return records


def ivtff_records(text, transcriber, folio):
    lines = []
    for line in text.splitlines():
        match = RECORD.match(line.strip())
        if match:
            page, locus, code, transcription = match.groups()
            removed = TAGS.findall(transcription)
            if removed and code == transcriber and (folio is None or folio == page):
                LOGGER.warning("IVTFF normalization at <%s.%s;%s>: removed %r",
                               page, locus, code, removed)
            prefix, transcription = line.split(">", 1)
            line = prefix + ">" + TAGS.sub("", transcription).split("#", 1)[0]
        lines.append(line)
    cleaned = "\n".join(lines)
    folios = parse_ivtff(cleaned, transcriber=transcriber, folio=folio)
    grouped = {key: [] for key in folios}
    for line in lines:
        match = RECORD.match(line.strip())
        if not match:
            continue
        page, locus, code, transcription = match.groups()
        if code == transcriber and page in grouped:
            grouped[page].extend(
                (f"{page}.{locus};{code}", token)
                for token in clean_ivtff_line(transcription)
            )
    return folios, [record for group in grouped.values() for record in group]


def serialize_records(result, fmt):
    if fmt == "json":
        return json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS, delimiter="," if fmt == "csv" else "\t",
                            lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(result["tokens"])
    return output.getvalue()
