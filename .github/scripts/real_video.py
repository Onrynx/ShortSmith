"""Make one real video on this Mac, the way a person would, and say how it went.

Runs on GitHub's Macs from .github/workflows/mac-video.yml. It starts the
download that was just built, waits for it, downloads the writer the app
recommends for this Mac, chooses it, presses Make, and watches the progress
screen until a video comes out. Partway through writing it freezes the app,
the writer and Ollama for a few minutes, the way a closed lid does, and the
video still has to finish.

It talks to the app exactly as the app's own page does: the page's token,
the page's requests. Nothing inside the app is reached into or changed.

Pictures, the timings, the app's log and the video go in the report folder.

usage: python real_video.py <built Shortsmith folder> <report folder>
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

APP = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
FREEZE = int(os.environ.get("FREEZE_SECONDS", "300"))
LIMIT_MIN = float(os.environ.get("RENDER_LIMIT_MIN", "240"))
OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()
BASE = TOKEN = ""
NOTES = 0
summary: list[str] = []


def clean(text) -> str:
    return str(text).replace("%", "%25").replace("\r", " ").replace("\n", " ")[:900]


def say(*parts) -> None:
    print(f"[{(time.time() - T0) / 60:5.1f} min]", *parts, flush=True)


def note(title: str, text: str) -> None:
    """Annotations can be read without signing in to GitHub; logs cannot.
    GitHub keeps ten notices a step, so they are kept for what matters."""
    global NOTES
    summary.append(f"**{title}:** {text}")
    if NOTES < 9:
        NOTES += 1
        print(f"::notice title={clean(title)}::{clean(text)}", flush=True)
    else:
        say(f"{title}: {text}")


def finish(ok: bool, why: str = "") -> None:
    if why:
        summary.append(f"**{'Result' if ok else 'Failed'}:** {why}")
        if not ok:
            print(f"::error title=The video was not made::{clean(why)}", flush=True)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write("## A real video on a real Mac\n\n" + "\n\n".join(summary) + "\n")
    (OUT / "summary.md").write_text("\n\n".join(summary) + "\n", encoding="utf-8")
    stop_app()
    sys.exit(0 if ok else 1)


def render_warnings(limit: int = 8) -> str:
    """The render's own warnings, for a failure. Its log is in the report,
    which needs a GitHub sign-in to download; a notice does not."""
    try:
        logs = sorted((APP / ".shortsmith_state" / "runs").glob("*.log"),
                      key=lambda f: f.stat().st_mtime)
        lines = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:  # noqa: BLE001
        return ""
    keep = [ln.strip() for ln in lines
            if "\U0001f7e1" in ln or "\U0001f534" in ln or "Error" in ln]
    return " | ".join(keep[-limit:])


def shot(name: str, read: bool = False) -> str:
    """A picture of the whole screen; read aloud by macOS's own text reader."""
    path = OUT / f"{len(list(OUT.glob('*.png'))) + 1:02d}-{name}.png"
    subprocess.run(["screencapture", "-x", str(path)], timeout=30, check=False)
    if not read or not Path("/tmp/readscreen").exists() or not path.exists():
        return ""
    r = subprocess.run(["/tmp/readscreen", str(path)], capture_output=True, text=True,
                       timeout=60, check=False)
    return (r.stdout or "").strip()


def api(path: str, body: dict | None = None, timeout: float = 30) -> dict:
    headers = {"X-Shortsmith-Token": TOKEN, "Origin": BASE.rstrip("/")}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(BASE.rstrip("/") + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            got = json.loads(e.read() or b"{}")
        except ValueError:
            got = {}
        return {**got, "_status": e.code}
    except (OSError, ValueError) as e:
        return {"_error": str(e)}


# --------------------------------------------------------------------------- #
# The app itself, started the way the launcher starts it
# --------------------------------------------------------------------------- #
applog = open(OUT / "app-log.txt", "w", encoding="utf-8")
app = subprocess.Popen(
    ["/bin/bash", str(APP / "Shortsmith.command")], cwd=str(APP),
    stdout=applog, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
    # The runner has no battery; this says "laptop" so the lid line shows.
    env={**os.environ, "SHORTSMITH_LAPTOP": "1"}, start_new_session=True)


def family() -> list[int]:
    """The app and everything it started: the render, ffmpeg, Ollama."""
    rows = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True,
                          text=True, check=False).stdout.split("\n")
    kids: dict[int, list[int]] = {}
    for row in rows:
        bits = row.split()
        if len(bits) == 2:
            kids.setdefault(int(bits[1]), []).append(int(bits[0]))
    seen, todo = [], [app.pid]
    while todo:
        p = todo.pop()
        seen.append(p)
        todo += kids.get(p, [])
    extra = subprocess.run(["pgrep", "-f", "ollama"], capture_output=True, text=True,
                           check=False).stdout.split()
    mine = {os.getpid(), os.getppid()}
    return sorted((set(seen) | {int(x) for x in extra if x.isdigit()}) - mine)


