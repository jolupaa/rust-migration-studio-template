"""Evaluate the JSON Schema subset used by the studio's versioned schemas."""
import json
from functools import lru_cache
from pathlib import Path
import re

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
TYPES = {"object": dict, "array": list, "integer": int, "boolean": bool, "null": type(None), "string": str}


@lru_cache(maxsize=32)
def schema(name):
    if not re.fullmatch(r"[a-z-]+\.schema\.json", name):
        raise ValueError(f"Invalid schema identifier: {name}")
    return json.loads((SCHEMAS / name).read_bytes())


def check(name, data):
    inspect(schema(name + ".schema.json"), data, name)


def inspect(rule, value, path):
    def need(condition, expected):
        if not condition:
            raise ValueError(f"{path}: expected {expected}")
    if "$ref" in rule:
        inspect(schema(rule["$ref"]), value, path)
        return
    if "anyOf" in rule:
        for option in rule["anyOf"]:
            try:
                inspect(option, value, path)
                return
            except ValueError:
                pass
        raise ValueError(f"{path}: does not match any permitted form")
    types = rule.get("type")
    if types:
        allowed = types if isinstance(types, list) else [types]
        need(type(value) in [TYPES[t] for t in allowed], " or ".join(allowed))
    if "const" in rule:
        need(value == rule["const"], rule["const"])
    if "enum" in rule:
        need(value in rule["enum"], "a permitted value")
    if isinstance(value, str):
        need(len(value) >= rule.get("minLength", 0), "nonempty text")
        if "pattern" in rule:
            need(re.search(rule["pattern"], value), "a valid identifier or digest")
    elif type(value) is int and "minimum" in rule:
        need(value >= rule["minimum"], f"a value >= {rule['minimum']}")
    elif isinstance(value, dict):
        for key in rule.get("required", []):
            need(key in value, f"field {key}")
        for key, item in value.items():
            child = rule.get("properties", {}).get(key, rule.get("additionalProperties", {}))
            if child:
                inspect(child, item, f"{path}.{key}")
    elif isinstance(value, list):
        need(len(value) >= rule.get("minItems", 0), "more items")
        if "maxItems" in rule:
            need(len(value) <= rule["maxItems"], "fewer items")
        if rule.get("uniqueItems"):
            need(len(value) == len({json.dumps(v, sort_keys=True) for v in value}), "distinct items")
        for i, item in enumerate(value):
            inspect(rule.get("items", {}), item, f"{path}[{i}]")
