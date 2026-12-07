#!/usr/bin/env python3
"""Read-only Debian dependency expression parser for KPort pin evidence."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

class ControlParseError(ValueError):
    pass

def parse_control_fields(text):
    stanzas, current, key = [], {}, None
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            if current: stanzas.append(current); current = {}
            key = None
            continue
        if line.startswith("#"): continue
        if line[:1].isspace():
            if key is None: raise ControlParseError(f"orphan continuation at line {number}")
            current[key] += "\n" + line[1:]
            continue
        match = re.match(r"^([A-Za-z0-9][A-Za-z0-9-]*):[ \t]*(.*)$", line)
        if not match: raise ControlParseError(f"invalid field at line {number}")
        key = match.group(1).lower()
        if key in current: raise ControlParseError(f"duplicate field {key!r} at line {number}")
        current[key] = match.group(2)
    if current: stanzas.append(current)
    return stanzas

def split_top_level(value, delimiter):
    parts, start, stack = [], 0, []
    pairs = {")":"(", "]":"[", ">":"<"}
    for index, char in enumerate(value):
        if char in "([<": stack.append(char)
        elif char in ")]>":
            if not stack or stack[-1] != pairs[char]:
                raise ControlParseError(f"unbalanced delimiter {char!r}")
            stack.pop()
        elif char == delimiter and not stack:
            parts.append(value[start:index].strip()); start = index + 1
    if stack: raise ControlParseError(f"unclosed delimiter {stack[-1]!r}")
    parts.append(value[start:].strip())
    return [part for part in parts if part]

def parse_atom(raw):
    original = raw.strip()
    if not original: raise ControlParseError("empty dependency alternative")
    if original.startswith("$"+"{") and original.endswith("}"):
        return {"raw":original,"package":original,"qualifier":None,"version_constraint":None,
                "architecture_restrictions":None,"build_profiles":[],"substitution_variable":True}
    match = re.match(r"^([a-z0-9][a-z0-9+.-]*)(?::([a-z0-9-]+))?(.*)$", original)
    if not match: raise ControlParseError(f"invalid dependency atom: {original!r}")
    name, qualifier, rest = match.groups()
    version, arch, profiles = None, None, []
    rest = rest.strip()
    if rest.startswith("("):
        close = rest.find(")")
        if close < 0: raise ControlParseError(f"unclosed version constraint: {original!r}")
        constraint = rest[1:close].strip()
        vm = re.match(r"^(<<|<=|=|>=|>>)\s+(.+)$", constraint)
        if not vm: raise ControlParseError(f"invalid version constraint: {constraint!r}")
        version = {"operator":vm.group(1),"version":vm.group(2).strip()}
        rest = rest[close+1:].strip()
    if rest.startswith("["):
        close = rest.find("]")
        if close < 0: raise ControlParseError(f"unclosed architecture restriction: {original!r}")
        arch = rest[1:close].split(); rest = rest[close+1:].strip()
    while rest.startswith("<"):
        close = rest.find(">")
        if close < 0: raise ControlParseError(f"unclosed build profile: {original!r}")
        profiles.append(rest[1:close].split()); rest = rest[close+1:].strip()
    if rest: raise ControlParseError(f"unparsed dependency suffix: {rest!r}")
    return {"raw":original,"package":name,"qualifier":qualifier,"version_constraint":version,
            "architecture_restrictions":arch,"build_profiles":profiles,"substitution_variable":False}

def parse_dependency_field(value):
    result = []
    for group in split_top_level(value, ","):
        alternatives = split_top_level(group, "|")
        result.append({"raw":group,"alternatives":[parse_atom(x) for x in alternatives],
                       "resolution":"unresolved" if len(alternatives) > 1 else "single"})
    return result

def parse_control(text, fields=("build-depends","depends","pre-depends")):
    result = []
    for index, stanza in enumerate(parse_control_fields(text)):
        selected = {field:parse_dependency_field(stanza[field]) for field in fields if field in stanza}
        if selected:
            result.append({"stanza_index":index,"package":stanza.get("package"),
                           "source":stanza.get("source"),"fields":selected})
    return {"format":"kport.debian-dependency-evidence/v1","stanzas":result}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("control", type=Path)
    ap.add_argument("--field", action="append", dest="fields")
    args = ap.parse_args()
    try:
        data = parse_control(args.control.read_text(encoding="utf-8"),
            tuple(x.lower() for x in args.fields) if args.fields else
            ("build-depends","depends","pre-depends"))
    except (OSError, UnicodeError, ControlParseError) as exc:
        print(f"error: {exc}", file=sys.stderr); return 2
    json.dump(data, sys.stdout, indent=2, sort_keys=True); sys.stdout.write("\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
