"""LLM backend selection + access. Local only — there is nowhere else to go.

Priority (non-mock):
  1. Ollama at OLLAMA_BASE_URL if reachable. Model chosen by free RAM:
       >= 16 GB free -> prefer a 14B, else a 3B-class model.
     The desired tag is reconciled against *installed* models so it works out of
     the box (e.g. qwen3:14b requested but qwen2.5:14b installed -> use that).
  2. Mock (canned), with a message saying Ollama is not answering.

There is deliberately no hosted fallback. An earlier version dropped through to
Gemini whenever Ollama was down and an API key happened to be present, which
meant the brief and every draft went to Google because of a line in a config
file — while the app told the user nothing leaves this computer.

Online writing (writer.py) is not a fallback either. It is used only when
the person chose it in Settings and gave their own key, and a failure there
stops the render and says why rather than quietly writing somewhere else.

--mock forces the mock backend with zero network calls.
"""
from __future__ import annotations

import time
from typing import Optional

from .config import detect_free_ram_gb, detect_total_ram_gb
from .utils import (awake_time, env, host_reachable, http_get_json, http_post_json,
                    log, slept_seconds)
from .writer import WriterUnavailable

# Ranked preferences. First installed match wins.
BIG_PREFS = ["qwen3:14b", "qwen2.5:14b", "qwen3:8b", "llama3.1:8b", "llama3:latest"]
SMALL_PREFS = ["llama3.2:3b", "qwen3:4b", "qwen2.5:3b", "phi3:mini", "qwen3:8b", "llama3:latest"]


def ollama_base_url() -> str:
    return env("OLLAMA_BASE_URL", "http://localhost:11434") or "http://localhost:11434"


def _installed_ollama_models(base: str) -> list[str]:
    try:
        data = http_get_json(f"{base}/api/tags", timeout=4)
        return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return []


# --------------------------------------------------------------------------- #
def select_model(mock: bool = False) -> dict:
    """Return {backend, model, base_url, reason}. Never raises."""
    if mock:
        return {"backend": "mock", "model": "mock", "base_url": "", "reason": "--mock: canned generator, zero network"}

    # Online, when the person chose it and gave a key that works. A choice
    # that is missing its key falls through to this computer, which is the
    # more private of the two, not to anywhere else.
    from . import writer
    if writer.ready():
        w = writer.load()
        return {"backend": "openai", "model": w["model"], "base_url": w["base_url"],
                "reason": f"writing online with {writer.label_of(w)} ({w['model']}), "
                          "as chosen in Settings"}

    free = detect_free_ram_gb()
    total = detect_total_ram_gb()
    base = ollama_base_url()

    if host_reachable(f"{base}/api/tags", timeout=4):
        installed = _installed_ollama_models(base)
        override = env("OLLAMA_MODEL")
        # The model the person chose in Settings, when it is still installed,
        # wins over everything else. There used to be no way to choose: an
        # OLLAMA_MODEL line in a .env file pinned one model no matter what was
        # downloaded, and without that line free memory decided alone. The
        # .env line now applies only when nothing has been chosen.
        chosen = writer.local_choice()
        if chosen and chosen in installed:
            return {"backend": "ollama", "model": chosen, "base_url": base,
                    "reason": f"Ollama up; using {chosen}, chosen in Settings"}
        # Nothing chosen: the best of the downloaded writers for how fast this
        # computer really runs them, the same judgement as the recommendation.
        if not override:
            try:
                from .model_profiles import best_installed
                pick = best_installed(installed)
            except Exception as exc:  # noqa: BLE001 -- the old order still works
                log("warn", f"could not judge the writers here: {exc}")
                pick = None
            if pick:
                return {"backend": "ollama", "model": pick, "base_url": base,
                        "reason": f"Ollama up; using {pick}, the best writer here "
                                  "for this computer's speed"}
        prefs = ([override] if override else []) + (BIG_PREFS if free >= 16 else SMALL_PREFS)
        size_note = f"{free}GB free / {total}GB total -> {'14B-class' if free >= 16 else '3B/8B-class'}"
        # first preferred that is actually installed
        for want in prefs:
            for have in installed:
                if have == want or have.split(":")[0] == want.split(":")[0]:
                    return {"backend": "ollama", "model": have, "base_url": base,
                            "reason": f"Ollama up ({size_note}); using {have}"}
        # nothing matched but server is up: try the first preference anyway (may pull)
        if installed:
            return {"backend": "ollama", "model": installed[0], "base_url": base,
                    "reason": f"Ollama up ({size_note}); no preferred tag installed, using {installed[0]}"}
        want = prefs[0] if prefs else "llama3.2:3b"
        return {"backend": "ollama", "model": want, "base_url": base,
                "reason": f"Ollama up ({size_note}); no models installed, will try {want}"}

    # There is no hosted fallback. A cloud model would mean the brief, the plan
    # and every draft leaving this machine the moment Ollama happened to be
    # down — a failure mode nobody asked for, triggered by an API key sitting
    # in a config file. If the local engine is not answering, say so.
    return {"backend": "mock", "model": "mock", "base_url": "",
            "reason": "Ollama is not reachable — start it, or open Settings to "
                      "install a model"}


