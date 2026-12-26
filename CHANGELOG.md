# Changelog

## 2.4.10

**Closing the lid no longer stops a video**
- Closing a laptop's lid while a video was being made could stop it when the
  lid was opened again. To the app, the writer had apparently taken an hour
  over a few hundred words, so the video stopped with "This computer is
  writing too slowly". The same pause looked like a stuck encode at step 4,
  which was then started again from the beginning. Shortsmith now leaves out
  the time the computer was asleep, so the video simply carries on.
- On a laptop, the In progress page now says to keep the lid open until the
  video is finished. The screen going dark is fine.
- After the computer has been asleep partway through, the In progress page
  says for how long, so a paused video doesn't look like a slow one.

**The suggested writer follows your computer's real speed**
- The suggestion used to be the biggest writer that fits in memory. Now it is
  the best writer that still writes a story in good time on your computer.
  Settings shows, for every writer, about how long it takes to write one
  video on this computer, and says in a sentence why one is suggested.
- Those times are worked out from your computer's memory, processor and
  graphics at first. Then they are measured: every time the writer works,
  Shortsmith notes how fast it really went. After a video or two the times
  are your computer's own, and the suggestion moves with them: a computer
  faster than it looked is offered a better writer, and one slower than it
  looked (say, with a game running) a quicker one.
- Laptops are slower on battery, so the speed plugged in and on battery are
  kept apart. On battery, Settings says it can take longer.
- If you have downloaded several writers and not picked one, Shortsmith uses
  the best of them for your computer's speed, judged the same way.
- The tiniest writer is only suggested when nothing bigger fits. It is quick,
  but it often can't finish a story.
- On Intel Macs the writer runs on the processor alone, whatever graphics
  card is fitted, but the graphics card's memory was counted as room for it.
  One Intel Mac was offered the biggest writer, a 19 GB download, which never
  finished loading. That no longer happens.

**One bad reply no longer loses the whole story**
- Small writers now and then garble a reply. When that happened partway
  through, the story stopped there, and the half-written story was polished
  for another twenty minutes before being thrown away. Now that part of the
  story is simply asked for again, a little at a time, and the story is
  finished.
- If a writer really can't finish a story, Shortsmith says so straight away,
  in plain words, instead of after the polishing.

**The first screen moves on by itself**
- If you download a writer in the Ollama app while Shortsmith is asking how
  to write your stories, it now notices within a few seconds and carries on.
  Before, it waited for you to press Try again.

**Tested on real Macs**
- Every release is now also tried on GitHub's Macs, Apple Silicon and Intel:
  one real video from start to finish, with the same download you get, and
  with the lid closed for five minutes partway through. The Intel problem
  and the lost story above were found this way.

## 2.4.9

**More places that could hang or fail, found and fixed**
- On Windows, a video could fail at any step with "Access is denied" if the
  app happened to be reading its progress at that same instant, and for that
  instant the app could believe nothing was being made. Both now wait a
  moment and try again. This also helps when the Shortsmith folder is kept
  in OneDrive.
- A writer download whose connection dropped (the Wi-Fi changing, the laptop
  going to sleep) could sit at the same percentage forever, and no other
  download could start until Shortsmith was restarted. It now stops after a
  few minutes without progress and says so, and pressing Download again
  carries on from where it stopped.
- Downloading a writer in the app now goes to the right place when Ollama is
  set up at a different address.
- Putting the video together (step 4) shows how far it has got, and is no
  longer cut off after twenty minutes on a slow computer. If it is on course
  to take more than half an hour, it switches to a quicker setting and keeps
  the captions. Before, a slow computer could end up with a second slow try
  and a video without captions.
- The voice step shows which scene it is recording.
- On a computer short of memory, the app no longer waits up to ten minutes
  for the writer to load before you can use it. After three minutes it
  opens, and the writer finishes loading when you make a video.

## 2.4.8

