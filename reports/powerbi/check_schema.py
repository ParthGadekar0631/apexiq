"""Online schema validation for PBIP and PBIR files using official Microsoft definitions."""

import json
from functools import lru_cache
from pathlib import Path

import requests
from jsonschema import Draft7Validator
from referencing import Registry, Resource


@lru_cache
def microsoft(url):
    if not url.startswith("https://developer.microsoft.com/json-schemas/fabric/"):
        raise ValueError(f"Unexpected schema URL {url}")
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return Resource.from_contents(response.json())


if __name__ == "__main__":
    registry = Registry(retrieve=microsoft)
    root = Path(__file__).resolve().parent
    count = 0
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".json", ".pbip", ".pbism", ".pbir"} or ".pbi" in path.parts:
            continue
        if path.parent == root and path.suffix == ".json":
            continue
        doc = json.loads(path.read_bytes())
        schema = microsoft(doc["$schema"]).contents
        try:
            Draft7Validator(schema, registry=registry).validate(doc)
        except Exception:
            print(f"Validation failed in {path}")
            raise
        count += 1
    print(f"{count} Microsoft schema checks passed")
