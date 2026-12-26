"""Startup — bring the AI up when the app opens, and take it down after.

Ollama normally installs itself as a login item and sits in memory all day
holding a multi-gigabyte model, whether or not you are making videos. That is a
poor deal on a laptop. Shortsmith starts it when the app opens and stops it
again on the way out — but only if Shortsmith was the one that started it, so a
machine where Ollama is deliberately always-on is left alone.

Progress is reported honestly. Four of the five stages are real checks with
real completion points. The fifth — loading the model into memory — gives no
progress signal at all, so instead of inventing a spinner we time how long it
took last time and drive the bar from that, holding at 99% until the model
genuinely answers. The estimate improves every launch.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .utils import CREATE_NO_WINDOW, STATE_DIR, log, read_json, write_json

_TIMINGS = STATE_DIR / "boot_timing.json"
_OLLAMA_PID = STATE_DIR / "ollama.pid"
_DEFAULT_WARM = 25.0          # seconds, before we have measured a real one

# Live state the UI polls.
BOOT: dict = {
    "stage": "idle", "percent": 0.0, "message": "", "ready": False,
    "error": None, "model": None, "started_ollama": False, "elapsed": 0.0,
}
_proc: list = []              # the Ollama process, when we started it
_lock = threading.Lock()


def _base_url() -> str:
    from .llm import ollama_base_url
    return ollama_base_url()


def _get(path: str, timeout: float = 3.0):
    try:
        with urllib.request.urlopen(f"{_base_url()}{path}", timeout=timeout) as r:
            import json
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None


def _set(stage: str, percent: float, message: str) -> None:
    with _lock:
        BOOT.update(stage=stage, percent=round(percent, 1), message=message)


def _ollama_binary() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
        Path("/usr/local/bin/ollama"),
        Path("/opt/homebrew/bin/ollama"),
        Path("/Applications/Ollama.app/Contents/Resources/ollama"),
    ]
    for c in candidates:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            continue
    return None


def _adopt_orphan() -> bool:
    """True if the running Ollama is an orphan from a previous Shortsmith run.

    A force-quit or a crash skips cleanup, so the engine can be left resident.
    Recording the pid we spawn lets the next launch recognise and re-own it
    instead of leaving it running for the rest of the day.
    """
    try:
        pid = int((_OLLAMA_PID.read_text() or "0").strip() or 0)
    except Exception:  # noqa: BLE001
        return False
    if pid <= 0:
        return False
    try:
        import psutil  # type: ignore
        if not psutil.pid_exists(pid):
            return False
        name = psutil.Process(pid).name().lower()
    except Exception:  # noqa: BLE001
        return False
    if "ollama" not in name:
        return False

    class _Adopted:
        def __init__(self, pid):
            self.pid = pid

        def poll(self):
            try:
                import psutil
                return None if psutil.pid_exists(self.pid) else 0
            except Exception:  # noqa: BLE001
                return 0

    _proc.append(_Adopted(pid))
    log("info", f"adopted an orphaned AI engine (pid {pid}) from a previous run")
    return True


def _warm_estimate() -> float:
    data = read_json(_TIMINGS, {}) or {}
    try:
        return max(4.0, min(180.0, float(data.get("warm_seconds", _DEFAULT_WARM))))
    except Exception:  # noqa: BLE001
        return _DEFAULT_WARM


def _record_warm(seconds: float) -> None:
    data = read_json(_TIMINGS, {}) or {}
    prev = float(data.get("warm_seconds", seconds) or seconds)
    # ease toward the new measurement so one cold boot doesn't skew it
    data["warm_seconds"] = round(prev + 0.5 * (seconds - prev), 2)
    try:
        write_json(_TIMINGS, data)
    except Exception:  # noqa: BLE001
        pass


def _warm_model(model: str) -> None:
    """Ask for a short reply so the weights are resident before the user clicks,
    and so how fast this writer runs here is known before the first video.

    It loads the model with the same context size the story requests use.
    Without that, Ollama loaded it here at its own default size, and the first
    story request made it unload and load the whole model again: on a slow
    computer, minutes spent loading twice.
    """
    import json
    from .llm import ollama_options
    payload = json.dumps({"model": model, "prompt": "Describe a quiet harbour at dawn.",
                          "stream": False,
                          "options": {"num_predict": 24,
                                      "num_ctx": ollama_options(model)["num_ctx"]}}).encode()
    req = urllib.request.Request(f"{_base_url()}/api/generate", data=payload,
                                 headers={"Content-Type": "application/json"})
    # Three minutes, not ten. The app is not usable until this returns, and on
    # a computer short of memory a load can take far longer; past this the app
    # opens anyway and the first video finishes loading the writer, saying so.
    raw = urllib.request.urlopen(req, timeout=180).read()
    try:
        r = json.loads(raw.decode("utf-8", "replace"))
        from .speed import record
        record(model, int(r.get("eval_count") or 0), float(r.get("eval_duration") or 0) / 1e9,
               int(r.get("prompt_eval_count") or 0),
               float(r.get("prompt_eval_duration") or 0) / 1e9)
    except Exception:  # noqa: BLE001 -- the warm-up did its job either way
        pass


def _run() -> None:
    t0 = time.time()
    try:
        # ---- 0. writing online? then there is nothing to start -------- #
        # Ollama is not started at all: on a small laptop that chose online
        # writing, its memory is better left to the video stages.
        from . import writer
        if writer.ready():
            w = writer.load()
            with _lock:
                BOOT.update(stage="ready", percent=100.0, ready=True, error=None,
                            reason=None, online=True, model=w.get("model"),
                            message=f"Writing online with {writer.label_of(w)}",
                            elapsed=round(time.time() - t0, 1))
            log("info", f"startup: writing online with {writer.label_of(w)} "
                        f"({w.get('model')}); Ollama not needed")
            return

        # ---- 1. is it already up? ------------------------------------- #
        _set("checking", 4, "Looking for the AI engine")
        already = _get("/api/tags", timeout=2) is not None

        if already:
            _set("starting", 30, "AI engine already running")
            # If it is one WE started and a previous run was force-quit before
            # it could clean up, adopt it so this session shuts it down.
            if _adopt_orphan():
                with _lock:
                    BOOT["started_ollama"] = True
        else:
            binary = _ollama_binary()
            if not binary:
                with _lock:
                    BOOT.update(stage="choose", reason="no_ollama", error=None,
                                message=(
                        "To write on this computer, Shortsmith needs Ollama, a free "
                        "app from ollama.com/download, and one writer download. Or "
                        "write online with your own key, which is much faster on "
                        "most laptops."))
                return
            _set("starting", 12, "Starting the AI engine")
            kw = {"creationflags": CREATE_NO_WINDOW} if os.name == "nt" else {}
            proc = subprocess.Popen([binary, "serve"],
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, **kw)
            _proc.append(proc)
            with _lock:
                BOOT["started_ollama"] = True
            try:
                _OLLAMA_PID.write_text(str(proc.pid))
            except Exception:  # noqa: BLE001
                pass

            # ---- 2. wait for the API ---------------------------------- #
            deadline = time.time() + 60
            while time.time() < deadline:
                if _get("/api/tags", timeout=2) is not None:
                    break
                _set("starting", min(28, 12 + (time.time() - t0) * 2),
                     "Starting the AI engine")
                time.sleep(0.7)
            else:
                with _lock:
                    BOOT.update(stage="failed", message="AI engine did not start",
                                error="Ollama did not respond within a minute.")
                return

        # ---- 3. which model, and is it installed? --------------------- #
        _set("model", 38, "Checking the writer model")
        from .llm import select_model
        info = select_model(False)
        model = info.get("model") or ""
        with _lock:
            BOOT["model"] = model
        tags = _get("/api/tags") or {}
        have = [m.get("name", "") for m in tags.get("models", [])]
        if not have:
            with _lock:
                BOOT.update(stage="choose", reason="no_model", error=None,
                            message=("Ollama is installed, but there is no writer on "
                                     "this computer yet. Download one in Settings, or "
                                     "write online with your own key."))
            return

        # ---- 4. load it into memory ----------------------------------- #
        est = _warm_estimate()
        _set("warming", 45, f"Loading {model}")
        warm_start = time.time()
        done = threading.Event()

        def _progress():
            # No load percentage exists, so drive the bar from how long this
            # took last time and hold at 99 until the model actually answers.
            while not done.wait(0.4):
                frac = min(0.99, (time.time() - warm_start) / max(est, 1.0))
                _set("warming", 45 + frac * 54, f"Loading {model}")

        threading.Thread(target=_progress, daemon=True).start()
        try:
            _warm_model(model)
        except Exception as exc:  # noqa: BLE001
            done.set()
            log("warn", f"model warm-up failed: {exc}")
            # Not fatal: the first render will simply load it instead.
            with _lock:
                BOOT.update(stage="ready", percent=100.0, ready=True,
                            message="Ready (model loads on first video)",
                            elapsed=round(time.time() - t0, 1))
            return
        done.set()
        _record_warm(time.time() - warm_start)

        with _lock:
            BOOT.update(stage="ready", percent=100.0, ready=True,
                        message="Ready", elapsed=round(time.time() - t0, 1))
        log("info", f"startup complete in {time.time() - t0:.1f}s ({model} loaded)")
    except Exception as exc:  # noqa: BLE001
        log("warn", f"startup failed: {exc}")
        with _lock:
            BOOT.update(stage="failed", error=str(exc), message="Startup failed")


def start() -> None:
    """Kick off startup in the background. Safe to call more than once."""
    with _lock:          # Try again and the look-again below can meet here
        if BOOT.get("stage") not in ("idle", "failed", "choose"):
            return
        BOOT.update(stage="checking", percent=0.0, ready=False, error=None,
                    reason=None, online=False)
    threading.Thread(target=_run, daemon=True).start()


# While startup waits for a writer, it looks again now and then, so one
# downloaded in the Ollama app (or anywhere else) moves it on without anyone
# pressing Try again. The window asks for this state every few seconds.
_LOOK = {"at": 0.0, "busy": False}


def _look_again() -> None:
    try:
        if ((_get("/api/tags", timeout=2) or {}).get("models")
                and BOOT.get("stage") == "choose" and BOOT.get("reason") == "no_model"):
            log("info", "a writer was installed while the app waited; starting")
            start()
    finally:
        _LOOK["busy"] = False


def restart() -> None:
    """Start again because the writer setting changed.

    A start already under way is left to finish. Switching to online frees
    the local writer from memory -- an 8 GB laptop that just chose online
    writing should not keep the old model loaded for nothing. The online
    path needs no network and no Ollama, so it runs here and is finished
    before the Settings page asks how it went.
    """
    if BOOT.get("stage") in ("checking", "starting", "model", "warming"):
        return
    from . import writer
    online = writer.ready()
    # The model loaded now is freed whenever it will not be the next one:
    # switching to online, or to another model on this computer.
    if (BOOT.get("model") and not BOOT.get("online")
            and (online or writer.local_choice() not in ("", BOOT.get("model")))):
        try:
            from .llm import unload
            unload({"backend": "ollama", "model": BOOT["model"], "base_url": _base_url()})
        except Exception:  # noqa: BLE001
            pass
    with _lock:
        BOOT.update(stage="idle", ready=False)
    if online:
        BOOT.update(stage="checking", percent=0.0, error=None, reason=None, online=False)
        _run()
    else:
        start()


def state() -> dict:
    with _lock:
        s = dict(BOOT)
        look = (s.get("stage") == "choose" and s.get("reason") == "no_model"
                and not _LOOK["busy"] and time.time() - _LOOK["at"] > 5)
        if look:
            _LOOK.update(at=time.time(), busy=True)
    if look:
        threading.Thread(target=_look_again, daemon=True).start()
    s["warm_estimate"] = _warm_estimate()
    return s


def shutdown() -> None:
    """Stop the AI engine, but only if we were the ones who started it."""
    if not BOOT.get("started_ollama"):
        return
    for proc in _proc:
        try:
            if proc.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                   capture_output=True)
                else:
                    proc.terminate()
                log("info", "AI engine stopped")
        except Exception as exc:  # noqa: BLE001
            log("warn", f"could not stop the AI engine: {exc}")
    _proc.clear()
    BOOT["started_ollama"] = False
    try:
        _OLLAMA_PID.unlink()
    except Exception:  # noqa: BLE001
        pass