**Slow computers: always moving, never stuck for hours**
- On a slower computer, step 1 (writing the story) could sit for hours with
  nothing changing on screen. The writer was asked for each part of the story
  and then waited on in silence for up to ten minutes, and a story asks it
  dozens of times.
- Now you can watch it work. Under the current step, a line shows what the
  writer is doing this moment: loading into memory, reading its
  instructions, or writing, with how many words so far and how fast.
- If the writer stops partway, it is asked once more. If it stops again,
  never starts, or writes far too slowly to ever finish, the video is
  stopped within minutes and the screen says why and what to do: close other
  apps, choose a smaller writer, or write online with your own key.
- When your computer writes slowly, a note says so, with roughly how long
  the rest of the story will take. On those computers the extra polishing
  rounds are cut short, and story writing never spends more than about half
  an hour on polishing.
- Starting the app no longer loads the writer into memory twice.

## 2.4.7

**Downloading again replaces an old copy**
- If your copy will not update -- it is too old, or stuck on a screen that
  covers the Updates button -- download Shortsmith again from the page and
  open the new one. Shortly after it opens, it looks for an older copy on
  this computer. When it finds one, it asks once, then moves your videos,
  your gameplay footage and its memory of past stories into the new copy,
  and deletes the old one.
- It only ever touches an older copy of Shortsmith. A newer copy, a folder
  that merely looks similar, a copy that is open right now, or anything
  inside a developer's working folder is left alone, and it never deletes
  anything before your things have been moved.
- The Updates page lists any older copies it finds, with a button to
  replace each one and a button to look again.

## 2.4.6

**Choose, add and remove writer models in Settings**
- You can now choose which model writes. Every model you have downloaded has
  a Use this button, and the one in use is marked. Shortsmith used to decide
  for you from free memory alone -- and on some copies a leftover setting
  pinned one model no matter what you downloaded or picked.
- Every downloaded model can be deleted from Settings, which says how much
  space it frees.
- Models that are not in Shortsmith's list -- downloaded by name, or with
  Ollama itself -- appear under Also on this computer, and can be used or
  deleted the same way.
- You can download any model from Ollama's library by typing its name.
- The sidebar says which model is writing.

**A video that stopped is not shown as still being made**
- If a video stopped partway -- Shortsmith was closed, or the computer
  restarted -- the progress screen went on showing the step it stopped at,
  for hours or days, and Make stayed blocked behind it. Shortsmith now checks
  that the video is really still being made. If it is not, it says where it
  stopped and why, and you can start another straight away.

**Deleted videos stay deleted**
- When a story could not be written, Shortsmith used to make a video from
  its one built-in sample story instead -- the same story every time, so the
  same video kept coming back after you deleted it. A video is now only ever
  made from a real story: if the writer fails, it stops and says why.
- Delete no longer says "Deleted" unless the video's entry is really gone.
  When Windows refuses, it says whether the file is open in another program
  or access was denied, which need different fixes. Every delete is now
  recorded in the app's log.

## 2.4.5

**Updates you can see**
- The Updates page now says when Shortsmith last checked with GitHub and
  whether GitHub answered, so "you have the latest version" can no longer
  hide a check that never got through. When a check fails, the page says why
  and the Updates button in the sidebar turns red.
- Shortsmith tells you how the check went each time it opens, and each time
  you press Check again: up to date, an update is ready, or it could not
  check.
- Installing an update now reads every file back and compares it with the
  release before calling it installed, and says how many files it replaced.
  If anything goes wrong partway -- a file in use, a full disk -- every file
  is put back as it was, and it tells you nothing was changed.
- One kind of failed check used to end in "could not tell whether this copy
  is current", with the reason thrown away. It now says what went wrong.

## 2.4.4

**Write online, with your own key**
- If your laptop is slow at writing, Shortsmith can now have just the story
  written by an online AI, with your own key. Any company works: Groq, Google
  Gemini, OpenRouter, OpenAI, Mistral, DeepSeek, or any other service that
  offers "OpenAI-compatible" access. Groq and Google Gemini give free keys,
  and Settings links to where each company makes them.
