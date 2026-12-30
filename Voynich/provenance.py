# SPDX-License-Identifier: MIT
"""Reproducible provenance for the primary parser."""

import os
import platform
import random
from datetime import datetime, timezone

from run_manifest import create_run_manifest, sha256_file, write_run_manifest


def seeded_rng(seed):
    return random.Random(seed)


def create_manifest(program_path, input_kind, input_hash, input_name, transcriber,
                    folio, options, cli_parameters, metrics, source_paths, seed,
                    ruleset_path):
    manifest = create_run_manifest(
        program_path=program_path, input_kind=input_kind, input_sha256=input_hash,
        input_name=input_name, transcriber=transcriber, folio=folio,
        options=options, source_paths=source_paths,
    )
    # SOURCE_DATE_EPOCH makes the timestamp reproducible; epoch zero means
    # no build timestamp was supplied, not the actual time of execution.
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "0"))
    manifest.update({
        "software_version": "4.2.0",
        "timestamp_utc": datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace("+00:00", "Z"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "seed": seed,
        "cli_parameters": dict(sorted(cli_parameters.items())),
        "input_sha256": input_hash,
        "ruleset_sha256": sha256_file(ruleset_path),
        "summary_metrics": dict(sorted(metrics.items())),
    })
    return manifest
