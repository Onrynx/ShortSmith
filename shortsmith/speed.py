"""How fast the writer really is on this computer, and which writer that suggests.

Choosing a writer used to follow fixed rules: the biggest one that fits in
memory, and later "no graphics chip, small writer". But two computers with
the same memory can differ tenfold in speed (a fast graphics card or an old
four-core processor, plugged in or on battery) and a rule cannot see that.

So the speed is measured. With every reply, Ollama says how many tokens it
read and wrote and how long each took. Those numbers are kept here, for each
writer and for plugged-in and battery apart, along with what a whole story
took. From them the app works out how long a story would take with every
writer on the list:

  measured   this writer has written on this computer: its own numbers
  scaled     another writer has: those numbers, scaled to this one's size
  hardware   nothing yet: worked out from the memory, processor and graphics

and recommends the most capable writer that still writes a story in good
time. Every video makes the numbers more exact, so the recommendation moves:
a computer faster than it looked is offered a better writer, and one slower
than it looked a quicker one.
"""
from __future__ import annotations

import math
import time

from .utils import STATE_DIR, log, read_json, write_json

_FILE = STATE_DIR / "writer_speed.json"
_DECAY = 0.8                # each reply counts for more than the ones before it
_MIN_WRITTEN = 8            # replies shorter than this say little about speed
_MIN_READ = 64
WORDS_PER_TOKEN = 0.75
# What one story costs, in tokens, until this computer has written one: the
# instructions and the story so far are read many times over, and the plan,
# the draft, the fixes and the length fitting are all written. Measured on a
# real Mac with Llama 3.2 3B: about 23,000 read and 7,000 written.
DEFAULT_STORY = {"read": 25000.0, "written": 7000.0}
GOOD_MINUTES = 15           # a story written in this long is comfortable
SLOW_MINUTES = 40           # past this, a quicker writer is the better choice

# How fast Apple's chips read memory, GB/s. The writer reads all of its
# weights for every token it writes, so on a Mac this sets the pace.
_APPLE = (("ultra", 800), ("m4 max", 410), ("max", 400), ("m4 pro", 273),
          ("m3 pro", 150), ("pro", 200), ("m5", 150), ("m4", 120), ("m3", 100),
          ("m2", 100), ("m1", 68))


# --------------------------------------------------------------------------- #
# What the hardware suggests, before anything is measured
# --------------------------------------------------------------------------- #
def _apple_gbps(name: str) -> float:
    low = (name or "").lower()
    for key, gbps in _APPLE:
        if key in low:
            return float(gbps)
    return 68.0


def _machine(hw: dict) -> dict:
    """Effective speeds for reading a writer's weights and its instructions.

    "fast" is the graphics chip, where the writer runs when it fits there;
    "cpu" is the processor, which takes whatever does not fit. Rough on
    purpose: measured numbers replace these as soon as there are any.
    """
    cores = int(hw.get("cpu_physical") or 0)
    if not cores:
        logical = int(hw.get("cpu_cores") or 4)
        cores = logical // 2 if logical >= 8 else logical
    cores = max(1, cores)
    cpu = {"bw": min(4.5 * cores, 45.0), "compute": 35.0 * cores}
    name = str(hw.get("cpu_name") or "")
    # A Mac in a virtual machine has no graphics chip the writer can use.
    if hw.get("unified_memory") and "virtual" not in name.lower():
        gbps = _apple_gbps(name or str(hw.get("gpu_name") or ""))
        return {"fast": {"bw": 0.7 * gbps, "compute": 10.0 * gbps,
                         "room": 0.67 * float(hw.get("ram_total_gb") or 8)}, "cpu": cpu}
    vram = 0.0 if hw.get("unified_memory") else float(hw.get("vram_gb") or 0)
    if vram >= 2:
        gbps = max(96.0, min(1000.0, 32.0 * vram))
        return {"fast": {"bw": 0.7 * gbps, "compute": 2300.0 * vram,
                         "room": vram - 0.8}, "cpu": cpu}
    return {"fast": None, "cpu": cpu}


