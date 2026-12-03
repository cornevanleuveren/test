"""The rules of replit.md, in code: CSV -> proposed aspects -> Aspected index -> "like this, but" search.

Two uses:
  python reference.py load data/products.csv data/songs.csv data/support-questions.csv
      builds the example indexes on the demo server, so the examples open at once in the Replit app
      (the app derives the same index name from the same file and finds it there);
  python reference.py ask data/songs.csv 0 energy=less
      asks one question from the command line, to check a server.

Reads ASPECTED_URL (default http://127.0.0.1:8080) and ASPECTED_API_KEY. Python 3.9+, no packages.
Every rule below was checked against Aspected 0.4.0 on 2026-12-03.
"""
from __future__ import annotations
import csv
import hashlib
import io
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request

URL = os.getenv("ASPECTED_URL", "http://127.0.0.1:8080").rstrip("/")
KEY = os.getenv("ASPECTED_API_KEY", "")
MODEL = "nomic-embed-text-v1.5.f16.gguf"
MAX_ROWS = 2000
MAX_ASPECTS = 12
MAX_CATEGORY = 100
EMPTY = {"", "na", "n/a", "nan", "null", "none", "-", "?"}


def call(method: str, path: str, body=None, timeout: float = 600):
    req = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {KEY}"} if KEY else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def number(v: str):
    s = v.strip().replace(" ", "").lstrip("€$£").rstrip("%")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    try:
        x = float(s)
    except ValueError:
        return None
    return x if x == x and abs(x) != float("inf") else None


def read(path: str):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        delimiter = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    rd = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [h.strip() or f"column_{i + 1}" for i, h in enumerate(next(rd))]
    rows = [dict(zip(header, [v.strip() for v in r])) for r in rd if any(v.strip() for v in r)][:MAX_ROWS]
    return "csv-" + hashlib.sha1(raw).hexdigest()[:10], header, rows


def propose(header: list[str], rows: list[dict]) -> dict:
    """Which column becomes which aspect. The page shows this and lets a person switch columns off."""
    cols, texts, image = [], [], ""
    for h in header:
        vals = [r.get(h, "") for r in rows]
        filled = [v for v in vals if v.lower() not in EMPTY]
        distinct = len(set(filled))
        if len(filled) < 0.5 * len(rows) or distinct < 2:
            continue
        if sum(v.startswith("http") for v in filled) >= 0.8 * len(filled):
            image = image or h
            continue
        nums = [number(v) for v in filled]
        if sum(x is not None for x in nums) >= 0.95 * len(filled):
            xs = [x for x in nums if x is not None]
            lo, hi = min(xs), max(xs)
            row_number = all(x.is_integer() for x in xs) and distinct == len(filled) and hi - lo + 1 <= 1.05 * distinct
            if h.lower() in ("id", "index", "nr", "no") or row_number or lo == hi:
                continue
            cols.append({"column": h, "type": "number", "min": lo, "max": hi, "fill": statistics.median(xs)})
        elif distinct <= MAX_CATEGORY and distinct <= len(filled) / 2:
            values = sorted(set(filled))
            cols.append({"column": h, "type": "enum", "values": values + (["unknown"] if len(filled) < len(rows) else []), "fill": "unknown"})
        else:
            digits = sum(c.isdigit() for v in filled[:200] for c in v) / max(1, sum(len(v) for v in filled[:200]))
            id_like = distinct == len(filled) and not any(" " in v for v in filled[:200])
            if not id_like and digits < 0.2:
                texts.append(h)
    return {"title": texts[0] if texts else header[0], "text": texts[:3], "image": image, "aspects": cols[:MAX_ASPECTS]}


def schema(p: dict) -> list[dict]:
    s = []
    if p["text"]:
        s.append({"name": "text", "type": "text", "path": "$.text", "settings": {"model": MODEL}, "multiplier": 1.5})
    for c in p["aspects"]:
        name = aspect_name(c["column"])
        if c["type"] == "number":
            # A number's distance is 1 - cos(270 degrees x difference / range): it peaks at two thirds of the
            # range and falls after it. With the range at 1.5 x the data's span, further apart is always further.
            s.append({"name": name, "type": "number", "path": f"$.{name}",
                      "settings": {"min": c["min"], "max": c["min"] + 1.5 * (c["max"] - c["min"])}, "multiplier": 10})
        else:
            # maxValuesPerRadial 1: every value equally far from every other. The default (5) puts values on
            # a line, so "a" would be nearer to "b" than to "c".
            s.append({"name": name, "type": "enum", "path": f"$.{name}",
                      "settings": {"values": c["values"], "maxValuesPerRadial": 1}, "multiplier": 10})
    return s


