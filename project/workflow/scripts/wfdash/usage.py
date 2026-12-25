"""Tokens and cost, from Claude Code's session logs (~/.claude/projects/<project>/*.jsonl)."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

LOGS = Path.home() / ".claude" / "projects"
_cache: dict[Path, tuple[tuple[float, int], list]] = {}


def parse_time(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def read_log(path: Path) -> list:
    """The assistant messages of one log file, cached until the file changes."""
    stat = path.stat()
    stamp = (stat.st_mtime, stat.st_size)
    cached = _cache.get(path)
    if cached and cached[0] == stamp:
        return cached[1]
    rows = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if '"usage"' not in line:
                continue
            try:
                entry = json.loads(line)
                message = entry["message"]
                if entry["type"] != "assistant" or message["model"] == "<synthetic>":
                    continue
                rows.append((message["id"], entry["sessionId"], parse_time(entry["timestamp"]),
                             message["model"], message["usage"]))
            except (KeyError, TypeError, ValueError):
                continue  # a half-written last line, or a shape we do not count
    _cache[path] = (stamp, rows)
    return rows


def messages(root: Path, sessions: set[str]) -> list:
    """One row per API message of the given sessions: the logs repeat usage once per content block."""
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(root))
    unique = {}
    for folder in LOGS.glob(prefix + "*"):
        for path in folder.rglob("*.jsonl"):
            for row in read_log(path):
                if row[1] in sessions:
                    unique[row[0]] = row
    return list(unique.values())


def price(model: str, usage: dict, cost: dict) -> tuple[int, float | None]:
    """(tokens, euros) of one message; euros is None for a model without a price."""
    fresh = usage.get("input_tokens") or 0
    output = usage.get("output_tokens") or 0
    read = usage.get("cache_read_input_tokens") or 0
    written = usage.get("cache_creation_input_tokens") or 0
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    tokens = fresh + output + read + written
    rate = next((v for k, v in cost["prices"].items() if model.startswith(k)), None)
    if rate is None:
        return tokens, None
    usd = (fresh * rate["input"] + output * rate["output"] + read * rate["cache_read"]
           + (written - hour) * rate["input"] * 1.25 + hour * rate["input"] * 2) / 1e6
    if usage.get("speed") == "fast":
        usd *= rate.get("fast_multiplier", 1)
    return tokens, usd * cost["usd_to_eur"]