def _predict(entry: dict, hw: dict) -> dict:
    """Tokens a second, written and read, that the hardware suggests."""
    m = _machine(hw)
    gb = float(entry.get("download_gb") or 2.0)
    params = float(entry.get("params") or 3.0)
    fast, cpu = m["fast"], m["cpu"]
    # The share of the writer that fits on the graphics chip; the rest runs
    # on the processor, which is many times slower and so sets the pace.
    f = 0.0 if not fast else max(0.0, min(1.0, fast["room"] / (gb * 1.15 + 0.3)))
    per_written = (1 - f) * gb / cpu["bw"] + (f * gb / fast["bw"] if f else 0.0)
    per_read = (1 - f) * params / cpu["compute"] + (f * params / fast["compute"] if f else 0.0)
    return {"written": 1.0 / per_written, "read": 1.0 / per_read}


# --------------------------------------------------------------------------- #
# What has been measured
# --------------------------------------------------------------------------- #
def _load() -> dict:
    from .hardware import _platform_key
    data = read_json(_FILE, {}) or {}
    if not isinstance(data, dict) or data.get("platform_key") != _platform_key():
        data = {"platform_key": _platform_key()}    # another computer's numbers
    for key in ("writers", "stories"):
        if not isinstance(data.get(key), dict):
            data[key] = {}
    return data


def record(model: str, written: int, written_s: float,
           read: int = 0, read_s: float = 0.0) -> None:
    """One reply's numbers, as Ollama reported them. Never raises."""
    keep_w = written >= _MIN_WRITTEN and written_s > 0
    keep_r = read >= _MIN_READ and read_s > 0
    if not model or not (keep_w or keep_r):
        return
    try:
        from .hardware import power_source
        data = _load()
        b = data["writers"].setdefault(model, {}).setdefault(power_source(), {})
        if keep_w:
            b["w_tok"] = float(b.get("w_tok", 0.0)) * _DECAY + written
            b["w_s"] = float(b.get("w_s", 0.0)) * _DECAY + written_s
            b["replies"] = int(b.get("replies", 0)) + 1
        if keep_r:
            b["r_tok"] = float(b.get("r_tok", 0.0)) * _DECAY + read
            b["r_s"] = float(b.get("r_s", 0.0)) * _DECAY + read_s
        b["at"] = int(time.time())
        write_json(_FILE, data)
    except Exception as exc:  # noqa: BLE001 -- a lost measurement costs nothing
        log("warn", f"could not keep the writer's speed: {exc}")


def record_story(model: str, read: int, written: int) -> None:
    """What one whole story took, in tokens read and written. Never raises."""
    if not model or written < 200:
        return
    try:
        data = _load()
        old = data["stories"].get(model)
        if isinstance(old, dict) and old.get("written"):
            new = {"read": 0.5 * float(old.get("read", read)) + 0.5 * read,
                   "written": 0.5 * float(old["written"]) + 0.5 * written,
                   "n": int(old.get("n", 1)) + 1}
        else:
            new = {"read": float(read), "written": float(written), "n": 1}
        data["stories"][model] = new
        write_json(_FILE, data)
    except Exception as exc:  # noqa: BLE001
        log("warn", f"could not keep the story's size: {exc}")


def _measured(data: dict, model: str, power: str) -> dict | None:
    """This writer's own numbers, from the current power source if it has
    any there, otherwise from the other one."""
    per = data["writers"].get(model) or {}
    for which in (power, "battery" if power == "plugged" else "plugged"):
        b = per.get(which) or {}
        if float(b.get("w_s", 0)) > 0 and float(b.get("w_tok", 0)) > 0:
            read = None
            if float(b.get("r_s", 0)) > 0 and float(b.get("r_tok", 0)) > 0:
                read = b["r_tok"] / b["r_s"]
            return {"written": b["w_tok"] / b["w_s"], "read": read,
                    "replies": int(b.get("replies", 0)), "power": which}
    return None


def _story(data: dict, tag: str) -> dict:
    own = data["stories"].get(tag)
    if isinstance(own, dict) and own.get("written"):
        return own
    known = [s for s in data["stories"].values()
             if isinstance(s, dict) and s.get("written") and s.get("read") is not None]
    if not known:
        return DEFAULT_STORY
    return {"read": sum(float(s["read"]) for s in known) / len(known),
            "written": sum(float(s["written"]) for s in known) / len(known)}