def unload(model_info: dict) -> None:
    """Ask Ollama to drop the writer from memory now.

    It otherwise stays loaded for five minutes after its last request, which
    is exactly while the voice, the captions and the video encoder all want
    memory of their own. On an 8 GB laptop that is the difference between
    working and swapping.
    """
    if (model_info or {}).get("backend") != "ollama":
        return
    try:
        http_post_json(f"{model_info['base_url']}/api/generate",
                       {"model": model_info["model"], "keep_alive": 0}, timeout=20)
    except Exception:  # noqa: BLE001
        pass


# --------------------------------------------------------------------------- #
# Local writing, watched while it happens
# --------------------------------------------------------------------------- #
# A request to the local writer used to be sent and then waited on in silence.
# Ollama sends nothing back until a reply is finished, so a reply that was
# crawling -- or never coming, because the computer had run out of memory --
# looked exactly like one nearly done, until a ten-minute limit ran out. A
# story makes dozens of requests, and the passes after the first draft gave
# up on a failed one and went on to the next, which waited out its own ten
# minutes. On a slow Mac that was hours at step 1 with nothing on screen
# changing. Replies are now read as they are written: the screen shows them
# moving, a writer that stops is noticed within minutes, one far too slow
# ever to finish says so, and after that nothing more is asked of it.
READY_SECONDS = 600     # loading the writer and reading the request: its first word
STALL_SECONDS = 150     # the longest silence allowed once it has started writing
SLOW_RATE = 1.0         # tokens a second; sustained below this, the computer is struggling
SLOW_AFTER = 90         # seconds of writing before its speed is judged
WORDS_PER_TOKEN = 0.75

# This render's writing so far. The speed shown on screen, and the trimming of
# optional work on slow computers, are measured from it.
STATS = {"calls": 0, "tokens": 0, "writing_s": 0.0, "read_tokens": 0, "read_s": 0.0}
_watcher = None
_broken: Optional[WriterUnavailable] = None

_WHAT_TO_DO = ("Close other apps (games, and browsers with many tabs) and try "
               "again, choose a smaller writer in Settings, or write online with "
               "your own key, which takes a few minutes.")


class WriterStalled(WriterUnavailable):
    """The local writer never started, stopped partway, or is far too slow.

    A WriterUnavailable, so the story stages stop and say why rather than
    carry on with a stock plan.
    """


def reset_run() -> None:
    """Start a render with a clean slate: no speed measured, nothing broken."""
    global _broken
    _broken = None
    STATS.update(calls=0, tokens=0, writing_s=0.0, read_tokens=0, read_s=0.0)


def watch(fn) -> None:
    """Have fn(info) told, every two seconds, how the reply being written is going.

    info = {"phase": "loading" | "reading" | "writing", "seconds": int,
            "words": int, "per_second": float (words)}. None stops it. A
    watcher that raises is ignored.
    """
    global _watcher
    _watcher = fn


def writing_speed() -> float:
    """Tokens a second across this render's replies so far; 0 before the first."""
    secs = STATS["writing_s"]
    return round(STATS["tokens"] / secs, 2) if secs > 0 else 0.0


