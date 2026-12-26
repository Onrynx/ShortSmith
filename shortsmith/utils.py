"""Shared utilities for Shortsmith.

Deliberately stdlib-only (plus lazy Pillow/numpy inside functions). Importing this
module must never fail, so anything heavy is imported lazily where it is used.
All HTTP goes through urllib so the pipeline needs no `requests` dependency.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional
import urllib.request
import urllib.parse
import urllib.error


# --------------------------------------------------------------------------- #
# Console encoding — Windows consoles default to cp1252 which can't encode the
# severity emoji (🔴🟡🟢) or ✅; force UTF-8 with replacement so logs never crash
# and never silently vanish. Runs once at import.
# --------------------------------------------------------------------------- #
def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


_configure_stdio()


# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
OUTPUT_DIR = ROOT / "output"
MODELS_DIR = ROOT / "models"
ASSETS_DIR = ROOT / "assets"
STATE_DIR = ROOT / ".shortsmith_state"
STATUS_DIR = STATE_DIR / "status"

for _d in (OUTPUT_DIR, MODELS_DIR, ASSETS_DIR, STATE_DIR, STATUS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
# Tiny .env loader (so python-dotenv is optional)
# --------------------------------------------------------------------------- #
_ENV_LOADED = False


def load_env(path: Optional[Path] = None) -> None:
    """Load KEY=VALUE lines from .env into os.environ (does not overwrite)."""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    path = path or (ROOT / ".env")
    try:
        if not path.exists():
            return
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception as exc:  # never let env parsing kill a run
        log("warn", f"could not parse .env: {exc}")


def env(key: str, default: Optional[str] = None) -> Optional[str]:
    load_env()
    val = os.environ.get(key, default)
    if val is not None and isinstance(val, str) and val.strip() == "":
        return default
    return val


def env_bool(key: str, default: bool = False) -> bool:
    val = env(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# --------------------------------------------------------------------------- #
# Logging (severity aware, matches the notify() vocabulary)
# --------------------------------------------------------------------------- #
_SEV = {"info": "•", "ok": "🟢", "warn": "🟡", "error": "🔴", "debug": "·"}


def log(level: str, msg: str) -> None:
    stamp = datetime.now().strftime("%H:%M:%S")
    icon = _SEV.get(level, "•")
    stream = sys.stderr if level in ("error", "warn") else sys.stdout
    try:
        print(f"[{stamp}] {icon} {msg}", file=stream, flush=True)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# JSON helpers (atomic writes)
# --------------------------------------------------------------------------- #
# On Windows a file cannot be replaced while another program has it open, and
# cannot be opened while it is being replaced. The app reads the render's
# status file about once a second while the render rewrites it, so now and
# then the two met: the render's write failed with "Access is denied" and took
# the render down with it, or the app's read failed and it briefly believed
# nothing was rendering -- long enough to start a second render on top of the
# first. A sync client such as OneDrive holding a file causes the same. Both
# sides are done within milliseconds, so each waits a moment and tries again.
_BUSY_TRIES = 40
_BUSY_PAUSE = 0.025


def read_json(path: Path | str, default: Any = None) -> Any:
    p = Path(path)
    for attempt in range(_BUSY_TRIES):
        try:
            if not p.exists():
                return default
            return json.loads(p.read_text(encoding="utf-8"))
        except PermissionError as exc:
            if attempt == _BUSY_TRIES - 1:
                log("warn", f"read_json {path}: {exc}")
                return default
            time.sleep(_BUSY_PAUSE)
        except Exception as exc:
            log("warn", f"read_json {path}: {exc}")
            return default
    return default


def write_json(path: Path | str, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # A temporary file of its own for each writer: the render's two threads,
    # or the render and the app, writing the same file at once used to share
    # one, and could swap each other's half-written copies into place.
    import threading
    tmp = p.with_name(f"{p.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    for attempt in range(_BUSY_TRIES):
        try:
            tmp.replace(p)
            return
        except PermissionError:
            if attempt == _BUSY_TRIES - 1:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
            time.sleep(_BUSY_PAUSE)


def append_jsonl(path: Path | str, obj: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def read_jsonl(path: Path | str, limit: Optional[int] = None) -> list:
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    if limit:
        rows = rows[-limit:]
    return rows


# --------------------------------------------------------------------------- #
# Misc helpers
# --------------------------------------------------------------------------- #
def now_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(text: str, maxlen: int = 60) -> str:
    text = re.sub(r"[^\w\s-]", "", (text or "").lower()).strip()
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:maxlen].strip("-") or "untitled"


def ensure_dir(path: Path | str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def word_count(text: str) -> int:
    return len((text or "").split())


def estimate_speech_seconds(text: str, wpm: int = 150) -> float:
    """Estimate spoken duration; floored so silent scenes still hold on screen."""
    words = word_count(text)
    secs = (words / max(wpm, 60)) * 60.0
    return max(2.4, round(secs + 0.4, 2))  # small trailing pad between scenes


# --------------------------------------------------------------------------- #
# Retry helper — the backbone of "retry 3x then fall back"
# --------------------------------------------------------------------------- #
def retry(fn: Callable, tries: int = 3, delay: float = 1.5, label: str = "op"):
    """Call fn() up to `tries` times. Returns fn() or raises the last error."""
    last = None
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 — deliberate broad catch
            last = exc
            log("warn", f"{label} attempt {attempt}/{tries} failed: {exc}")
            if attempt < tries:
                time.sleep(delay * attempt)
    raise last if last else RuntimeError(f"{label} failed")


# --------------------------------------------------------------------------- #
# HTTP via stdlib urllib (no `requests` dependency)
# --------------------------------------------------------------------------- #
def http_get_json(url: str, headers: dict | None = None, timeout: float = 20.0) -> Any:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict, headers: dict | None = None,
                   timeout: float = 120.0) -> Any:
    data = json.dumps(payload).encode("utf-8")
    hdr = {"Content-Type": "application/json"}
    hdr.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
        try:
            return json.loads(body)
        except Exception:
            return body


# --------------------------------------------------------------------------- #
# A clock that stops while the computer sleeps
# --------------------------------------------------------------------------- #
# Every patience limit used to be measured on the wall clock, and the wall
# clock keeps going while a laptop sleeps. Close the lid during step 1, open it
# an hour later, and the writer had apparently managed 300 words in an hour:
# "too slow", and the video stopped. The same hour looked like a stuck encode
# at step 4 and a dead download. The limits now use this clock instead, which
# leaves out the time the computer was asleep or this program was frozen.
#
# A thread looks at the wall clock every second. A look that comes far later
# than a second can only mean nothing here was running in between, so that
# time is set aside. Whoever looks first after waking does the setting aside,
# so a limit checked the moment the computer wakes already leaves it out.
_AWAKE_GAP = 30.0
_awake = {"last": None, "offset": 0.0, "asleep": 0.0, "ticker": False}
_awake_lock = None


def awake_time() -> float:
    """Seconds on a clock that does not move while the computer sleeps."""
    global _awake_lock
    import threading
    if _awake_lock is None:
        _awake_lock = threading.Lock()
    now = time.time()
    with _awake_lock:
        if not _awake["ticker"]:
            _awake["ticker"] = True
            threading.Thread(target=_awake_ticker, daemon=True,
                             name="awake-clock").start()
        last = _awake["last"]
        if last is not None:
            gap = now - last
            if gap > _AWAKE_GAP:            # asleep, or frozen: not working time
                _awake["offset"] += gap - 1.0
                _awake["asleep"] += gap - 1.0
            elif gap < 0:                   # the clock was set back: hold still
                _awake["offset"] += gap
        _awake["last"] = now
        return now - _awake["offset"]


def slept_seconds() -> float:
    """How long this program has been asleep or frozen since it started."""
    awake_time()
    return _awake["asleep"]


def _awake_ticker() -> None:
    while True:
        time.sleep(1.0)
        try:
            awake_time()
        except Exception:  # noqa: BLE001 -- a clock must never take anything down
            pass


PULL_SILENCE = 180      # seconds with no word from Ollama at all
PULL_NO_GAIN = 600      # seconds of messages, but no more of the model arriving


class DownloadStalled(RuntimeError):
    """A model download that stopped moving. Pressing Download again resumes it."""


def ollama_pull(base: str, model: str, on_message: Callable[[dict], None]) -> None:
    """Download a model through Ollama, and give up when it stops moving.

    It used to be waited on with no limit at all. A download whose connection
    dropped -- the Wi-Fi changing, the laptop going to sleep -- sat at the same
    percentage for good, and the app would not start another one until it was
    restarted. Ollama keeps what it already has, so asking again carries on
    from where it stopped.
    """
    silence = float(env("SHORTSMITH_PULL_SILENCE", "") or PULL_SILENCE)
    no_gain = float(env("SHORTSMITH_PULL_NO_GAIN", "") or PULL_NO_GAIN)
    stalled = DownloadStalled(
        "The download stopped moving: check the internet connection, then press "
        "Download again. It carries on from where it stopped.")
    req = urllib.request.Request(
        f"{base}/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
        headers={"Content-Type": "application/json"})
    most: dict = {}
    gained_at = awake_time()
    try:
        with urllib.request.urlopen(req, timeout=silence) as resp:
            for raw in resp:
                if not raw.strip():
                    continue
                try:
                    msg = json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                if msg.get("error"):
                    raise RuntimeError(str(msg["error"]))
                done = msg.get("completed") or 0
                key = msg.get("digest") or msg.get("status") or ""
                if done > most.get(key, 0):
                    most[key] = done
                    gained_at = awake_time()
                if msg.get("total") and awake_time() - gained_at > no_gain:
                    raise stalled
                on_message(msg)
    except TimeoutError:
        raise stalled from None
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise stalled from None
        raise


def sha256_of(path: Path | str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def http_download(url: str, dest: Path | str, headers: dict | None = None,
                  timeout: float = 120.0, expect_sha256: str | None = None,
                  max_bytes: int | None = None,
                  expect_md5: str | None = None) -> Path:
    """Fetch a file, optionally refusing to keep one that is not what we expect.

    Model weights are executed as a computation graph after this returns, so
    "it downloaded" is not the same as "it is the file we meant". TLS proves we
    talked to the right host; it says nothing about the artifact having been
    replaced or re-tagged at that host. The digest does.

    Downloads land on a .part file and are only moved into place once they
    pass, so a failed or tampered fetch cannot leave something loadable behind.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Shortsmith/1.0"})
    try:
        written = 0
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(part, "wb") as out:
            while True:
                block = resp.read(1 << 20)
                if not block:
                    break
                written += len(block)
                if max_bytes and written > max_bytes:
                    raise IOError(f"{url} is larger than the {max_bytes} byte limit")
                out.write(block)
        if written == 0:
            raise IOError(f"downloaded empty file from {url}")
        if expect_sha256:
            got = sha256_of(part)
            if got.lower() != expect_sha256.lower():
                raise IOError(
                    f"checksum mismatch for {url} — expected {expect_sha256}, "
                    f"got {got}. The file was NOT kept.")
        if expect_md5:
            # MD5 only where that is all the publisher offers. It is no longer
            # sound against someone deliberately constructing a collision, so
            # it is never the only thing standing between a download and being
            # run — but it does catch corruption and casual substitution, and
            # it is strictly better than keeping whatever arrives.
            h = hashlib.md5()
            with open(part, "rb") as fh:
                while block := fh.read(1 << 20):
                    h.update(block)
            got = h.hexdigest()
            if got.lower() != expect_md5.lower():
                raise IOError(
                    f"checksum mismatch for {url} — expected MD5 {expect_md5}, "
                    f"got {got}. The file was NOT kept.")
        part.replace(dest)
        return dest
    finally:
        try:
            part.unlink()
        except OSError:
            pass