def stop_app() -> None:
    try:
        os.killpg(app.pid, signal.SIGTERM)
        app.wait(timeout=20)
    except Exception:  # noqa: BLE001
        for p in family():
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass


def wait_for(what: str, test, minutes: float, every: float = 5.0):
    end = time.time() + minutes * 60
    while time.time() < end:
        if app.poll() is not None:
            finish(False, f"the app closed by itself while waiting for {what} "
                          f"(see app-log.txt in the report)")
        got = test()
        if got:
            return got
        time.sleep(every)
    finish(False, f"waited {minutes:.0f} minutes for {what}")


def find_url():
    m = re.search(r"listening on (http://127\.0\.0\.1:\d+/)",
                  (OUT / "app-log.txt").read_text(encoding="utf-8", errors="replace"))
    return m.group(1) if m else None


BASE = wait_for("the app to start", find_url, 5)
say("the app is up at", BASE)
page = urllib.request.urlopen(BASE, timeout=30).read().decode("utf-8", "replace")
m = re.search(r'const TOKEN = "([^"]+)"', page)
if not m:
    finish(False, "the app's page had no session token in it")
TOKEN = m.group(1)
time.sleep(5)
shot("first-screen")

machine = api("/api/machine")
tag = machine.get("recommended")
if not tag:
    finish(False, f"the app did not recommend a writer: {machine}")
note("This Mac", f"{machine.get('summary')} -- the app recommends {tag}. "
                 f"Why: {machine.get('why') or '(no reason given)'}")

# --------------------------------------------------------------------------- #
# The writer download, through the app, as a person presses Download
# --------------------------------------------------------------------------- #
def booted(want: tuple) -> bool:
    b = api("/api/boot")
    if b.get("stage") == "failed":
        finish(False, f"Shortsmith could not start the writer: {b.get('message') or b.get('error')}")
    return b.get("stage") in want


# With nothing downloaded yet, start-up ends at "choose": Ollama is running and
# the app is asking which writer to use.
wait_for("Ollama to start", lambda: booted(("choose", "ready")), 10)
say("start-up says:", api("/api/boot").get("message"))
began = time.time()
r = api("/api/pull", {"model": tag, "confirm": True})
if not r.get("ok", True) or r.get("error"):
    finish(False, f"Download was refused: {r}")
last = [""]


def downloaded():
    s = api("/api/pull")
    label = f"{s.get('label') or s.get('stage')} {s.get('overall') or s.get('percent') or ''}"
    if label != last[0]:
        last[0] = label
        say("download:", label)
    if s.get("status") == "failed":
        finish(False, f"the download failed: {s.get('error')}")
    return s.get("status") == "done"


wait_for("the downloads", downloaded, 90, every=10)
note("Downloads", f"the writer, voice and caption timing took "
                  f"{(time.time() - began) / 60:.1f} minutes")
r = api("/api/model/use", {"model": tag})
if r.get("error"):
    finish(False, f"choosing the writer failed: {r.get('error')}")
time.sleep(5)
wait_for("the writer to be ready", lambda: booted(("ready",)), 20, every=10)
say("the writer is ready:", api("/api/boot").get("message"))

# --------------------------------------------------------------------------- #
# Make, and watch
# --------------------------------------------------------------------------- #
r = api("/api/make", {"mode": "express", "voice": "adam"})
if not r.get("ok"):
    finish(False, f"Make was refused: {r}")