- Only the writing goes online: your idea, the plan and the script. The
  voice, the captions, the video and your gameplay footage are still all made
  on your computer, and the sidebar always says which way it is writing.
- Your key is kept on your computer only, outside the Shortsmith folder, so
  sharing the folder never shares the key. On Windows it is also locked to
  your account. Shortsmith checks that the key works before saving it, and
  never shows it again afterwards.
- If a free allowance runs out partway through, Shortsmith waits when the
  wait is short. When it is not, it stops and says so, instead of making a
  video from its built-in sample story.

**Nothing is forced on a new copy**
- Shortsmith no longer insists on Ollama and a writer download before it
  will open. The first time, it asks how you want stories written: on this
  computer, or online with your own key. Either can be changed in Settings.

**Faster, without changing what the story says**
- Your computer no longer falls asleep in the middle of making a video. It
  used to, and the video simply stopped until you came back -- which looked
  like a video that took two hours.
- A finished story is never thrown away. Smaller writer models often hand
  back fewer scenes than they were asked for; Shortsmith used to discover
  that at the very end, discard the whole story and use a built-in sample
  instead. It now asks again for just the missing part, straight away.
- The writer is given the exact outline to fill in, so it cannot come back
  short in the first place.
- On computers with 16 GB of memory or less, the writer is put away before
  the voice and the video are made, instead of sitting in memory through the
  part where everything else needs the room.
- Background footage is cut at the size of the finished video. It was being
  recompressed at its full size first -- for 4K footage, four times the work.
- The story plan no longer describes pictures for every beat when your own
  gameplay footage is what goes on screen.

## 2.4.3

**Deleting**
- Deleting a video you had open did not delete it. It removed the video's
  entry and its thumbnail, failed on the video itself, and said nothing -- so
  the video vanished from Shortsmith and stayed on your disk at full size,
  where nothing could show it or remove it. It deletes the video now, whether
  or not it is playing.
- If you have deleted videos before, some may still be there. The Library now
  tells you how many leftover files there are and how much room they take,
  with a button to remove them.
- Approving a video while it was playing could split it in two: the Library
  got an entry with nothing to play, and the video stayed behind in the review
  folder. Fixed the same way.
- When a video really cannot be deleted -- it is open in another program, or
  being uploaded -- Shortsmith says so and leaves it whole, instead of telling
  you it was deleted.
- Deleting one video now tells you it worked. It used to say nothing either
  way.

**Confirming**
- Every "are you sure?" is now Shortsmith's own. They used to be a grey box
  titled "127.0.0.1:8765 says" with an OK button, which looked like an error
  and did not say what OK would do. The new ones name the video, say what will
  happen, and put the action on the button. The safe answer is the one already
  selected, so pressing Enter by accident keeps your video.

**Also**
- Settings showed how much disk space you had weeks ago, not now. It checked
  once, remembered the answer, and went on using it to decide which writer
  models would fit. Free disk and free memory are now read fresh every time.
- "Show in folder" highlights the video, instead of opening the folder and
  leaving you to find it.
- The Backgrounds count in the sidebar said 0 until you opened that tab.
- Release notes under Updates use the width of the window, instead of
  stopping every line two-thirds of the way across.

## 2.4.2

- The screen that says Shortsmith could not start was a dead end. It told you
  to open Settings, or to install something and come back, and then gave you
  no way to do either: it covered the whole window, and the only thing on it
  you could click was Snake. It has two buttons now. **Open Settings** takes
  you to the list of writer models -- the one that checks your memory and disk
  before it offers you anything. **Try again** starts Shortsmith without
  closing and reopening it.
- When a writer model finishes downloading, Shortsmith starts by itself. If it
  had stopped because there was no model, you no longer have to work out what
  to press next.