def host_reachable(url: str, timeout: float = 3.0) -> bool:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True  # server answered (even an error) => reachable
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Audio (WAV) helpers — stdlib wave, no ffprobe needed
# --------------------------------------------------------------------------- #
def wav_duration(path: Path | str) -> float:
    try:
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate() or 24000
            return round(frames / float(rate), 3)
    except Exception:
        return 0.0


def write_silence_wav(path: Path | str, seconds: float, rate: int = 24000,
                      tone_hz: float = 0.0, amplitude: float = 0.0) -> Path:
    """Write a mono 16-bit WAV. If tone_hz>0 writes a faint sine (audible placeholder),
    else near-silence. Used when a real TTS voice is unavailable."""
    import numpy as np  # lazy
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = max(1, int(seconds * rate))
    if tone_hz > 0 and amplitude > 0:
        t = np.arange(n) / rate
        # soft, slowly-tremolo'd tone so placeholder scenes are clearly "spoken-length"
        wave_data = amplitude * np.sin(2 * np.pi * tone_hz * t)
        wave_data *= (0.6 + 0.4 * np.sin(2 * np.pi * 0.6 * t))  # gentle amplitude wobble
        # fade in/out to avoid clicks
        fade = min(int(0.05 * rate), n // 2)
        if fade > 0:
            env = np.ones(n)
            env[:fade] = np.linspace(0, 1, fade)
            env[-fade:] = np.linspace(1, 0, fade)
            wave_data *= env
        samples = (wave_data * 32767).astype("<i2")
    else:
        samples = np.zeros(n, dtype="<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(samples.tobytes())
    return path


# --------------------------------------------------------------------------- #
# FFmpeg
# --------------------------------------------------------------------------- #
# Windows: keep child processes (ffmpeg/ffprobe/python) from flashing console
# windows over whatever you're doing. A render fires dozens of ffmpeg calls, so
# without this the desktop strobes for minutes.
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200


def no_window_kwargs() -> dict:
    """subprocess kwargs that suppress console windows on Windows (no-op elsewhere)."""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW  # hide even if a console appears
    return {"creationflags": CREATE_NO_WINDOW, "startupinfo": si}


_FFMPEG_CACHE: list = []


def _is_real_ffmpeg(path: str) -> bool:
    """Does this binary behave like ffmpeg, or is it a stub wearing the name?"""
    try:
        # Probe with the exact flags every render uses. A stub answered plain
        # "-version" convincingly but choked on -hide_banner, so testing the
        # softer command would have validated the broken binary.
        out = subprocess.run([path, "-hide_banner", "-version"],
                             capture_output=True, text=True, timeout=12,
                             **no_window_kwargs())
        blob = ((out.stdout or "") + (out.stderr or "")).lower()
        return out.returncode == 0 and "ffmpeg version" in blob
    except Exception:  # noqa: BLE001
        return False


def _shipped_ffmpeg() -> str | None:
    """The ffmpeg that comes inside the bundle, or None outside one.

    imageio-ffmpeg publishes a wheel per platform carrying a static ffmpeg, so
    installing it puts a working encoder beside everything else and a fresh
    install can render without fetching anything further.

    macOS is the reason it is here. Windows and Linux both have publishers who
    ship a single-file ffmpeg, which is what ffmpeg_setup fetches. macOS has no
    equivalent, so the Mac build used to raise "install ffmpeg with: brew
    install ffmpeg" -- and it raised it at render time, after the person had
    downloaded a writer model several gigabytes large. This removes that.

    It sits after the copy the app downloaded, and ahead of PATH, because a
    known binary beats whatever a PATH search turns up first; see below for
    what PATH turned up on a real machine.
    """
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        found = get_ffmpeg_exe()
    except Exception:
        return None
    return found if found and Path(found).is_file() else None


def ffmpeg_path() -> str:
    """Find an ffmpeg that actually works.

    `shutil.which` returns the FIRST match on PATH, which is not necessarily a
    real ffmpeg. On a live machine Python's Scripts directory sat ahead of the
    real install and provided an `ffmpeg.EXE` stub that rejects -hide_banner,
    so every single render failed its visuals with "Unrecognized option" while
    a working ffmpeg 8.1.1 sat further down the same PATH. So: take the first
    candidate that answers `-version` like ffmpeg, and remember it.
    """
    if _FFMPEG_CACHE:
        return _FFMPEG_CACHE[0]
    override = (env("FFMPEG_BIN", "") or "").strip()
    # Our own copy comes first when one exists. It is the one the app fetched
    # and verified, so on a machine with nothing installed it is the whole
    # reason rendering works — and on a machine that already had ffmpeg, this
    # folder is simply empty and PATH wins as before.
    own = STATE_DIR / "tools" / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    shipped = _shipped_ffmpeg()
    candidates = (
        ([override] if override else [])
        + ([str(own)] if own.is_file() else [])
        + ([shipped] if shipped else [])
        + _which_all("ffmpeg")
    )
    for cand in candidates:
        if cand and _is_real_ffmpeg(cand):
            if candidates.index(cand) > 0:
                log("info", f"using ffmpeg at {cand} (earlier PATH entries were not ffmpeg)")
            _warn_if_writable(cand)
            _FFMPEG_CACHE.append(cand)
            return cand
    fallback = shutil.which("ffmpeg") or "ffmpeg"
    _FFMPEG_CACHE.append(fallback)
    return fallback


def _warn_if_writable(path: str) -> None:
    """Say so when the chosen binary sits somewhere anyone could replace it.

    We run this executable hundreds of times per video. Resolving it by PATH
    order is normal, but a PATH entry inside the user's own profile is a
    directory any process running as them can drop a file into — and then it
    is our ffmpeg. That is not something to fix silently by refusing to run;
    it is something to say out loud once, so it shows up in the log next to
    whatever went wrong.
    """
    try:
        folder = Path(path).resolve().parent
        home = Path.home().resolve()
        # Our own copies live under the app, which is usually under the home
        # folder — but we put them there on purpose and verified them, so
        # warning would be crying wolf on the binaries we vouch for. One was
        # downloaded and checksummed by ffmpeg_setup; the other arrived inside
        # the bundle as a hash-pinned wheel, and on macOS it is the only one
        # there is. Without this exception every Mac and Windows user would
        # see this warning on every single run.
        vouched = {(STATE_DIR / "tools" / "bin").resolve()}
        shipped = _shipped_ffmpeg()
        if shipped:
            vouched.add(Path(shipped).resolve().parent)
        if folder in vouched:
            return
        if folder == home or home in folder.parents:
            log("warn", f"ffmpeg is being run from {folder}, which is inside your "
                        f"user folder. Set FFMPEG_BIN to pin a specific binary "
                        f"if that is not what you expect.")
    except Exception:  # noqa: BLE001
        pass


def _which_all(name: str) -> list:
    """Every match for `name` on PATH, in order."""
    found, seen = [], set()
    for d in (os.environ.get("PATH") or "").split(os.pathsep):
        if not d:
            continue
        hit = shutil.which(name, path=d)
        if hit and hit.lower() not in seen:
            seen.add(hit.lower())
            found.append(hit)
    return found


def has_ffmpeg() -> bool:
    return _is_real_ffmpeg(ffmpeg_path())


def run_ffmpeg(args: list[str], cwd: Optional[Path | str] = None,
               timeout: float = 900.0) -> tuple[bool, str]:
    """Run ffmpeg with -y -hide_banner. Returns (ok, stderr_tail).

    cwd is important on Windows: running with cwd set to the workdir lets us pass
    *relative* subtitle/asset filenames and dodge the drive-letter colon that the
    ffmpeg `subtitles` filter otherwise mis-parses (C:\\ -> filter option split).
    """
    cmd = [ffmpeg_path(), "-y", "-hide_banner", "-loglevel", "error", *args]
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None,
            capture_output=True, text=True, timeout=timeout,
            **no_window_kwargs(),
        )
        ok = proc.returncode == 0
        tail = (proc.stderr or "").strip()
        if not ok:
            log("warn", f"ffmpeg rc={proc.returncode}: {tail[-500:]}")
        return ok, tail
    except FileNotFoundError:
        return False, "ffmpeg not found on PATH"
    except subprocess.TimeoutExpired:
        return False, "ffmpeg timed out"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


_JUDGE_ENCODE_AFTER = 60.0   # seconds of encoding before its pace is judged


def run_ffmpeg_watched(args: list[str], cwd: Optional[Path | str] = None,
                       seconds: float = 0.0,
                       on_progress: Optional[Callable[[float], None]] = None,
                       stall: float = 300.0, cap: float = 7200.0,
                       max_seconds: float = 0.0) -> tuple[bool, str]:
    """run_ffmpeg for a long encode: it says how far it has got, and is stopped
    when it stops moving rather than after a fixed time.

    The final encode used to run under a flat twenty-minute limit with
    nothing on screen moving. On a slow laptop a longer video could be killed
    just short of finishing. `seconds` is the length being made, for the
    percentage. With `max_seconds`, an encode on course to take longer than
    that is stopped after its first minute ("ffmpeg too slow"), so the caller
    can switch to a quicker setting instead of waiting it out.
    """
    import threading
    cmd = [ffmpeg_path(), "-y", "-hide_banner", "-loglevel", "error",
           "-nostats", "-progress", "pipe:1", *args]
    try:
        proc = subprocess.Popen(cmd, cwd=str(cwd) if cwd else None,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                errors="replace", **no_window_kwargs())
    except FileNotFoundError:
        return False, "ffmpeg not found on PATH"
    errors: list[str] = []
    st = {"at": 0.0, "moved": awake_time()}

    def read_errors() -> None:
        for line in proc.stderr:
            errors.append(line)
            del errors[:-200]

    def read_progress() -> None:
        for line in proc.stdout:
            key, _, val = line.strip().partition("=")
            if key not in ("out_time_us", "out_time_ms"):   # both are microseconds
                continue
            try:
                at = int(val) / 1e6
            except ValueError:
                continue
            if at > st["at"]:
                st["at"], st["moved"] = at, awake_time()
                if on_progress and seconds:
                    try:
                        on_progress(min(99.0, at / seconds * 100))
                    except Exception:  # noqa: BLE001 — progress must never stop an encode
                        pass

    readers = [threading.Thread(target=f, daemon=True) for f in (read_errors, read_progress)]
    for t in readers:
        t.start()
    began = awake_time()
    stopped = ""
    while proc.poll() is None:
        time.sleep(0.5)
        now = awake_time()
        took = now - began
        if now - st["moved"] > stall:
            stopped = "ffmpeg stopped making progress"
        elif took > cap:
            stopped = "ffmpeg took too long"
        elif (max_seconds and seconds and took > _JUDGE_ENCODE_AFTER and st["at"] > 0
              and took / (st["at"] / seconds) > max_seconds):
            stopped = "ffmpeg too slow"
        if stopped:
            proc.kill()
            break
    proc.wait()
    for t in readers:
        t.join(timeout=5)
    tail = "".join(errors).strip()
    if stopped:
        log("warn", f"{stopped} after {awake_time() - began:.0f}s: {tail[-300:]}")
        return False, stopped
    if proc.returncode != 0:
        log("warn", f"ffmpeg rc={proc.returncode}: {tail[-500:]}")
    return proc.returncode == 0, tail


def ffprobe_duration(path: Path | str) -> float:
    """Best-effort media duration via ffprobe (falls back to 0)."""
    exe = shutil.which("ffprobe")
    if not exe:
        return 0.0
    try:
        out = subprocess.run(
            [exe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=30, **no_window_kwargs(),
        )
        return float((out.stdout or "0").strip() or 0.0)
    except Exception:
        return 0.0


# --------------------------------------------------------------------------- #
# Status files (how a running render reports progress to the app)
# --------------------------------------------------------------------------- #
_SAFE_LANE = re.compile(r"[^A-Za-z0-9_.-]")


def write_status(lane: str, data: dict) -> None:
    # A lane name becomes a filename. progress() defaults it to "?", which is
    # not a legal character on Windows — writing it raises OSError and takes
    # the whole render down over a status update nobody reads.
    safe = _SAFE_LANE.sub("_", str(lane or "render")) or "render"
    data = {**data, "updated": utcnow_iso()}
    write_json(STATUS_DIR / f"{safe}.json", data)


def read_status(lane: str) -> dict:
    return read_json(STATUS_DIR / f"{lane}.json", {}) or {}
