"""A small, strict JSON-Schema subset validator (no third-party dependency).

Supported keywords: type, const, enum, required, properties,
additionalProperties (bool or schema), items, minLength, minimum, pattern,
anyOf, $ref (local "#/$defs/..." only). Unknown keywords that affect
validation are rejected when loading a schema, so a schema never silently
validates less than it claims.
"""

from __future__ import annotations

import json
import re
from functools import cache
from importlib import resources
from typing import Any

_SUPPORTED = {
    "$schema",
    "$id",
    "$defs",
    "$ref",
    "title",
    "description",
    "type",
    "const",
    "enum",
    "required",
    "properties",
    "additionalProperties",
    "items",
    "minLength",
    "minimum",
    "pattern",
    "anyOf",
    "default",
}

_TYPES: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "null": (type(None),),
}


class SchemaError(Exception):
    pass


def _check_schema(node: Any, path: str = "#") -> None:
    if isinstance(node, dict):
        unknown = set(node) - _SUPPORTED
        if unknown and path.split("/")[-1] != "properties":
            raise SchemaError(f"unsupported schema keyword(s) {sorted(unknown)} at {path}")
        for k, v in node.items():
            if k in ("properties", "$defs"):
                for name, sub in v.items():
                    _check_schema(sub, f"{path}/{k}/{name}")
            elif k in ("items", "additionalProperties") and isinstance(v, dict):
                _check_schema(v, f"{path}/{k}")
            elif k == "anyOf":
                for i, sub in enumerate(v):
                    _check_schema(sub, f"{path}/anyOf/{i}")


@cache
def load_schema(name: str) -> dict[str, Any]:
    """Load a bundled schema by file name, e.g. ``evidence-1.0.json``."""
    text = resources.files("forge.data.schemas").joinpath(name).read_text(encoding="utf-8")
    schema: dict[str, Any] = json.loads(text)
    _check_schema(schema)
    return schema


def _type_ok(value: Any, typ: str) -> bool:
    if typ in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES[typ])


def validate(
    instance: Any, schema: dict[str, Any], *, root: dict[str, Any] | None = None, path: str = "$"
) -> list[str]:
    """Return a list of human-readable problems (empty list = valid)."""
    root = root if root is not None else schema
    errors: list[str] = []

    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            return [f"{path}: unsupported $ref {ref}"]
        target = root.get("$defs", {}).get(ref.split("/")[-1])
        if target is None:
            return [f"{path}: unresolved $ref {ref}"]
        return validate(instance, target, root=root, path=path)

    if "anyOf" in schema:
        if not any(not validate(instance, sub, root=root, path=path) for sub in schema["anyOf"]):
            errors.append(f"{path}: does not match any allowed form")
        return errors

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in types):
            return [f"{path}: expected {' or '.join(types)}, got {type(instance).__name__}"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not one of {schema['enum']}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: does not match pattern {schema['pattern']}")

    if isinstance(instance, int | float) and not isinstance(instance, bool) and "minimum" in schema:
        if instance < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required property '{req}'")
        props: dict[str, Any] = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, val in instance.items():
            sub_path = f"{path}.{key}"
            if key in props:
                errors.extend(validate(val, props[key], root=root, path=sub_path))
            elif addl is False:
                errors.append(f"{path}: unexpected property '{key}'")
            elif isinstance(addl, dict):
                errors.extend(validate(val, addl, root=root, path=sub_path))

    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            errors.extend(validate(item, schema["items"], root=root, path=f"{path}[{i}]"))

    return errors


def validate_named(instance: Any, schema_name: str) -> list[str]:
    return validate(instance, load_schema(schema_name))