## 2.4.1

- Shortsmith said an update was waiting the moment you installed it. The 2.4.0
  download carried the version number of the release before it, so the app
  compared itself against the newest release, found something newer, and told
  you so -- about the copy you had just downloaded. It will not do that again.
- The Mac steps now use the words that are actually on your screen. macOS says
  "Apple could not verify ... is free of malware", and the way through is a
  button called Open Anyway in the **Security** section of Privacy & Security,
  just above FileVault. The page said to scroll to the bottom, which takes you
  straight past it.
- The Mac download is a button again, the same as every other system. The
  Terminal line is still there underneath for anyone who would rather skip the
  approval, but you are no longer asked to paste anything to install this.

## 2.4.0

**Mac**
- Shortsmith works on a Mac now. It did not before: it would install, open,
  let you download a writer model several gigabytes large, and then fail when
  you pressed Make, because the part that actually assembles the video was
  missing and the only advice it could offer was to go and install a developer
  tool first. That part now comes inside the download, on every system.
- One line installs it, and no warning appears. macOS blocks software that has
  not been signed by a developer who pays Apple, and the block is set off by a
  marker your browser attaches to anything it downloads. The command on the
  download page fetches the same file without that marker, so there is nothing
  to approve and nothing to undo afterwards.
- If you do use the download button instead, the instructions now come in the
  right order: the one step that prevents the warning comes before you open
  Shortsmith, rather than after it has already been refused. They also say,
  in capitals, not to press the highlighted button in that dialog — it is
  "Move to Trash", and it deletes Shortsmith.
- Older Intel Macs have their own download. They were being offered one built
  for newer Macs, which cannot run on them at all: 109 MB, then an error.

**Everywhere**
- Nothing extra is fetched before your first video. What was previously a
  separate download during setup now ships inside Shortsmith.
- Updates come from published releases only. An update could previously pick
  up whatever had been changed since the release was published, including
  half-finished work. Now it delivers the release and nothing else, and if it
  cannot confirm which release that is, it does nothing rather than guess.
- Linux has its own launcher and its own instructions. It was being given the
  Mac ones, which talked about Apple and about a file that does not exist on
  Linux.

**Safety**
- Shortsmith checks everything it downloads against a known fingerprint before
  using it, and stops if anything does not match. Previously some downloads
  were trusted because they arrived over a secure connection, which proves who
  sent a file but not what is in it.
- The Windows version carried a copy of Python whose certificate had been
  withdrawn after it was reported as possibly used to sign malicious software.
  Windows may refuse to run it. Replaced.
- The key your browser uses to talk to Shortsmith no longer appears in any
  address. It used to travel in the links behind previews, which meant it was
  written into your browser history and could be copied along with a link.
- A web page in another tab can no longer reach Shortsmith, put it in a hidden
  frame, or borrow a click from it.

## 2.3.0

**New**
- Everything a render needs is fetched in one step. Picking a writer model now
  also brings the video encoder, the narration voice and the caption timer, behind a single
  progress bar that ends with "everything is ready". They used to arrive
  separately, the first time a render happened to reach their stage, so a first
  video stalled twice for downloads nobody had mentioned — and those two
  bypassed the mobile-data warning entirely, because it only counted the one
  you picked. The warning now quotes the real total.
- One download, nothing to install. Shortsmith now ships with its own copy of
  Python and every library it needs, so the five-step setup — install Python,
  remember to tick Add to PATH, run a setup script — is gone. Unzip it,
  double-click it. Ollama is still a separate install, because it is a separate
  program that installs itself properly and may already be there.
- A download page that picks the file for the computer you are on, with the
  others one click away underneath in case it guesses wrong.
- Updates only fetch what changed. A release carries a manifest of every
  shipped file and its checksum; the app hashes what it has and downloads the
  difference — usually kilobytes instead of a whole fresh copy over the old
  one. Every file is verified against its published checksum before it is kept,
  the download is staged so a failure halfway cannot leave a half-updated
  install, and nothing you own is in a manifest to begin with. This works for
  every install now, not only ones cloned with git.