def ollama_options(model: str) -> dict:
    """The memory and length settings every request to this model carries.

    The context size has to be the same on every request, the warm-up at
    start-up included: Ollama loads a model for one size, and a request asking
    for another makes it unload and load the whole model again.

    Ollama's own default context is far too small once the story rules and
    the draft so far are in the request; it silently cut them short and gave
    stubby scripts. The right size depends on the model (a 14B holds 16k
    comfortably, a 1.5B cannot), so it comes from the model's profile. A
    setting in .env still wins, for anyone who wants it by hand.
    """
    from .model_profiles import profile_for
    prof = profile_for(model)
    return {"num_ctx": int(env("OLLAMA_NUM_CTX", "") or prof["num_ctx"]),
            "num_predict": int(env("OLLAMA_NUM_PREDICT", "") or prof["num_predict"])}


def _limit(name: str, default: float) -> float:
    try:
        return max(0.5, float(env(name, "") or default))
    except ValueError:
        return float(default)


def _tell(info: dict) -> None:
    fn = _watcher
    if fn:
        try:
            fn(info)
        except Exception:  # noqa: BLE001 — progress must never break writing
            pass


def _model_loaded(base: str, model: str) -> Optional[bool]:
    try:
        data = http_get_json(f"{base}/api/ps", timeout=3)
    except Exception:  # noqa: BLE001
        return None
    names = {str(m.get("name") or m.get("model") or "")
             for m in (data or {}).get("models") or []}
    return model in names or (":" not in model and f"{model}:latest" in names)


class _Slept(Exception):
    """The computer slept (a closed lid) while waiting for the writer.

    Nothing went wrong: the time was not the writer's. The reply is asked for
    again without counting as a failed try."""


class _WentSilent(Exception):
    """It started writing, then stopped: worth one more try (see _ollama_chat)."""


class _Refused(Exception):
    def __init__(self, status: int, said: str):
        super().__init__(f"{status}: {said}")
        self.status, self.said = status, said


