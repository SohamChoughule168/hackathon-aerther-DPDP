"""Validate OpenAPI 3.1 YAML parsing, spec semantics, and internal $ref integrity."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml
from openapi_spec_validator import validate


def collect_refs(node: Any, refs: set[str]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref" and isinstance(v, str):
                refs.add(v)
            else:
                collect_refs(v, refs)
    elif isinstance(node, list):
        for item in node:
            collect_refs(item, refs)


def resolve_pointer(root: dict[str, Any], pointer: str) -> Any:
    if not pointer.startswith("#/"):
        raise ValueError(f"Unsupported external or relative $ref: {pointer}")
    cur: Any = root
    for segment in pointer[2:].split("/"):
        unescaped = segment.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and unescaped in cur:
            cur = cur[unescaped]
        else:
            raise KeyError(f"Broken $ref pointer: {pointer}")
    return cur


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    spec_path = repo_root / "docs" / "api" / "openapi.yaml"
    with spec_path.open("r", encoding="utf-8") as fh:
        spec = yaml.safe_load(fh)
    if not isinstance(spec, dict):
        print(f"ERROR: {spec_path} did not parse to a mapping", file=sys.stderr)
        return 1

    validate(spec)

    refs: set[str] = set()
    collect_refs(spec, refs)
    for ref in sorted(refs):
        resolve_pointer(spec, ref)

    paths_count = len(spec.get("paths", {}))
    schemas_count = len(spec.get("components", {}).get("schemas", {}))
    print(
        f"OpenAPI validation PASSED: {spec_path.name} "
        f"(openapi={spec.get('openapi')}, paths={paths_count}, "
        f"schemas={schemas_count}, refs_verified={len(refs)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