made_at = time.time()
say("Make pressed")
stages: dict[str, float] = {}
frozen = False
stuck_on_choice = False
seen_lid = seen_asleep = ""
speed = ""
last_shot = 0.0
words_before = 0
while True:
    if time.time() - made_at > LIMIT_MIN * 60:
        shot("gave-up", read=False)
        finish(False, f"no video after {LIMIT_MIN:.0f} minutes; last screen: "
                      f"{api('/api/state').get('render')}")
    state = api("/api/state", timeout=60)
    rs = state.get("render") or {}
    phase, stage = rs.get("phase"), rs.get("stage") or ""
    live = rs.get("live") or ""
    if stage and stage not in stages:
        stages[stage] = time.time()
        say(f"step {rs.get('step')} of {rs.get('steps')}: {rs.get('label')}")
        shot(f"step-{rs.get('step')}")
    if live:
        m = re.search(r"about ([\d.]+) a second", live)
        speed = m.group(1) if m else speed
    if rs.get("lid_note"):
        seen_lid = rs["lid_note"]
    if rs.get("asleep_note"):
        seen_asleep = rs["asleep_note"]
    if time.time() - last_shot > 300:
        last_shot = time.time()
        shot("progress")
        say("now:", rs.get("label"), "|", live or rs.get("message", "")[:120])

    m = re.search(r"(\d+) words so far", live)
    if not frozen and stage == "script" and m and int(m.group(1)) >= 20:
        words_before = int(m.group(1))
        text = shot("writing-before-the-lid-closes", read=True)
        note("While writing", text or live)
        # The writer was chosen here, not in the window; the window has to
        # notice by itself and move on, as it does for one downloaded in the
        # Ollama app. Only judged when the screen could be read.
        stuck_on_choice = "write your stories" in (text or "")
        pids = family()
        say(f"closing the lid: freezing {len(pids)} processes for {FREEZE}s")
        for p in pids:
            try:
                os.kill(p, signal.SIGSTOP)
            except OSError:
                pass
        time.sleep(FREEZE)
        for p in pids:
            try:
                os.kill(p, signal.SIGCONT)
            except OSError:
                pass
        frozen = True
        say("lid opened again")
        time.sleep(20)
        after = api("/api/state", timeout=60).get("render") or {}
        if after.get("phase") == "failed":
            shot("after-the-lid-opened")
            warned = render_warnings()
            if warned:
                note("What the app warned about", warned)
            finish(False, f"after the lid opened, the video stopped: {after.get('message')}")
        text = shot("after-the-lid-opened", read=True)
        note("After the lid opened", text or (after.get("live") or after.get("message") or ""))
        continue

    if phase == "awaiting":
        api("/api/gate", {"run_id": rs.get("run_id"), "action": "go"})
    elif phase == "failed":
        shot("failed")
        warned = render_warnings()
        if warned:
            note("What the app warned about", warned)
        finish(False, f"step {rs.get('step')} ({rs.get('label')}): {rs.get('message')}")
    elif phase == "done":
        break
    time.sleep(10)

done_at = time.time()
text = shot("finished", read=True)
order = [s for s in ("script", "voice", "canvas", "cutter", "herald") if s in stages]
times = []
for i, s in enumerate(order):
    end = stages[order[i + 1]] if i + 1 < len(order) else done_at
    times.append(f"{s} {(end - stages[s]) / 60:.1f} min")
note("How long each step took",
     ", ".join(times) + f". Total {(done_at - made_at) / 60:.1f} minutes, including the "
     f"{FREEZE // 60}-minute closed lid. The writer wrote about {speed or '?'} words a second.")
note("The lid", f"froze everything at {words_before} words for {FREEZE // 60} minutes; the "
                f"video carried on. Progress screen said: {seen_asleep or '(no asleep line)'}")
note("Lid reminder", seen_lid or "(the keep-the-lid-open line never showed)")

# What the app measured while it wrote, and what it suggests now. The
# suggestion is meant to follow this computer's real speed, not fixed rules.
after = api("/api/machine")
used = next((o for o in after.get("options") or [] if o.get("tag") == tag), {})
try:
    kept = json.loads((APP / ".shortsmith_state" / "writer_speed.json").read_text(encoding="utf-8"))
except Exception:  # noqa: BLE001
    kept = {}
story = (kept.get("stories") or {}).get(tag) or {}
note("What the app learned",
     f"{tag} wrote {used.get('words_per_second', '?')} words a second here "
     f"({used.get('speed', '?')}). One story meant reading {round(story.get('read') or 0)} "
     f"tokens and writing {round(story.get('written') or 0)}. It now expects about "
     f"{used.get('minutes', '?')} minutes of writing per video, and recommends "
     f"{after.get('recommended')}. Why: {after.get('why') or '(no reason given)'} "
     f"Every writer: " + ", ".join(f"{o.get('tag')} {o.get('minutes')} min ({o.get('speed')})"
                                  for o in after.get("options") or [] if o.get("runnable")))

videos = sorted((p for p in APP.rglob("*.mp4") if "pending" in p.parts),
                key=lambda p: p.stat().st_mtime)
if not videos:
    finish(False, "the app said the video was done, but there is no video file")
video = videos[-1]
shutil.copy2(video, OUT / "the-video.mp4")
problems = []
if not frozen:
    problems.append("the writer never got far enough to close the lid on")
if not seen_asleep:
    problems.append("the progress screen never said the computer had been asleep")
if not seen_lid:
    problems.append("the keep-the-lid-open line never showed")
if stuck_on_choice:
    problems.append("the window stayed on the choose-a-writer screen after a writer was chosen")
if used.get("speed") != "measured" or not story:
    problems.append("the app did not keep how fast the writer was, or what a story took")
if problems:
    finish(False, "a video was made, but " + "; ".join(problems))
finish(True, f"{video.name}, {video.stat().st_size / 1024 ** 2:.1f} MB, made in "
             f"{(done_at - made_at) / 60:.1f} minutes. Screen at the end: {text[:300]}")