- The macOS download opens in a real window, not a browser tab. The pinned
  dependency list had been resolved on a Windows machine, which recorded only
  the Windows half of what the window library needs and left out the six
  packages macOS requires. Nothing would have crashed — Shortsmith falls back
  to your normal browser whenever a window cannot be drawn — so a Mac download
  would have looked like it worked while silently never giving anyone the app.
  The list is now resolved for every platform at once, and the build refuses to
  publish a bundle whose window cannot open. Linux stays on the browser by
  choice: its window toolkits would have to be compiled against the build
  machine's system libraries, which are not guaranteed to exist on yours.
- Bundles for macOS and Linux are built by GitHub, on GitHub's own Macs and
  Linux machines. A bundle carries compiled libraries, so it can only be
  assembled on the system it is for — which previously meant Windows was the
  only download that existed, and the page's macOS button was a 404. Publishing
  a release now builds all three and attaches them, and the download page picks
  them up by itself because it asks GitHub which assets exist.
- `scripts/release.py` cuts a release in one command, in the order that
  matters: checks, version, changelog, manifest, push, build, publish. The
  manifest has to be regenerated after the last edit and before the push, and
  getting that wrong fails quietly for everyone.
- Shortsmith notices how you are online. On Wi-Fi or a cable, model downloads
  start straight away. On mobile data, a phone hotspot, while roaming, or near
  a data cap, it says which it is and how big the download is, and waits for
  you to say yes. It asks the operating system about the link — never about
  what travels over it.
- Settings shows the connection next to your hardware, and Re-scan now
  re-checks hardware, free space and connection together.

## 2.2.0

**New**
- A Backgrounds section. The gameplay clips behind every video were always just
  a folder the README told you about: nothing showed what was in it, and an
  empty one changed how videos looked without saying why. Now you can see every
  clip with a frame from it, its length and its size, drag new ones in or click
  to choose, and remove the ones you are done with. Uploads stream straight to
  disk, so a 2 GB clip copies with a progress bar instead of being held in
  memory, and a file that is not really a video is refused rather than stored.

**Security**

This release is mostly one thing: closing the gap between what the app said
about itself and what it did. It said nothing leaves this computer, and three
different paths could still send your work elsewhere. It said localhost was
enough, and any website you visited could drive it.

- Uploads write to a randomly named scratch file created with O_EXCL, and a
  short upload is refused rather than kept. The old scratch name was entirely
  predictable — `<name>.mp4.part` — so a symlink planted there in advance was
  followed, and the upload's bytes landed wherever it pointed. A transfer that
  ends early now fails instead of leaving a truncated video that would surface
  much later as a render ending mid-sentence.
- A stalled upload no longer holds a connection slot for half an hour. The
  timeout was per-read, not per-transfer, so a client that promised two
  gigabytes and went quiet kept a thread until it expired.
- At capacity the server answers 503 instead of dropping the connection, a
  token containing non-ASCII gives 403 instead of raising, `"ids": 42` gives
  400 instead of raising, an Origin on the wrong scheme or port is refused even
  with a valid token, and `bytes=-3` returns the last three bytes rather than
  the first four.
- The local server now refuses anything that is not the app's own page. It
  checks the request came to a loopback address, that any Origin is ours, and
  that it carries a per-run token only the page we served knows. Before this, a
  site you happened to be visiting could reach http://127.0.0.1 from your
  browser and drive the whole app behind your back — including deleting every
  video in the Library. A foreign hostname pointed at 127.0.0.1 could read your
  data back as well.