def _minutes(seconds: float) -> str:
    n = max(1, int(seconds // 60))     # "after 2 minutes" is true of 150 seconds
    return "1 minute" if n == 1 else f"{n} minutes"


def _not_ready(phase: str, limit: float) -> WriterStalled:
    mins = _minutes(limit)
    if phase == "reading":
        return WriterStalled(
            f"The writer had not started writing after {mins} of reading "
            "its instructions, so this story was stopped. This computer is too "
            "slow for this writer. Choose a smaller writer in Settings, or write "
            "online with your own key, which takes a few minutes.")
    return WriterStalled(
        f"The writer was still loading into memory after {mins}, so this "
        "story was stopped. The computer is probably short of free memory. "
        + _WHAT_TO_DO)


def _too_slow(rate: float) -> WriterStalled:
    wpm = max(1, int(rate * WORDS_PER_TOKEN * 60))
    return WriterStalled(
        f"This computer is writing too slowly for this writer right now (about "
        f"{wpm} words a minute), so this story was stopped rather than left "
        "running for hours. " + _WHAT_TO_DO)


def _plain_failure(said: str) -> WriterUnavailable:
    low = said.lower()
    if any(w in low for w in ("memory", "killed", "terminated", "oom")):
        return WriterUnavailable(
            "The writer could not fit in this computer's free memory, so this "
            "story was stopped. " + _WHAT_TO_DO)
    return WriterUnavailable(
        "The writer could not start on this computer, so this story was "
        "stopped. Try again. If it happens again, close other apps, choose a "
        "smaller writer in Settings, or write online with your own key.")


def _stream_reply(base: str, payload: dict, writing_limit: float,
                  ready_s: float | None = None) -> str:
    """Send one request with streaming on, and read the reply as it is written."""
    import http.client
    import json
    import socket
    import threading
    import urllib.parse

    ready_s = ready_s or _limit("SHORTSMITH_WRITER_READY", READY_SECONDS)
    stall_s = _limit("SHORTSMITH_WRITER_STALL", STALL_SECONDS)
    slow_after = _limit("SHORTSMITH_WRITER_SLOW_AFTER", SLOW_AFTER)
    model = payload["model"]
    u = urllib.parse.urlsplit(base)
    began = awake_time()
    st = {"phase": "loading", "tokens": 0, "first": 0.0}
    stop = threading.Event()

    def ticker() -> None:
        checked = 0.0
        while not stop.wait(2.0):
            now = awake_time()
            # Before the first word: still loading the model, or reading?
            if st["phase"] != "writing" and now - checked >= 15:
                checked = now
                loaded = _model_loaded(base, model)
                if loaded is not None and st["phase"] != "writing":
                    st["phase"] = "reading" if loaded else "loading"
            words = int(st["tokens"] * WORDS_PER_TOKEN)
            writing = now - st["first"] if st["first"] else 0.0
            _tell({"phase": st["phase"], "seconds": int(now - began), "words": words,
                   "per_second": round(words / writing, 1) if writing > 1 else 0.0})

    tick = threading.Thread(target=ticker, daemon=True)
    conn = http.client.HTTPConnection(u.hostname or "localhost", u.port or 80,
                                      timeout=ready_s)
    tick.start()
    try:
        conn.request("POST", u.path.rstrip("/") + "/api/chat",
                     body=json.dumps(payload).encode("utf-8"),
                     headers={"Content-Type": "application/json"})
        sock = conn.sock
        asleep = slept_seconds()
        try:
            resp = conn.getresponse()
        except TimeoutError:
            if slept_seconds() - asleep > 5:
                raise _Slept() from None
            raise _not_ready(st["phase"], ready_s) from None
        if resp.status >= 400:
            said = resp.read(4000).decode("utf-8", "replace")
            try:
                said = str(json.loads(said).get("error") or said)
            except Exception:  # noqa: BLE001
                pass
            raise _Refused(resp.status, said.strip()[:300])
        parts: list[str] = []
        blank_run = 0
        while True:
            if sock is not None:
                sock.settimeout(stall_s if st["first"]
                                else max(1.0, ready_s - (awake_time() - began)))
            asleep = slept_seconds()
            try:
                line = resp.readline()
            except (TimeoutError, socket.timeout):
                # A wait that ran out because the computer slept through it is
                # not the writer going quiet.
                if slept_seconds() - asleep > 5:
                    raise _Slept() from None
                if st["first"]:
                    raise _WentSilent(
                        "The writer stopped partway through and had not carried on "
                        f"after {_minutes(stall_s)}, so this story was stopped. This "
                        "usually means the computer ran out of free memory. "
                        + _WHAT_TO_DO) from None
                raise _not_ready(st["phase"], ready_s) from None
            if not line:
                raise RuntimeError("the writer closed the connection before finishing")
            try:
                chunk = json.loads(line)
            except ValueError:
                continue
            if chunk.get("error"):
                raise _Refused(500, str(chunk["error"])[:300])
            msg = chunk.get("message") or {}
            piece = msg.get("content") or ""
            if piece or msg.get("thinking"):
                now = awake_time()
                if not st["first"]:
                    st["first"], st["phase"] = now, "writing"
                st["tokens"] += 1
                if piece:
                    parts.append(piece)
                    # Under a JSON shape a small model can get stuck writing
                    # blank space it is not allowed to stop: give up on the reply.
                    blank_run = blank_run + 1 if not piece.strip() else 0
                    if blank_run > 300:
                        raise ValueError("the writer got stuck writing blank space")
                writing = now - st["first"]
                if (writing >= slow_after and st["tokens"] / writing < SLOW_RATE) \
                        or writing > writing_limit:
                    raise _too_slow(st["tokens"] / max(writing, 1.0))
            if chunk.get("done"):
                n = int(chunk.get("eval_count") or st["tokens"])
                secs = float(chunk.get("eval_duration") or 0) / 1e9
                if secs <= 0 and st["first"]:
                    secs = awake_time() - st["first"]
                STATS["calls"] += 1
                STATS["tokens"] += n
                STATS["writing_s"] += secs
                # Kept, so the app knows how fast each writer really is on
                # this computer and can suggest one by that (speed.py).
                read_n = int(chunk.get("prompt_eval_count") or 0)
                read_s = float(chunk.get("prompt_eval_duration") or 0) / 1e9
                STATS["read_tokens"] += read_n
                STATS["read_s"] += read_s
                from .speed import record
                record(model, n, secs, read_n, read_s)
                return "".join(parts)
    finally:
        stop.set()
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
        tick.join(timeout=5)


def _ollama_chat(base: str, payload: dict, writing_limit: float) -> str:
    """One reply, tried a second time if Ollama failed, was not there, or went
    silent partway through.

    A model that did not load in time often loads on the next attempt, and a
    pause from a busy moment often passes. A second failure is the computer,
    and is said plainly. A writer far too slow, or one that never started,
    is not asked again: those do not pass in a few minutes.
    """
    model = payload["model"]
    ready = None
    attempt = naps = 0
    while attempt < 2:
        attempt += 1
        try:
            return _stream_reply(base, payload, writing_limit, ready)
        except _Slept:
            naps += 1
            if naps > 20:
                raise WriterStalled(
                    "The computer kept going to sleep while the writer was working, "
                    "so this story was stopped. Keep the lid open until the video is "
                    "finished.") from None
            log("info", "the computer was asleep while the writer worked; asking again")
            attempt -= 1
            continue
        except _WentSilent as quiet:
            if attempt == 2:
                raise WriterStalled(str(quiet)) from None
            # A busy moment -- a game, a backup, a video in the browser -- can
            # pause the writer for minutes and pass: on a laptop running a
            # game, one reply that takes two seconds took three minutes. Once
            # more, with less patience for the first word.
            log("warn", "the writer went silent partway through; asking once more")
            ready = min(_limit("SHORTSMITH_WRITER_READY", READY_SECONDS), 240.0)
        except _Refused as r:
            if r.status == 404:
                raise WriterUnavailable(
                    f"The writer {model} is not on this computer any more. Choose "
                    "one in Settings, under How it writes.") from None
            if r.status < 500:
                raise RuntimeError(f"the writer refused the request ({r.said[:160]})") from None
            if attempt == 2:
                raise _plain_failure(r.said) from None
            log("warn", f"the writer failed ({r.said[:160]}); trying once more")
        except ConnectionError as exc:
            if attempt == 2:
                raise WriterUnavailable(
                    "The writer on this computer stopped running, so this story was "
                    "stopped. Open Ollama, or restart Shortsmith, then try again.") from None
            log("warn", f"could not reach the writer ({exc}); trying once more")
        time.sleep(_limit("SHORTSMITH_WRITER_RETRY_PAUSE", 5))
    raise RuntimeError("unreachable")


# --------------------------------------------------------------------------- #
# Direct completion (single-shot fallback path, no CrewAI needed)
# --------------------------------------------------------------------------- #
def complete(system: str, user: str, model_info: dict,
             json_mode: bool = False, temperature: float = 0.7,
             timeout: float = 180.0, schema: dict | None = None) -> str:
    """Chat-complete against the selected backend. Raises on failure.

    `schema` is a JSON Schema the reply must fit. Ollama compiles it into a
    grammar and the model cannot write anything that breaks it -- so "exactly
    four scenes" stops being a request and becomes a fact. Small models
    ignore counts written in words all the time; asked in words for one scene
    and given a four-scene shape, an 8B wrote four.
    """
    global _broken
    backend = model_info.get("backend")
    if backend == "openai":
        from .writer import chat
        return chat(system, user, model_info, json_mode=json_mode or bool(schema),
                    temperature=temperature, timeout=timeout)
    if backend == "ollama":
        if _broken is not None:
            # The writer already stopped or failed in this render. The passes
            # still to come would each wait out their own limits before
            # failing the same way, so they are told at once.
            raise _broken
        payload = {
            "model": model_info["model"],
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": True,
            "options": {"temperature": temperature,
                        **ollama_options(model_info["model"])},
        }
        if schema:
            payload["format"] = schema
        elif json_mode:
            payload["format"] = "json"
        if model_info["model"].startswith(("qwen3", "deepseek-r1")):
            payload["think"] = False  # thinking mode is 10x slower; not needed here
        base = model_info["base_url"]
        writing_limit = max(float(timeout or 0), 600.0)
        began = awake_time()
        try:
            try:
                return _ollama_chat(base, payload, writing_limit)
            except WriterUnavailable:
                raise
            except Exception:
                # An Ollama too old to take a shape refuses at once. Anything
                # that took longer than that failed for another reason, and
                # asking again would only double the wait.
                if not schema or awake_time() - began > 20:
                    raise
                payload["format"] = "json"
                return _ollama_chat(base, payload, writing_limit)
        except WriterUnavailable as exc:
            _broken = exc
            raise
    raise RuntimeError(f"backend '{backend}' cannot complete()")
