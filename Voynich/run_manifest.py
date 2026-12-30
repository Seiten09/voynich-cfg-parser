# SPDX-License-Identifier: MIT
"""Helpers for writing deterministic run provenance manifests."""

import hashlib
import json
import os
import platform
from typing import Dict, Iterable, Optional, Tuple


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_text(content: str) -> str:
    return sha256_bytes(content.encode("utf-8"))


def read_utf8_file(path: str) -> Tuple[str, str]:
    with open(path, "rb") as source:
        content = source.read()
    return content.decode("utf-8"), sha256_bytes(content)


def create_run_manifest(
    program_path: str,
    input_kind: str,
    input_sha256: str,
    options: Dict[str, object],
    source_paths: Iterable[str],
    input_name: Optional[str] = None,
    transcriber: Optional[str] = None,
    folio: Optional[str] = None,
) -> Dict[str, object]:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    implementation_files = {}
    paths = set(os.path.abspath(path) for path in source_paths)
    paths.add(os.path.abspath(__file__))
    for path in sorted(paths):
        relative_path = os.path.relpath(path, project_root).replace(os.sep, "/")
        implementation_files[relative_path] = sha256_file(path)

    input_record = {
        "kind": input_kind,
        "sha256": input_sha256,
    }
    if input_name is not None:
        input_record["name"] = os.path.basename(input_name)
    if transcriber is not None:
        input_record["transcriber"] = transcriber
    if folio is not None:
        input_record["folio"] = folio

    program_relative_path = os.path.relpath(
        os.path.abspath(program_path), project_root
    ).replace(os.sep, "/")
    return {
        "schema_version": 1,
        "program": program_relative_path,
        "runtime": {
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "python_version": platform.python_version(),
        },
        "input": input_record,
        "options": options,
        "implementation_files": implementation_files,
    }


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_run_manifest(
    path: str,
    manifest: Dict[str, object],
    protected_paths: Iterable[str] = (),
) -> None:
    output_path = os.path.realpath(path)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    implementation_files = manifest.get("implementation_files", {})
    implementation_paths = (
        os.path.join(project_root, source)
        for source in implementation_files
    )
    protected = list(protected_paths) + list(implementation_paths)
    if any(output_path == os.path.realpath(source) for source in protected):
        raise ValueError("manifest output must not overwrite an input or source file")

    with open(path, "w", encoding="utf-8", newline="\n") as output:
        json.dump(manifest, output, indent=2, sort_keys=True)
        output.write("\n")
