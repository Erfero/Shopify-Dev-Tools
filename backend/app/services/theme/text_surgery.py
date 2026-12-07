"""
Text Surgery — safe in-place text replacement for Shopify theme JSON files.

Instead of: json.loads() → modify dict → json.dumps()   (rewrites every byte)
We do:      locate the exact value in the raw file by its path → replace only that value

This guarantees:
  • Every byte outside the replaced text is preserved exactly as the original
  • \\/ URL escaping, Unicode encoding, formatting — all untouched
  • Two fields holding the same text are never confused with one another
"""
import json
import re
from json.decoder import scanstring
from pathlib import Path

from app.utils.json_handler import COMMENT_PATTERN

JsonPath = tuple  # e.g. ("sections", "main", "blocks", "abc", "settings", "heading")

_SPACE = re.compile(r"[ \t\r\n]*")
_SCALAR = re.compile(r"[^\s,\]}]+")


def _encode(value: str) -> str:
    """JSON-encode a string, with Shopify's forward-slash escaping convention (/ → \\/)."""
    return json.dumps(value, ensure_ascii=False).replace("/", "\\/")


def _scan(raw: str) -> tuple[dict[JsonPath, tuple[int, int]], dict[JsonPath, int], set[JsonPath]]:
    """Return the position of every string value, of the start of every object's content, and every path."""
    strings: dict[JsonPath, tuple[int, int]] = {}
    objects: dict[JsonPath, int] = {}
    paths: set[JsonPath] = set()

    def skip(i: int) -> int:
        return _SPACE.match(raw, i).end()

    def value(i: int, path: JsonPath) -> int:
        paths.add(path)
        i = skip(i)
        char = raw[i]
        if char == '"':
            _, end = scanstring(raw, i + 1, False)
            strings[path] = (i, end)
            return end
        if char in "{[":
            is_object = char == "{"
            close = "}" if is_object else "]"
            if is_object:
                objects[path] = i + 1
            i = skip(i + 1)
            index = 0
            while raw[i] != close:
                key = index
                if is_object:
                    key, i = scanstring(raw, i + 1, False)
                    i = skip(i) + 1  # the colon
                i = skip(value(i, path + (key,)))
                if raw[i] == ",":
                    i = skip(i + 1)
                index += 1
            return i + 1
        return _SCALAR.match(raw, i).end()

    header = COMMENT_PATTERN.match(raw)
    value(header.end() if header else 0, ())
    return strings, objects, paths


def apply_edits(file_path: Path, edits: dict[JsonPath, str]) -> int:
    """Set the given text values in a JSON file, in place. Returns the number applied.

    A field that does not exist yet is added to its settings object, as long as that object exists.
    """
    if not edits or not file_path.exists():
        return 0

    raw = file_path.read_bytes().decode("utf-8")
    strings, objects, existing = _scan(raw)

    patches: list[tuple[int, int, str]] = []
    added: dict[JsonPath, list[str]] = {}  # new fields, grouped by the object they go into
    for path, new in edits.items():
        if path in strings:
            start, end = strings[path]
            patches.append((start, end, _encode(new)))
        elif path and path[:-1] in objects and path not in existing:  # never a second key of the same name
            added.setdefault(path[:-1], []).append(f"{_encode(path[-1])}:{_encode(new)}")
    for parent, fields in added.items():
        start = objects[parent]
        empty = raw[_SPACE.match(raw, start).end()] == "}"
        patches.append((start, start, ",".join(fields) + ("" if empty else ",")))

    # From the end to the beginning, so that earlier positions stay valid
    for start, end, text in sorted(patches, key=lambda p: p[0], reverse=True):
        raw = raw[:start] + text + raw[end:]

    if patches:
        # write_bytes() keeps line endings unchanged on all platforms (write_text() adds CRLF on Windows)
        file_path.write_bytes(raw.encode("utf-8"))
    return len(edits) if patches else 0


def _paths_by_identity(data) -> dict[int, JsonPath]:
    """Map id(dict) → path, for every dict of a parsed file."""
    found: dict[int, JsonPath] = {}

    def walk(node, path: JsonPath) -> None:
        if isinstance(node, dict):
            found[id(node)] = path
            for key, child in node.items():
                walk(child, path + (key,))
        elif isinstance(node, list):
            for index, child in enumerate(node):
                walk(child, path + (index,))

    walk(data, ())
    return found


def apply_replacements(file_path: Path, data: dict, replacements: list[tuple[dict, str, str]]) -> int:
    """Apply a list of (settings, field, new_value), where `settings` is a dict found inside `data`.

    Updates both the file and `data`, so the parsed cache always matches the disk.
    """
    paths = _paths_by_identity(data)
    edits: dict[JsonPath, str] = {}
    for settings, field, new in replacements:
        path = paths.get(id(settings))
        if path is not None and field in settings:
            edits[path + (field,)] = new
            settings[field] = new
    return apply_edits(file_path, edits)
