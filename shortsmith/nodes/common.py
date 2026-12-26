"""Shared node helpers: live progress + fallback/error bookkeeping.

Every node calls progress() so !status can show which stage each lane is in, and
add_fallback()/add_error() so degradations and failures land in the bottleneck
feed and (for yellow/red) get pushed to the phone.
"""
from __future__ import annotations

import threading

from ..notify import notify
from ..utils import log, slept_seconds, write_status

STAGES = ["script", "voice", "canvas", "cutter", "herald"]

# live() writes the status file from the writer's progress thread while
# progress() writes it from the render: the lock keeps the two in order, so an
# older update never lands on top of a newer one.
_LOCK = threading.Lock()
_LAST: dict = {}


def progress(state: dict, stage: str, message: str, pct: float | None = None,
             severity: str = "info", extra: dict | None = None) -> None:
    state["stage"] = stage
    data = {
        "stage": stage,
        "message": message,
        "pct": pct,
        "run_id": state.get("run_id"),
        "channel": state.get("channel"),
        "lane": state.get("lane"),
        "mock": state.get("mock"),
        "title": (state.get("script") or {}).get("title"),
    }
    if state.get("slow_note"):
        data["slow_note"] = state["slow_note"]
    data.update(_asleep(state))
    if extra:
        data.update(extra)
    lane = state.get("lane", "?")
    with _LOCK:
        _LAST[lane] = data
        try:
            write_status(lane, data)
        except OSError as exc:
            # The screen misses one update; the render carries on. A status
            # line was never worth stopping a video for.
            log("warn", f"could not update the progress screen: {exc}")
    notify(severity, lane, state.get("channel", "?"),
           stage, message, details=extra, push=(severity in ("red", "yellow", "green")))


def live(state: dict, text: str) -> None:
    """Show what is happening this moment, under the current step.

    Called every couple of seconds while the writer works, so the screen moves
    even while one reply takes minutes. Not logged, and it never raises.
    """
    lane = state.get("lane", "?")
    try:
        with _LOCK:
            data = _LAST.get(lane)
            if data is not None:
                write_status(lane, {**data, "live": text, **_asleep(state)})
    except Exception:  # noqa: BLE001 — a status line must never stop a render
        pass


def _asleep(state: dict) -> dict:
    """A line for the progress screen once the computer has slept mid-video.

    Otherwise a video that paused for an hour under a closed lid just looks
    like one that took an hour."""
    try:
        gone = slept_seconds() - float(state.get("asleep_at_start") or 0.0)
    except Exception:  # noqa: BLE001
        return {}
    if gone < 60:
        return {}
    n = max(1, round(gone / 60))
    return {"asleep_note": f"The computer was asleep for {n} minute{'' if n == 1 else 's'} "
                           "while this was being made. It paused, and carried on when "
                           "it woke."}


def add_fallback(state: dict, stage: str, note: str) -> None:
    state.setdefault("fallbacks", []).append(note)
    notify("yellow", state.get("lane", "?"), state.get("channel", "?"), stage, note)


def add_error(state: dict, stage: str, note: str) -> None:
    state.setdefault("errors", []).append(note)
    notify("red", state.get("lane", "?"), state.get("channel", "?"), stage, note)


def mark_done(state: dict, stage: str, message: str, extra: dict | None = None) -> None:
    progress(state, stage, message, pct=100.0, severity="green", extra=extra)
