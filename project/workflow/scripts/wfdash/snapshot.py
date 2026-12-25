"""The JSON the board page shows: every run, with tokens and cost per run and per task."""
from __future__ import annotations

from datetime import datetime, timezone

from wflow.context import Context

from .usage import messages, parse_time, price


def _empty() -> dict:
    return {"tokens": 0, "eur": 0.0}


def _add(bucket: dict, tokens: int, eur: float | None) -> None:
    bucket["tokens"] += tokens
    bucket["eur"] += eur or 0.0


def build(ctx: Context) -> dict:
    cost = ctx.config.cost
    runs = ctx.store.load_all()
    for state in runs:
        state["usage"] = _empty()
        for task in state["tasks"]:
            task["usage"] = _empty()
    windows = [(parse_time(s["created_at"]),
                parse_time(s["finished_at"]) if s["finished_at"] else float("inf"), s) for s in runs]
    unpriced = set()
    for _, session, at, model, usage in messages(ctx.root, {s for r in runs for s in r["sessions"]}):
        # A session that ran two features: the one started last owns the message.
        owners = [w for w in windows if session in w[2]["sessions"] and w[0] - 600 <= at <= w[1]]
        if not owners:
            continue
        state = max(owners, key=lambda w: w[0])[2]
        tokens, eur = price(model, usage, cost)
        if eur is None:
            unpriced.add(model)
        _add(state["usage"], tokens, eur)
        for task in state["tasks"]:
            if task["started_at"] and parse_time(task["started_at"]) <= at <= (
                    parse_time(task["ended_at"]) if task["ended_at"] else float("inf")):
                _add(task["usage"], tokens, eur)
                break
    return {"project": ctx.config.project_name, "runs": runs, "unpriced": sorted(unpriced),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
