"""Online schema validation for PBIP and PBIR files using official Microsoft definitions."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

import requests
from jsonschema import Draft7Validator
from referencing import Registry, Resource

FABRIC = "https://developer.microsoft.com/json-schemas/fabric/"
# Desktop drops schema URLs from project descriptors on save.
DESCRIPTORS = {
    ".pbip": "pbip/pbipProperties/1.0.0",
    ".pbir": "item/report/definitionProperties/2.0.0",
    ".pbism": "item/semanticModel/definitionProperties/1.0.0",
}


def schema_url(path, doc):
    if "$schema" in doc:
        return doc["$schema"]
    if path.suffix in DESCRIPTORS:
        return FABRIC + DESCRIPTORS[path.suffix] + "/schema.json"
    raise ValueError(f"Missing schema in {path}")


def compatibility_copy(doc, url):
    """Adapt only the version reference and Desktop's v3.5 sync metadata."""
    payload = {**doc, "$schema": url}
    if url.endswith("/report/3.3.0/schema.json") and "linguisticSchemaSyncVersion" in payload:
        version = payload.pop("linguisticSchemaSyncVersion")
        if type(version) is not int or version < 0:
            raise ValueError("Invalid linguisticSchemaSyncVersion")
        print("Checked linguisticSchemaSyncVersion locally, outside the 3.3 schema")
    return payload


@lru_cache
def microsoft(url):
    if not url.startswith(FABRIC):
        raise ValueError(f"Unexpected schema URL {url}")
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return Resource.from_contents(response.json())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument(
        "--compat",
        action="store_true",
        help="For known unavailable schema versions, check compatibility with published versions",
    )
    args = parser.parse_args()
    registry = Registry(retrieve=microsoft)
    root = args.root.resolve(strict=True)
    count = 0
    replacements = {}
    compatibility = 0
    for path in sorted(root.rglob("*")):
        if ".pbi" in path.parts:
            continue
        if path.name != ".platform" and path.suffix not in {".json", *DESCRIPTORS}:
            continue
        if path.parent == root and path.suffix == ".json":
            continue
        doc = json.loads(path.read_bytes())
        if path == root / "ApexIQ.SemanticModel/diagramLayout.json":
            # Desktop-only layout metadata has no published schema reference.
            if not doc.get("version") or not isinstance(doc.get("diagrams"), list):
                raise ValueError(f"Invalid diagram layout in {path}")
            continue
        url = schema_url(path, doc)
        if "$schema" not in doc:
            print(f"Restored schema reference in memory for {path.name}")
            doc["$schema"] = url
        try:
            schema = microsoft(replacements.get(url, url)).contents
        except requests.HTTPError as error:
            versions = {
                "visualContainer/2.16.0": "visualContainer/2.13.0",
                "report/3.5.0": "report/3.3.0",
            }
            if not args.compat or error.response.status_code != 404:
                raise
            key = "/".join(url.split("/")[-3:-1])
            if key not in versions:
                raise
            print(f"Compatibility only: {key} checked against {versions[key]}")
            replacements[url] = url.replace(key, versions[key])
            schema = microsoft(replacements[url]).contents
        if url in replacements:
            doc = compatibility_copy(doc, replacements[url])
            compatibility += 1
        try:
            Draft7Validator(schema, registry=registry).validate(doc)
        except Exception:
            print(f"Validation failed in {path}")
            raise
        count += 1
    if not count:
        raise ValueError("No project files found")
    print(f"{count} Microsoft schema checks passed, including {compatibility} compatibility checks")