- Shortsmith no longer sends anything anywhere. Gone: an online image generator
  that was ON by default and received every scene description whenever the
  backgrounds folder was empty; a Gemini fallback that sent the brief and every
  draft to Google whenever Ollama happened to be down and an API key was
  present; hosted ElevenLabs and TikTok voices that uploaded the entire script;
  a YouTube upload path, including the environment variable that made it
  publish PUBLICLY; and a Discord webhook carrying stage events. The only
  traffic left is Ollama on this machine, the update check, and the one-time
  voice-model download.
- The Discord bot, its language agent and the login-autostart installer are
  removed. Nothing in the app reached them, and between them they were a hidden
  startup entry, an outbound connection, and the only reason a live bot token
  needed to exist.
- Every identifier that becomes a filename is validated before it is joined,
  and every resulting path is checked to still be inside the folder it was
  meant for. A percent-encoded slash used to survive the route's own split and
  turn back into a separator afterwards, which let a request read records
  outside the output folder and let a gate decision write a file outside its
  own directory.
- Cancelling a render checks the process is still the render before killing it.
  A crashed render leaves its pid file behind, the operating system hands that
  number to something else soon enough, and the old code would have terminated
  whatever inherited it — with its children, on Windows.
- Only one render can start at a time, decided under a lock. The check and the
  launch were two steps with seconds between them, so two clicks could put two
  renders on the GPU.
- The queue has a ceiling of 20. "At most ten per click" still let ten clicks
  stack a hundred renders.
- Requests must carry a JSON object. Malformed JSON used to run the route with
  empty arguments, and a JSON array raised a 500 instead of being refused.
- Connections get a read timeout and the server a ceiling on how many it holds
  at once, so a socket that opens and says nothing no longer keeps a thread for
  as long as it likes. Oversized bodies are refused with 413, unsatisfiable
  ranges with 416.
- Metadata sent to the app is checked against the shape a record is allowed to
  have, instead of being stored as it arrives.
- Video ids are escaped for JavaScript as well as for HTML before they reach a
  click handler. They are filenames, and a record copied from another machine
  can carry a quote or a backslash the HTML escaper never touched.
- The update button checks WHICH repository it is about to pull from, and
  reports whether the commit it moved to was signed. A git config pointed
  somewhere else was the one way that button could have installed code from a
  repository you never chose.
- Dependencies are pinned to exact versions with a hash-pinned lockfile
  covering the whole tree — 57 packages, every one checked against the advisory
  database. Install with `pip install --require-hashes -r
  requirements-lock.txt`.
- Kokoro's voice weights are checked against a pinned SHA-256 before they are
  loaded, and land on a temporary file until they pass.
- On Windows the listening socket no longer sets SO_REUSEADDR, which there lets
  a second process bind the same port.
- The app says so, once, when the ffmpeg it found lives in a folder your own
  account can write to.
- Model downloads only accept tags from the app's own menu.
- The changelog is escaped before it is put on the page, instead of after.
- `.env.example` no longer asks for credentials belonging to removed features.

**Fixed**
- Nothing could render on a machine without ffmpeg, and the bundle never had
  one. It cuts the clips, assembles the video, reads durations and makes the
  thumbnail — so a clean computer got all the way through picking a model, nine
  gigabytes of downloads and several minutes of writing before failing with
  "FFmpeg not found on PATH". It is now fetched during setup like everything
  else, into the app's own folder, needing no administrator rights and touching
  nothing outside it. A machine that already has ffmpeg keeps using its own.
- The hardware scan is cached per machine now. The cache carried no record of
  which computer wrote it, so an install folder shared between systems handed
  one of them the other's hardware — and every model recommendation after that
  was for the wrong computer.
- The download page only offers builds that exist. It listed Windows, macOS and
  Linux unconditionally while only Windows had ever been built, so a Mac got a
  404 from the main button and a phone got two dead links. It now asks GitHub
  what is actually attached, says plainly when a platform has no build yet, and
  tells a phone that Shortsmith needs a computer.
