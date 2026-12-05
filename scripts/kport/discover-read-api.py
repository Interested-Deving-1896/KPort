#!/usr/bin/env python3
"""Unprivileged, read-only KPort Discover protocol adapter (JSON Lines v1)."""
from __future__ import annotations
import base64, hashlib, json, os, re, stat, sys
from pathlib import Path
from typing import Any

PROTOCOL = "1.0"
REPOSITORY_ID = "kport-local-index"
MAX_REQUEST = 64 * 1024
MAX_INDEX = 16 * 1024 * 1024
MAX_PAGE = 100
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+._-]{0,127}$")
PACKAGE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9+._-]*/[a-z0-9][a-z0-9+._-]*$")

class AdapterError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code, self.retryable = code, retryable

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError("non-finite JSON number")

def db_dir():
    configured = os.environ.get("KPORT_DB_DIR")
    return Path(configured).expanduser() if configured else Path.home() / ".local/share/kport/db"

def read_regular_file(path, limit):
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise AdapterError("DATABASE_UNAVAILABLE", "KPort package index is missing", True)
    except OSError:
        raise AdapterError("DATABASE_UNAVAILABLE", "KPort package index cannot be opened", True)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise AdapterError("INVALID_DATABASE", "KPort metadata is not a regular file")
        if info.st_size > limit:
            raise AdapterError("DATABASE_TOO_LARGE", "KPort metadata exceeds the size limit")
        chunks, total = [], 0
        while True:
            chunk = os.read(fd, min(65536, limit + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > limit:
                raise AdapterError("DATABASE_TOO_LARGE", "KPort metadata exceeds the size limit")
        return b"".join(chunks)
    finally:
        os.close(fd)

def load_snapshot():
    raw = read_regular_file(db_dir() / "index.json", MAX_INDEX)
    try:
        entries = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise AdapterError("INVALID_DATABASE", "KPort package index is malformed")
    if not isinstance(entries, list):
        raise AdapterError("INVALID_DATABASE", "KPort package index must be a JSON array")
    packages, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise AdapterError("INVALID_DATABASE", "KPort index contains a non-object entry")
        name, version, description, category = entry.get("n"), entry.get("v"), entry.get("d", ""), entry.get("c")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise AdapterError("INVALID_DATABASE", "KPort index contains an invalid package name")
        if not isinstance(category, str) or not NAME_RE.fullmatch(category):
            raise AdapterError("INVALID_DATABASE", "KPort index contains an invalid category")
        if not isinstance(version, str) or not version or len(version) > 128:
            raise AdapterError("INVALID_DATABASE", "KPort index contains an invalid version")
        if not isinstance(description, str) or len(description) > 16384:
            raise AdapterError("INVALID_DATABASE", "KPort index contains an invalid description")
        package_id = category + "/" + name
        if package_id in seen:
            continue
        seen.add(package_id)
        packages.append({"package_id": package_id, "name": name, "category": category,
                         "version": version, "summary": description[:1024] or None,
                         "repository_id": REPOSITORY_ID})
    packages.sort(key=lambda item: item["package_id"])
    return packages, hashlib.sha256(raw).hexdigest()

def is_installed(name):
    root = db_dir() / "installed"
    try:
        if not stat.S_ISDIR(os.lstat(root).st_mode):
            return False
        return stat.S_ISDIR(os.lstat(root / name).st_mode)
    except FileNotFoundError:
        return False

def package_record(item, revision):
    record = {"package_id": item["package_id"], "name": item["name"], "category": item["category"],
              "version": item["version"], "repository_id": REPOSITORY_ID,
              "metadata_revision": revision, "installed": is_installed(item["name"]),
              "provenance": {"source": "KPort local package index", "trust": "unknown"}}
    if item["summary"] is not None:
        record["summary"] = item["summary"]
    return record

def decode_token(token, revision):
    if token is None:
        return 0
    if not isinstance(token, str) or len(token) > 2048:
        raise AdapterError("INVALID_PAGE_TOKEN", "Page token is invalid")
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii") + b"=" * (-len(token) % 4))
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        offset = value["offset"]
        if set(value) != {"revision", "offset"} or value["revision"] != revision:
            raise ValueError()
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError()
        return offset
    except (ValueError, KeyError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        raise AdapterError("INVALID_PAGE_TOKEN", "Page token is invalid or stale")

def encode_token(revision, offset):
    raw = json.dumps({"revision": revision, "offset": offset}, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

def params_for(request, allowed):
    params = request.get("params", {})
    if not isinstance(params, dict) or set(params) - allowed:
        raise AdapterError("INVALID_PARAMS", "Request parameters are invalid")
    return params

def page(items, revision, params):
    size = params.get("page_size", 50)
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= MAX_PAGE:
        raise AdapterError("INVALID_PARAMS", "page_size must be between 1 and 100")
    offset = decode_token(params.get("page_token"), revision)
    selected = items[offset:offset + size]
    next_offset = offset + len(selected)
    return {"packages": [package_record(item, revision) for item in selected],
            "next_page_token": encode_token(revision, next_offset) if next_offset < len(items) else None}

def handle(request):
    request_id = request.get("request_id") if isinstance(request, dict) else None
    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 128:
        request_id = "invalid-request"
    try:
        if not isinstance(request, dict) or set(request) - {"protocol_version", "request_id", "method", "params"}:
            raise AdapterError("INVALID_REQUEST", "Request envelope is invalid")
        if request.get("protocol_version") != PROTOCOL:
            raise AdapterError("UNSUPPORTED_PROTOCOL", "Only protocol version 1.0 is supported")
        if request_id == "invalid-request":
            raise AdapterError("INVALID_REQUEST", "request_id is invalid")
        method = request.get("method")
        if not isinstance(method, str):
            raise AdapterError("INVALID_REQUEST", "method must be a string")
        if method == "GetCapabilities":
            params_for(request, set())
            exists = (db_dir() / "index.json").is_file()
            result = {"read_only": True, "methods": ["GetCapabilities", "SearchPackages", "GetPackage", "GetUpdates", "GetRepositoryState"],
                      "repository_health": "unknown" if exists else "unavailable"}
        elif method == "GetRepositoryState":
            params = params_for(request, {"repository_id"})
            if params.get("repository_id", REPOSITORY_ID) != REPOSITORY_ID:
                raise AdapterError("NOT_FOUND", "Repository was not found")
            try:
                _, revision = load_snapshot()
                result = {"repository_id": REPOSITORY_ID, "enabled": True, "health": "unknown",
                          "metadata_revision": revision, "metadata_freshness": "unknown", "trust": "unknown"}
            except AdapterError as error:
                if error.code != "DATABASE_UNAVAILABLE":
                    raise
                result = {"repository_id": REPOSITORY_ID, "enabled": False, "health": "unavailable",
                          "metadata_revision": None, "metadata_freshness": "missing", "trust": "unknown"}
        elif method in {"SearchPackages", "GetPackage", "GetUpdates"}:
            packages, revision = load_snapshot()
            if method == "GetPackage":
                params = params_for(request, {"package_id"})
                package_id = params.get("package_id")
                if not isinstance(package_id, str) or not PACKAGE_ID_RE.fullmatch(package_id):
                    raise AdapterError("INVALID_PARAMS", "package_id is invalid")
                item = next((p for p in packages if p["package_id"] == package_id), None)
                if item is None:
                    raise AdapterError("NOT_FOUND", "Package was not found")
                result = package_record(item, revision)
            elif method == "GetUpdates":
                result = page([], revision, params_for(request, {"page_size", "page_token"}))
            else:
                params = params_for(request, {"query", "category", "page_size", "page_token"})
                query, category = params.get("query", ""), params.get("category")
                if not isinstance(query, str) or len(query) > 256:
                    raise AdapterError("INVALID_PARAMS", "query must be at most 256 characters")
                if category is not None and (not isinstance(category, str) or not NAME_RE.fullmatch(category)):
                    raise AdapterError("INVALID_PARAMS", "category is invalid")
                q = query.casefold()
                found = [p for p in packages if (not category or p["category"] == category)
                         and (not q or q in p["name"].casefold() or q in (p["summary"] or "").casefold())]
                result = page(found, revision, params)
        else:
            raise AdapterError("METHOD_NOT_SUPPORTED", "Requested method is not supported")
        return {"protocol_version": PROTOCOL, "request_id": request_id, "method": method, "result": result}
    except AdapterError as error:
        return {"protocol_version": PROTOCOL, "request_id": request_id,
                "error": {"code": error.code, "message": str(error)[:2048], "retryable": error.retryable}}

def main():
    stream = sys.stdin.buffer
    while True:
        line = stream.readline(MAX_REQUEST + 1)
        if not line:
            break
        if len(line) > MAX_REQUEST:
            # Drain only this oversized record in bounded chunks.
            while line and not line.endswith(b"\n"):
                line = stream.readline(MAX_REQUEST + 1)
            response = {"protocol_version": PROTOCOL, "request_id": "invalid-request",
                        "error": {"code": "REQUEST_TOO_LARGE", "message": "Request exceeds 65536 bytes", "retryable": False}}
        else:
            try:
                request = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
                response = handle(request)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                response = {"protocol_version": PROTOCOL, "request_id": "invalid-request",
                            "error": {"code": "INVALID_JSON", "message": "Request is not valid UTF-8 JSON", "retryable": False}}
        sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=False) + "\n")
        sys.stdout.flush()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