def _clamp(k: float) -> float:
    return max(0.05, min(5.0, k))


# --------------------------------------------------------------------------- #
# Predictions and the choice
# --------------------------------------------------------------------------- #
def estimate_all(catalog: list[dict], hw: dict) -> dict:
    """For each writer: minutes per story here, and where that came from.

    The hardware gives the shape (how the writers compare with each other on
    this computer: which fit on the graphics chip, how much bigger each is);
    measurements give the scale. A writer measured here uses its own numbers.
    One that is not is scaled from the measured writer nearest its size.
    """
    from .hardware import power_source
    power = power_source()
    data = _load()
    by_tag = {e["tag"]: e for e in catalog}
    guess = {t: _predict(e, hw) for t, e in by_tag.items()}
    seen = {t: m for t in by_tag if (m := _measured(data, t, power))}
    out = {}
    for tag, e in by_tag.items():
        if tag in seen:
            ref, source = tag, "measured"
        elif seen:
            size = float(e.get("download_gb") or 2.0)
            ref = min(seen, key=lambda t: abs(math.log(
                float(by_tag[t].get("download_gb") or 2.0) / size)))
            source = "scaled"
        else:
            ref, source = "", "hardware"
        if ref:
            m = seen[ref]
            k_w = _clamp(m["written"] / guess[ref]["written"])
            k_r = _clamp(m["read"] / guess[ref]["read"]) if m["read"] else k_w
            used = m["power"]
        else:
            k_w = k_r = 1.0
            used = power
        written = guess[tag]["written"] * k_w
        read = guess[tag]["read"] * k_r
        st = _story(data, tag)
        secs = float(st["read"]) / read + float(st["written"]) / written
        out[tag] = {"minutes": max(0.1, round(secs / 60, 1)), "speed": source,
                    "speed_from": ref if source == "scaled" else "",
                    "speed_power": used,
                    "words_per_second": round(written * WORDS_PER_TOKEN, 1)}
    return out


def choose(options: list[dict]) -> dict | None:
    """The most capable writer that writes a story in good time.

    Within GOOD_MINUTES if any can; otherwise within SLOW_MINUTES; otherwise
    the quickest. Writers of equal size keep the list's order. The tiniest
    writers are a last resort, for computers that can hold nothing bigger:
    they are quick, but they often cannot finish a story at all, and a render
    that stops with nothing is worse than one that takes longer.
    """
    runnable = [o for o in options if o.get("runnable") and o.get("minutes")]
    capable = [o for o in runnable if o.get("tier") != "tiny"] or runnable
    if not capable:
        return None
    good = [o for o in capable if o["minutes"] <= GOOD_MINUTES]
    pool = good or [o for o in capable if o["minutes"] <= SLOW_MINUTES]
    if pool:
        return max(pool, key=lambda o: o["params"])
    # All slow: the quickest, counting writers within a tenth of it as just
    # as quick, so a minute's difference never swaps one 3B writer for another.
    quickest = min(o["minutes"] for o in capable)
    return max((o for o in capable if o["minutes"] <= quickest * 1.1),
               key=lambda o: o["params"])


def say_minutes(m: float) -> str:
    if m < 1.5:
        return "a minute"
    if m < 60:
        return f"{int(round(m))} minutes"
    hours = round(m / 30) / 2
    return f"{hours:g} hours"


def explain(best: dict, labels: dict, power: str) -> str:
    """One plain sentence on why this writer is the one suggested."""
    when = say_minutes(best["minutes"])
    if best.get("speed") == "measured":
        basis = "going by how fast it has written on this computer."
    elif best.get("speed") == "scaled":
        other = labels.get(best.get("speed_from"), "another writer")
        basis = f"going by how fast {other} wrote on this computer."
    else:
        basis = ("an estimate from this computer's memory, processor and graphics. "
                 "It gets more exact after your first video.")
    s = f"{best['label']} suits this computer best: about {when} to write a story, {basis}"
    if best["minutes"] > SLOW_MINUTES:
        s += (" Every writer is slow on this computer, and this is the quickest one "
              "that reliably finishes a story. Writing online with your own free key "
              "takes a few minutes.")
    if power == "battery":
        s += (" You are on battery: laptops slow down unplugged, so it can take "
              "longer until you plug in.")
    return s