- Updates could never have worked. Git was converting line endings on checkout,
  so the manifest recorded hashes of CRLF files while the updater downloaded
  the LF versions GitHub serves — every text file failed its checksum. A
  `.gitattributes` now pins line endings so the working copy, the repository
  and what GitHub serves are the same bytes.
- Approved videos carried a duplicate. Every one had a second, compressed
  `.preview.mp4` beside it — built to fit Discord's 10 MB upload cap by a
  feature since removed, and never cleaned up. A finished video is four files:
  the mp4, its thumbnail, its record and its report. Anything else sharing the
  name is swept at startup.
- Cancelling a queued job crashed on a malformed id, returning a 500 instead of
  a refusal.
- Update checking told you an update was waiting when there was not. A ZIP
  install was never compared against anything, so it was told to download the
  latest forever — including right after doing so. A git copy was compared only
  against the last ten commits, so one commit of your own made it claim an
  update existed permanently. It now compares published version numbers, knows
  the difference between behind, current and ahead, and reads the version from
  disk so an installed update registers immediately.
- A window left open while the app restarts says so and offers to reload,
  instead of silently failing every request forever.
- A status update with an unusual lane name could raise and take a whole render
  down on Windows.

## 2.1.0

**New**
- Guided mode now actually stops. The pipeline pauses between writing and
  rendering, shows you the whole script with its length and shape, and waits.
  Render it, send it back with a note, or throw it away — before the fifteen
  minutes of voice and video are spent on it.
- Full auto checks its own work: it measures the finished file (plays, length,
  audio that is not silence, captions, every scene present, no visible
  fallback) and files what passes in the Library. Anything that fails lands in
  Review with the reasons on the card.
- Several versions of one idea. Ask for two or three and each gets a different
  angle on the same brief — a different hook, shape and script — rendered one
  after another, with the queue visible and cancellable while it works.
- Posting metadata written from the finished video: five title options, a real
  description, hashtags, keywords and a caption, generated from that video's
  own script and stored on that video's record. Copy any field, pick a title,
  or have it written again.
- Carry on from where it stopped. A render that crashes keeps its checkpoint,
  so the app offers to resume it — the written script and the recorded
  narration are reused instead of being paid for twice.
- Explainers get fact-checked. Claims are pulled out of the finished script and
  put to the model one at a time, twice, and only where both passes agree that
  something is wrong is the line corrected. Anything it could not settle is
  shown to you rather than quietly changed. Simplifications are left alone, and
  a myth the script is about to debunk is not treated as a claim.
- The Library is a grid of files now. Click to select, double-click to open
  details, ⋮ for the rest. Shift and Ctrl select ranges, Delete and Enter do
  what you expect, and deleting always asks first.

**Changed**
- Express says what it does: no stop for the script, and the finished video
  still waits for you in Review.
- Video playback moved into the details drawer, so the list refreshing can
  never interrupt something you are watching.

## 2.0.0

**New**
- A real app with its own window and icon — no terminal, no Discord setup.
- Startup brings the AI engine up with the app and shuts it down after, so
  nothing sits in memory all day. Real progress while it loads (and a game).
- Ask for any length — "45 seconds" — and the story is written, measured
  against the real narration, and revised until it fits.
- Explainer mode: factual subjects are explained rather than turned into a
  story about someone discovering them.
- Voice preview before committing to a render.
- Review videos in the app, select several, approve or delete in one go.
- Library of everything you kept.
- Settings shows what your computer can run and downloads only the model
  you choose.

**Changed**
- Stories plan their own structure instead of following one fixed arc.
- Captions take their words from the script, so they are always spelled right.
- Narration only — no background music or placeholder tones.
- Working files are deleted after each video (~300 MB a time).
- Tuning adapts to your machine; smaller models get shorter writing batches
  and more revision passes.
- Real-life drama is the default; fantasy only if you ask.

**Removed**
- Night/day lanes and the daily schedule.
- Odysseus, Wan2GP, cloud video and stock-footage providers.