def aspect_name(column: str) -> str:
    n = "".join(ch if ch.isalnum() else "_" for ch in column.strip().lower()).strip("_") or "column"
    return "c_" + n if n == "text" or n[0].isdigit() else n


def doc(p: dict, row: dict) -> dict:
    """Every aspect of the schema gets a value in every document: one missing or null value, a number as a
    string, a number outside min..max or an enum value not in the list rejects the whole batch (HTTP 400)."""
    d = {"_title": row.get(p["title"], ""), "_image": row.get(p["image"], "") if p["image"] else "", "_row": row}
    if p["text"]:
        d["text"] = ". ".join(row[c] for c in p["text"] if row.get(c))[:400] or "-"
    for c in p["aspects"]:
        v = row.get(c["column"], "")
        if c["type"] == "number":
            x = number(v) if v.lower() not in EMPTY else None
            d[aspect_name(c["column"])] = c["fill"] if x is None else min(max(x, c["min"]), c["max"])
        else:
            d[aspect_name(c["column"])] = v if v in c["values"] else c["fill"]
    return d


def row_id(i: int) -> str:
    return f"r{i:05d}"


def load(path: str) -> None:
    name, header, rows = read(path)
    p = propose(header, rows)
    status, got = call("GET", f"/indexes/{name}/docs?limit=1")
    if status == 200 and got.get("total") == len(rows):
        print(f"{path}: {name} is there, {len(rows)} rows")
        return
    call("DELETE", f"/indexes/{name}")
    status, got = call("PUT", f"/indexes/{name}", {"idSize": 32, "schema": schema(p), "hnsw": {"maxStoreSize": 2 * MAX_ROWS}})
    if status not in (200, 201):
        sys.exit(f"create {name}: HTTP {status} {got}")
    t0 = time.time()
    for i in range(0, len(rows), 100):
        part = [{"id": row_id(i + j), "doc": doc(p, r)} for j, r in enumerate(rows[i:i + 100])]
        status, got = call("POST", f"/indexes/{name}/docs", {"data": part})
        if status != 200:
            sys.exit(f"upload {name} at {i}: HTTP {status} {got}")
        print(f"\r{path}: {i + len(part)}/{len(rows)}", end="", flush=True)
    print(f"\n{path}: {name} built in {time.time() - t0:.0f} s; text: {p['text']}; aspects: {[(c['column'], c['type']) for c in p['aspects']]}")


def like(name: str, seed_id: str, changes: dict, weights: dict | None = None, k: int = 10) -> list[dict]:
    """"Like this row, but <aspect> less/more". changes: {aspect: "less" | "more" | "open"}."""
    _, index = call("GET", f"/indexes/{name}")
    _, seed = call("GET", f"/indexes/{name}/docs/{seed_id}")
    seed = seed["data"]["doc"]
    query = {}
    for a in index["data"]["schema"]:
        n, how = a["name"], changes.get(a["name"], "same")
        if how == "open":
            continue  # a sparse query: an aspect that is not named does not count
        v = seed[n]
        if how in ("less", "more") and a["type"] == "number":
            lo, top = a["settings"]["min"], a["settings"]["max"]
            hi = lo + (top - lo) / 1.5                       # the data's own maximum
            v = min(max(v + (hi - lo) * (0.25 if how == "more" else -0.25), lo), hi)
        query[n] = v
    body = {"k": 60, "query": query, "withExplanation": True}
    if weights:
        body["weights"] = weights
    status, got = call("POST", f"/indexes/{name}/search", body)
    if status != 200:
        sys.exit(f"search: HTTP {status} {got}")
    out = []
    for h in got["data"]:
        values = {e["name"]: e["value"] for e in h["explanation"]}
        moved = all((values[n] < seed[n]) if how == "less" else (values[n] > seed[n]) for n, how in changes.items() if how in ("less", "more"))
        if h["id"] != seed_id and moved:  # ranking is Aspected's; the direction is checked here
            out.append(h)
    return out[:k]


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "load":
        for f in sys.argv[2:]:
            load(f)
    elif len(sys.argv) > 3 and sys.argv[1] == "ask":
        name, header, rows = read(sys.argv[2])
        seed_id = row_id(int(sys.argv[3]))
        changes = dict(a.split("=") for a in sys.argv[4:])
        _, seed = call("GET", f"/indexes/{name}/docs/{seed_id}")
        print("like:", seed["data"]["doc"]["_title"], {n: seed["data"]["doc"][n] for n in changes}, "but", changes)
        for h in like(name, seed_id, changes):
            _, d = call("GET", f"/indexes/{name}/docs/{h['id']}")
            why = {e["name"]: round(e["distance"], 3) for e in h["explanation"] if "distance" in e}
            print(f"  {h['distance']:.3f}  {d['data']['doc']['_title'][:50]:50}  {why}")
    else:
        sys.exit(__doc__)
