# Features added to this copy

Base: GitHub `joshuanwankwo82-web/floating-agent-python`, commit `44b2f17`
(your cleaned copy, with the **Qt/QML Settings panel** in `settings_panel/`).
Everything below is already applied — no patches or scripts to run.
`git status` / `git diff` shows exactly what changed.

> Note: `settings_panel/` (the Qt package) is the Settings panel Friday
> actually loads — it takes priority over the old tk file `settings_panel.py`.
> All the changes below are made in the Qt package.

## 1. Token Harbor provider
- **Token Harbor** is listed second in the provider presets, right after OpenRouter.
- Its base URL is `https://tokenharbor.ai/v1` and it uses the OpenAI-compatible format.
- Keys starting with `thk_` are recognised as Token Harbor keys automatically.
- Get a key at https://tokenharbor.ai/dashboard/api-keys.
- Files: `provider_autodetect.py`, `dev_tests/test_provider_autodetect.py`

## 2. "Check all" no longer drains tokens or disconnects models
- **Check all:** makes one free model-list request per key instead of a full chat
  call per model. A model the provider lists turns green without spending any
  tokens. Models the list doesn't cover get one capped ping (max 16 tokens),
  spaced out per key.
- **OpenRouter:** remaining credit is read from the free `/key` endpoint.
  - A paid model with no credit left shows red, with the reason.
  - `:free` models stay green.
- **Single-row Check:** a real ping, capped at 16 tokens.
- **Temporary problems:** rate limits (429), outages (5xx) and timeouts no longer
  turn a model red. The status is kept and the reason is shown, so
  "Remove not connected" can't delete working models any more.
- Clicking Check all again while it's running is ignored (the button reads
  "Checking…" and is disabled until the run finishes).
- **Qt panel wiring (new in this copy):** the QML panel's Check all used to fire
  a full check for every row at once and turned every temporary error red.
  `settings_panel/backend.py` now runs Check all through
  `settings_checks.check_many`, and both Check and Check all keep the previous
  status on temporary errors.
- Files: `settings_checks.py`, `settings_panel/backend.py`, `settings_panel/qml/KeysPage.qml`,
  `dev_tests/test_settings_check_cost.py`, `dev_tests/test_settings_panel_qml_check_all.py`

## 3. Profile page redesign
- **Tab order:** Settings opens on **Profile**. The switcher reads
  **[ Profile | Keys & Connect ]**.
- **Header at the top:**
  - A large round photo. Click it to upload one; with no photo it shows your initials.
  - Your name and @handles, updated as you type.
  - A profile-completeness bar.
  - **Upload photo…** and **✕ Remove photo** buttons.
- **Cards:** each section is a rounded card — About you, Links, Emails,
  Connect apps, GitHub authors, Web passwords. Fields sit in two columns.
- **Save profile** is fixed to the bottom of the page, so it's always visible.
- An app "chip" preview under Connect apps, empty-state hints in each list,
  and **Ctrl+S** saves.
- What gets saved is unchanged: same fields, same encrypted store.
- `python -m settings_panel` opens on Profile; `python -m settings_panel keys`
  opens on Keys & Connect.
- Files: `settings_panel/qml/ProfilePage.qml`, `settings_panel/qml/Main.qml`,
  `settings_panel/__init__.py`, `settings_panel/__main__.py`,
  `dev_tests/test_profile_page_layout.py`

## 4. Missing pieces the Qt panel needed (repairs)
Your Qt panel called a few things that weren't in the files, which broke the
Keys & Connect tabs and raised QML errors:
- `settings_store.connection_counts()` / `remove_disconnected_models()` now take
  the open tab's sections, so counts and "Remove not connected" only touch that tab.
- New entries get a check that fits their kind: Embedding → a one-word embedding,
  Audio / Video / Transcription → a free catalog lookup (nothing generated).
- `settings_checks.py` got back the embedding and catalog checks and token
  metering (they were in `settings_checks.py.bak-checkfix` but not in the live file);
  the Check-all fix was re-applied on top.
- Files: `settings_store.py`, `settings_checks.py`

## 5. Chat panel rebuilt in QML (replaces the tk chat)
The Chat panel is now a Qt Quick window, like Settings. Its layout follows the
old tk chat: sidebar, header, transcript, composer and footer. The old tk chat
has been removed.

**Look and animation**
- Animations run on the GPU in sync with the screen, so they stay smooth:
  - the window fades and scales when it opens, closes or minimizes;
  - new messages fade in, and the view glides to the newest one;
  - "Waiting for a reply…" shows three bouncing dots;
  - switching conversations cross-fades;
  - menus and dialogs pop in;
  - the composer grows as you type;
  - the send button changes colour when you can send.
- Friday's replies are rendered as Markdown (headings, **bold**, lists, `code`,
  links). Line breaks are kept, and you can select and copy the text.
- Under 850 px wide, the history becomes a slide-over drawer, opened with the
  sidebar button. Clicking outside it or pressing Escape closes it.
- New since the tk version:
  - a conversation search box, which also matches message text;
  - a last-message preview and time on each row;
  - a trash button on hover;
  - a "jump to latest" button when you scroll up.
- Unchanged from before:
  - Enter sends and Shift+Enter adds a new line;
  - Ctrl+N starts a new conversation;
  - each conversation keeps its own draft;
  - file *names* only are attached (contents are never read);
  - Export, Continue in IDE, and Delete with a confirmation;
  - history is encrypted on this device, with a "Session only" fallback;
  - a late reply for a deleted conversation is ignored.

**Shared bridge with Settings**
- New `qt_panel_bridge.py` holds the code that Settings and Chat now share:
  - posting work to the Qt thread;
  - the panel-manager adapter (minimize/restore, slot placement, the
    active-panel glow);
  - pixel scaling;
  - the event hub.
- `settings_panel` now builds on this bridge. Its public functions are unchanged.

**Model picker (filled from Settings)**
- The pill in the Chat header lists **Auto** (your Settings → Voice order)
  plus every chat model from Settings → Keys & Connect, each with a status dot.
- The model you pick is tried first, and the rest of the Voice order stays
  behind it as a fallback. This uses the new `AIWorker(preferred_entry_id=…)`
  option.
- The choice is remembered (encrypted).
- "Manage models in Settings…" opens Settings on the Keys page.

**Live link with Settings**
- Saving your Profile updates the open Chat right away: the name and photo
  badge in the header and the identity in the sidebar.
- Adding, removing, editing or checking models in Settings refreshes the
  picker right away. If the chosen model is removed, Chat says so and goes
  back to Auto.

**Files**
- New:
  - `qt_panel_bridge.py`;
  - `friday_chat/backend.py`, `friday_chat/palette.py`, `friday_chat/__main__.py`;
  - `friday_chat/qml/*.qml`;
  - `dev_tests/test_friday_chat_qml.py`.
- Changed:
  - `friday_chat/__init__.py` (now holds `ChatPanel`), `friday_chat/live.py`,
    `friday_chat/storage.py`;
  - `settings_panel/__init__.py`, `settings_panel/backend.py`;
  - `agent_overlay.py`, `app_panels.py`, `conversation_panels.py`.
- Removed:
  - `friday_chat/view.py` (the tk chat);
  - the tk `ChatPanel` in `conversation_panels.py`;
  - `dev_tests/test_friday_chat_gui.py`, `test_friday_chat_integration.py`.
- Moved: `friday_chat/widgets.py` and `icons.py` → `quiet_tk/`. The Image,
  Video, Media and IDE panels still use them, and their imports have been
  updated.

**Fix: Chat replied "Friday's model runtime is not ready yet"**
This bug was older than the QML rebuild; the old tk chat had it too.
- **Cause:** starting Friday with `python agent_overlay.py` (which is what
  `RUN_FRIDAY.bat` does) makes Python name the running file `__main__`. The
  Chat reply code did `import agent_overlay`, which loaded a second copy of
  Friday that had never started, so it reported "not ready".
- **Fix:** `agent_overlay.py` now registers itself under its real name when it
  starts, so Chat reaches the Friday that is actually running.
  `friday_chat/live.py` also looks for the running copy first.
- **Second fix:** Chat now shows Friday's real reason when a reply fails, for
  example no model set up, a bad key, a rate limit or being offline. Before,
  it only did so when the text matched an old sentence, which current Friday
  no longer uses, so every failure showed a vague line instead.
- **Standalone:** `python -m friday_chat` (without `--demo`) now replies
  through your Settings models too.
- **Tested** by starting the real `agent_overlay.py` with two models that point
  at a local test server:
  - Auto answered with the first model in the Voice order;
  - choosing the second model in the picker made that model answer;
  - with no models set up, Chat shows "No runnable model is configured…".
- **Regression test:** `dev_tests/test_friday_chat_runtime.py` (3/3).

**Try it on its own**
- `python -m friday_chat` uses your real Settings models.
- `python -m friday_chat --demo` uses sample replies.

## 6. Chat: upload images and files of any format, and Friday reads them

**How to attach**
- the 📎 button (the picker has "All files" plus quick filters);
- drag files from Explorer or the desktop onto the chat ("Drop to attach");
- **Ctrl+V** pastes a copied screenshot or image, or files copied in
  Explorer (plain text still pastes as text).

Up to 20 files per message. Each one shows as a tile in the composer (a photo
thumbnail for images, a card with an icon, name and details for the rest)
while it is read in the background ("Reading…"); Send waits until reading
is done. Sent messages show the same tiles; click one to open the original.

**What the model receives** (`friday_chat/attachments.py`)

| Kind | What is read |
|---|---|
| Images: PNG, JPG, GIF, WebP, BMP, TIFF, ICO, SVG, HEIC* … | the image itself (resized to ≤1568 px, photo rotation fixed) + EXIF details |
| PDF | the text of every page; scanned pages without text are rendered as images |
| Word (.docx), Excel (.xlsx), PowerPoint (.pptx) | text, headings, tables, every sheet as CSV, slides + speaker notes, embedded pictures |
| OpenDocument (.odt/.ods/.odp), EPUB, RTF | text, tables, slides, chapters in reading order |
| Text and code: txt, md, csv, json, xml, html, yaml, logs, notebooks, every language | the full text (encoding detected: UTF-8/16, Windows-1252) |
| Audio: mp3, wav, m4a, ogg, flac … | a transcript (with faster-whisper*), and the audio itself for Gemini |
| Video: mp4, mov, mkv, webm, avi … | frames sampled through the clip + soundtrack transcript* (ffmpeg via imageio-ffmpeg), and the clip itself for Gemini (≤15 MB) |
| Archives: zip, tar, tar.gz, gz, bz2, xz | the file list + the text and images inside |
| Anything else (.doc/.xls/.ppt 97-2003, .exe, databases…) | the readable text strings and a description |

\* optional: `pip install pillow-heif` for HEIC photos, `pip install faster-whisper`
for transcripts. Without them the file is still attached and the reply says what
was missing.

**Sending it** (`chat_media.py`, used by AIWorker, act_script and
provider_autodetect)
- The files' text goes into the message between `=== File n: name ===` markers
  (about 100k characters per message, shared fairly between files; any cut
  is announced to the model).
- Images go as real image parts: OpenAI-compatible / OpenRouter / Groq
  (`image_url`), Mistral, Anthropic (`image` + PDF `document`), Gemini (inline
  parts, which also take audio, video and PDF).
- If a text-only model refuses the image, Friday moves to the next model. If
  no model accepts it, Friday asks once more with the text only, and the reply
  tells the user to pick a vision model in the header.
- Follow-ups work: excerpts of earlier files stay in the conversation context,
  and the last few images are attached again ("what colour was the car?").
- "Continue in IDE" carries the files' text excerpts.
- File contents are saved encrypted, one record per file (Friday's memory
  store), and deleted with their conversation. Memory lookups use what you
  typed, not the file dump.

**Tests**
- `dev_tests/test_friday_chat_attachments.py` (31): every format above,
  request shapes for each provider, prompt budget, storage, paste,
  composer and transcript tiles.
- `test_friday_chat_runtime.py` (+3): through the real `agent_overlay.py` with a
  local mock model. The picked model gets the image and the file text; a
  text-only model that refuses the image falls through to the next model; when
  every model refuses, the text-only retry happens.

## 7. Chat generates images with the Image Generation engine

Before, asking Chat for a picture got "I can't generate images directly…
I can enable the image generation tool for you". Now Chat hands the job to
the **Image Generation panel's engine** and the picture appears **inline in
the conversation**.

**How a message becomes an image** (`friday_chat/imagegen.py`)
- **Direct requests** ("generate an image of…", "draw a…", "make me a
  picture of…", "create a logo for…", "I'd like a wallpaper of…") are
  recognised before any chat model is called. This works with every model,
  including free ones that ignore instructions.
- **Anything subtler** ("make it bluer", "now one at night", "another one") goes
  to the chat model. The Chat guidance in `agent_overlay.py` now says Chat
  *can* generate images, must never claim it can't or offer to "enable a tool",
  and should answer with a `[[generate_image: <full prompt> | aspect=16:9]]`
  line. Chat removes that line from the visible reply and renders the image.
- **Not treated as image requests:** questions about images, code that draws
  (SVG, charts, HTML) and edits to an attached image ("make this image
  smaller") stay normal chat.
- **Aspect ratio** is inferred from the wording: wallpaper, banner and
  cinematic give 16:9; phone wallpaper and story give 9:16; poster gives 3:4;
  logo and icon give 1:1. You can also state one directly, e.g. "16:9".

**The engine is the Image panel's**
- `image_backend_resolver.resolve_image_backend` picks the provider from
  Settings → Image Generation (Cloudflare, Stability, OpenAI-compatible,
  Ideogram). Chat uses the engine chosen in the panel's ENGINE picker.
- Images are saved to the panel's render folder.
- Each image Chat makes is also added to the panel's history, in a project
  called "From Chat".

**Image sizes on OpenAI-compatible gateways** (`friday_image/providers.py`)
- Models behind a gateway each accept their own sizes. For example, Recraft
  V4.1 Flash V2 answered "doesn't support 1024x1536 image size".
- When a model rejects the size, Friday tries again with:
  1. any sizes named in the error, closest shape first;
  2. then common sizes of the same shape;
  3. then 1024×1024;
  4. then the model's own default.
- At most 5 retries. Other errors, such as a bad key or a content filter,
  are not retried.
- The size that worked is remembered for that model, so the next image is
  made on the first try.
- The reply mentions any change, for example "…doesn't offer 1024×1536, so
  Friday used 1024×1024".
- Long prompts written by the model are shortened in the reply. Use Copy
  prompt on the image to get the full text.

**In the chat window**
- While the image renders, the typing row reads "Generating your image with
  Cloudflare Workers AI… 40%" and a shimmering placeholder canvas is shown.
- The finished image then fades in, large, inside Friday's reply, with
  the prompt and engine in the text. Hover over it to get Open, Show in
  folder and Copy prompt; clicking the image opens it.
- The image is saved with the conversation. If the file is moved later, the
  saved preview is shown instead.
- **No provider set up:** the reply shows the panel's own setup guidance
  ("add your Cloudflare or Stability key in Settings → Image Generation…").
  It does not pretend to generate an image.

**Tests**
- `dev_tests/test_friday_chat_imagegen.py` (21), using a fake provider:
  - the size fallback on gateways;
  - recognising requests and the marker;
  - honouring the panel's engine choice, output folder and history;
  - the backend reply with the image attached, and progress text while it
    renders;
  - the no-provider reply;
  - the QML placeholder and the inline image, plus the moved-file preview.
- `test_friday_chat_runtime.py` (+1), end to end in the real running Friday:
  - Settings contains a mock OpenAI-compatible Image Generation entry;
  - a direct request renders without calling the chat model;
  - the guided model's marker renders at 16:9;
  - both images show in the transcript and in the panel's history.

## 8. Right-click message options and a Stop button

**Right-click any message.** The Copy button that appeared when you hovered
over Friday's reply is gone. Right-click a message (yours or Friday's)
instead to get a menu:

| On | Options |
|---|---|
| Friday's reply | **Copy reply**, Copy selected text (when text is selected), Regenerate response (latest reply only) |
| Your message | **Copy message**, Edit in message box, Send again |
| A reply with a generated image | also Open image, Show in folder, Copy image prompt |

Only the right mouse button opens the menu, so selecting text, clicking
links and clicking images still work. A text selection is kept, so "Copy
selected text" copies exactly what you highlighted. Esc or a click outside
closes the menu.

**Stop.** While Friday is answering, the send arrow turns into a **Stop**
button (a square). Click it or press **Esc**:
- Chat stops waiting at once. Your message stays, so you can edit it or send
  it again.
- An image render is cancelled.
- A model call that has already started can't be cut off mid-request.
  Friday ignores its answer and doesn't move on to other models. To do this,
  `AIWorker` checks `requestInterruption()` between models, and the
  model rotation in `act_script.call_model` checks a per-thread stop flag.
- If you ask something new after stopping, you get the new answer, never the
  late answer to the stopped question.

**Tests**
- `dev_tests/test_friday_chat_actions.py` (12):
  - stop, and dropping the late answer;
  - a new question after stop;
  - stop cancelling an image render;
  - regenerate, send again and copy;
  - the menus opened by a real right-click in the window;
  - copying selected text;
  - the send/stop button, and Esc.
- `test_friday_chat_runtime.py` (+1): in the real running Friday, Stop returns
  in under 1.5 s and the second model is never called.

## 9. Read aloud: speaker under Friday's latest reply, "Read aloud" on past replies
- The speaker icon in the message box is gone. Only the microphone and send buttons are left.
- There is now a small speaker button under Friday's **latest** reply.
  - Click it and Friday reads the reply in its own voice, using `overlay_speech.SpeechWorker`.
    That means Piper if it's set up, otherwise pyttsx3/OneCore.
  - While Friday is reading, the button turns into a pulsing stop icon with the tooltip
    "Stop reading". Click it again to stop.
- When you right-click any of Friday's **earlier** replies, the menu now has
  **Read aloud** (speaker icon + word). It changes to "Stop reading" while that reply is
  being read. The latest reply's menu doesn't have this item because it has the button
  instead. Your own messages never get it.
- Friday reads only one reply at a time. Starting a different reply stops the current one.
  Reading also stops when you press Esc, switch or start a conversation, click
  Regenerate, or close the window.
- Friday reads the words, not the Markdown. Formatting marks, list bullets and table
  pipes are dropped. Code blocks are read as "(code block omitted)", links are read by
  their text, and bare URLs are read as "a link".
- **A voice always works now, even with nothing extra installed.** `overlay_speech.SpeechWorker`
  (shared by the Chat and the circle) tries each voice in turn:
  1. Piper.
  2. pyttsx3 / the classic Windows voice.
  3. **New last step:** the voice built into the operating system. On Windows that's
     `System.Speech` run through PowerShell, which needs no pip packages; on macOS it's
     `say`; on Linux it's spd-say or espeak.

  Also fixed: before, if Piper loaded but couldn't play a reply, Friday just went quiet
  instead of trying the next voice. Each backend now records why it failed
  (`worker.errors`, also printed to the console). If every voice fails, the Chat shows those
  reasons, for example "Piper: voice not downloaded (python setup_piper_voice.py) • pyttsx3:
  not installed (pip install pyttsx3) • …". Stop works on the built-in voice too.
- Code:
  - `friday_chat/backend.py`: `speakable_text`, `speakingIndex`, `speakMessage`, `stopSpeaking`.
    Worker signals reach the backend through queued signals, and running workers stay
    referenced until their thread exits.
  - `qml/MessageDelegate.qml`: `speakButton`.
  - `qml/Main.qml`: `menuReadAloud` and the Esc handling.
  - `qml/Composer.qml`: the speaker button was removed.
- Tests: `dev_tests/test_friday_chat_actions.py` now has 17 tests. They cover the Markdown→speech
  text, toggle and stop, one reply at a time, stopping on conversation switch, the
  no-voice notice, and in the window: the speaker appears only under the latest reply,
  Read aloud appears only on past replies, Esc stops reading, and the box has no speaker.
  `dev_tests/test_speech_system_voice_fallback.py` (8) covers the voice fallback order,
  the recorded failure reasons, a Piper that loads but can't play, stopping the built-in
  voice, and the Windows PowerShell command.

## 10. Friday's voice is Kokoro (bm_daniel, male, British English), fully offline
- Friday now speaks with **Kokoro TTS**, voice **bm_daniel**. Kokoro is an 82M-parameter neural
  voice that runs on your own CPU through ONNX Runtime. It needs no PyTorch, no GPU and no API
  key, and once the model is downloaded nothing goes over the internet. The floating circle
  and the Chat's speaker button / "Read aloud" both use it.
- **One-time setup (Windows):** `RUN_FRIDAY.bat` now does this by itself on the first launch.
  Or run it by hand:
  ```
  python setup_kokoro_voice.py
  ```
  This installs `kokoro-onnx` if it's missing, downloads the model (325 MB) and the voice pack
  (28 MB) into `voices/`, and says a test sentence. You can run it again safely: files that
  are already there are skipped.
  - **Works on Python 3.10–3.14.** kokoro-onnx is pure Python, but its package info says
    "< 3.14", so on 3.14 a plain `pip install kokoro-onnx` silently installs the old 0.4.7.
    That version can't run the current model and fails with "Unexpected input data type".
  - All of its dependencies have Python 3.14 builds: onnxruntime 1.32, numpy 2.5,
    espeakng-loader, phonemizer. So on 3.14 the script installs those, then
    `kokoro-onnx>=0.6.1` with `--no-deps --ignore-requires-python`.
  - It also upgrades an old 0.4.x and removes the clashing `phonemizer-fork`.
  - Verified on CPython 3.14.10, including Friday's full SpeechWorker path speaking bm_daniel.
  - If Friday ever meets kokoro-onnx < 0.6.1, it says "Kokoro: needs an update" instead of
    showing an ONNX error. `RUN_FRIDAY.bat` re-runs the setup when the package is missing
    or too old.
  - **Python 3.15+: runs on sherpa-onnx.** ONNX Runtime (which kokoro-onnx needs) has no
    3.15 build yet, so pip fails with "Could not find a version that satisfies the requirement
    onnxruntime". On 3.15 the script detects this and switches to **sherpa-onnx**. It brings its
    own ONNX Runtime and runs the **same Kokoro v1.0 model and the same `bm_daniel` voice**.
    - It installs `sherpa-onnx`, `phonemizer` and `espeakng-loader`, and removes the kokoro-onnx
      that can't run there, so pip stops printing a dependency conflict.
    - It downloads `kokoro-multi-lang-v1_0.tar.bz2` (350 MB) and unpacks only what Friday needs
      into `voices/kokoro-multi-lang-v1_0/` (model, voices, tokens, English word lists).
    - Text is turned into phonemes with espeak, the way kokoro-onnx does it. So names
      (Chukwuemeka, Nwankwo), numbers, times and words like "PySide6" are all spoken. sherpa's
      word list on its own would silently skip them.
    - Friday picks the engine by itself: kokoro-onnx if it can load, otherwise sherpa-onnx.
    - `python setup_kokoro_voice.py --engine sherpa` forces sherpa on any Python.
    - `--check` (used by `RUN_FRIDAY.bat`) reports whether either engine is ready.
    - Verified on CPython 3.15.2: about 2× faster than real time, model load about 2 s.
  - `requirements.txt` also installs on 3.15. `piper-tts` and `faster-whisper` both need ONNX
    Runtime, so they are now limited to Python ≤ 3.14. On 3.15 Piper and local Whisper
    speech-to-text are unavailable until ONNX Runtime ships a 3.15 build, and Kokoro covers the
    voice.
  - The default full model gives the best quality and is also the **fastest** on a CPU. Measured:
    it synthesizes 5 s of speech in 4 s on a slow 2-core machine.
  - `--fp16` halves the download and runs about as fast.
  - `--small` (int8, 115 MB) is about 4× slower on a CPU, so use it only if disk space really matters.
- **Order of voices tried:** Kokoro, then Piper, then pyttsx3 / the classic Windows voice, then the
  OS's built-in voice. If Kokoro isn't set up, or fails before saying anything, the next voice
  takes over. If it fails after it has started speaking, it stops there instead of starting
  the reply over in another voice.
- **Streams sentence by sentence:** the first sentence is synthesized on its own, so Friday starts
  talking quickly. A helper thread synthesizes the following sentences while earlier ones
  play, so there are no gaps on a normal PC. The pieces get gradually longer after the first.
- Bracket cues still work: `[pause]` is real silence, and `[whispers]` is quieter. Stop / Esc /
  clicking the circle cuts the audio at once, and the temporary clips are cleaned up.
- **Change the voice:** edit `KOKORO_VOICE` and `KOKORO_LANG` near the top of
  `overlay_speech.py`.
  - British voices use `en-gb`: e.g. `bm_george`, `bm_lewis`, `bm_fable`, `bf_emma`.
  - American voices use `en-us`: e.g. `am_michael`, `af_heart`.
  - `KOKORO_SPEED` sets the pace.
  - Set `USE_KOKORO_VOICE = False` to go back to Piper / the Windows voice.
- **Settings → Audio Generation** now lists **"Kokoro (local) · Friday's voice"** (bm_daniel) first.
  It is added automatically to existing settings files. Its check confirms the engine
  (kokoro-onnx, or sherpa-onnx on 3.15+), the downloaded files and the voice name, without
  loading the model.
- If no voice works, the Chat names the cause, e.g. "Kokoro: voice not downloaded (python
  setup_kokoro_voice.py)".
- Code:
  - `overlay_speech.py`: `USE_KOKORO_VOICE` / `KOKORO_*`, `_get_kokoro`, `_kokoro_chunks`,
    `_speak_ops_with_kokoro`, `_start_playback` / `_wait_playback` (winsound on Windows,
    afplay / paplay / aplay elsewhere), and `SpeechWorker._speak_segments_kokoro`.
  - `setup_kokoro_voice.py`
  - `settings_checks.check_local_kokoro`
  - `settings_store` (default entry + backfill)
  - `requirements.txt`, `.gitignore` (`voices/*.onnx`, `*.bin`)
- Tests: `dev_tests/test_kokoro_voice.py` (23) covers:
  - the chunking;
  - Kokoro going first with bm_daniel / en-gb;
  - synthesis running ahead of playback;
  - the cues;
  - stopping and cleanup;
  - fallback before speaking, and no repeat after speaking;
  - the Windows winsound path;
  - the Settings check and entry;
  - the setup script's Python 3.14 install and old-version upgrade;
  - real bm_daniel synthesis when the model is present.

  `test_speech_delivery_cues` / `test_speech_system_voice_fallback` now pin
  Kokoro off, so they test Piper / fallback whether or not Kokoro is installed.
  `test_settings_panel_qml` counts the new default entry.

## Running
- Double-click `RUN_FRIDAY.bat`.
- The first launch also downloads Friday's Kokoro voice. To do that by hand, run `python setup_kokoro_voice.py`.
- Or run: `python -m pip install -r requirements.txt`, then `python agent_overlay.py`.

## Tests (run on Linux + Xvfb)
| Test file | Result |
|---|---|
| test_profile_page_layout (Qt Profile page) | 8/8 |
| test_settings_panel_qml | 28/28 (was 22/28) |
| test_settings_panel_qml_check_all (new) | 2/2 |
| test_settings_check_cost | 16/16 |
| test_provider_autodetect | 65/65 |
| test_model_kinds | 22/22 (was failing) |
| test_friday_chat_qml (new: QML Chat, bridge, model picker, live link) | 40/40 |
| test_friday_chat_runtime (replies reach the running Friday, attachments + image generation + stop end-to-end) | 8/8 |
| test_friday_chat_actions (new: right-click menus, Stop button, read aloud) | 17/17 |
| test_speech_system_voice_fallback (new: the OS voice when Piper/pyttsx3 can't speak) | 8/8 |
| test_kokoro_voice (new: Friday's Kokoro voice, bm_daniel, Python 3.14 setup) | 23/23 |
| test_friday_chat_imagegen (new: Chat → Image Generation engine → inline image, size fallback) | 21/21 |
| test_friday_chat_attachments (new: every file format, providers, UI) | 31/31 |
| test_friday_chat_live / test_friday_chat_model | pass |
| test_quiet_interpreter_ownership / test_friday_glow | pass (updated for the QML Chat) |

Full `dev_tests` run (79 files): 17 fail, down from 22 on the unmodified
`44b2f17`, and nothing that passed before fails now. (The two old tk chat
test files, which were failing, were replaced by `test_friday_chat_qml`.) The ones still failing
were already failing before these changes. Some of them test the old tk
`settings_panel.py`, which the Qt package replaced: `test_settings_panel`,
`test_touchpad_scroll`, one test in `test_user_profile`, and the
preview-menu test in `test_settings_qml`.

## 11. Clean quit with background work running, and a Qt install checker

- **No more "QThread: Destroyed while thread '' is still running" crash.** Quitting Friday
  while a background thread was busy (for example Kokoro still loading its model to speak a
  pill's name on hover, or an AI request in flight) made Qt abort the whole process.
  - On quit, Friday now asks its speech threads to stop and gives every running thread up to
    3 s to finish.
  - Anything still stuck after that (a hung network call) is ended by the OS, and Friday exits
    normally instead of crashing.
  - If a Chat or Settings window fails to load, its backend is shut down before it is deleted.
  - Covered by `dev_tests/test_quit_with_running_threads.py`.
- **`python tools\check_qt_install.py`** diagnoses windows that won't open, for example
  `Cannot load library ...qtquickcontrols2basicstyleplugin.dll: The specified module could not
  be found`. It checks:
  - that the PySide6 packages are all the same version;
  - for Qt environment variables or another Qt on PATH that could take over;
  - that all 37 Qt files the Chat/Settings windows use are on disk;
  - each library, loaded in dependency order on Windows, to name the first one that fails and
    any Windows DLL it lacks;
  - a QML window with Friday's exact imports.

  It changes nothing, and prints the reinstall command if something is wrong.
- **Windows: QML windows open even when Windows ignores PATH for DLLs.** Qt loads a QML
  plugin such as `qtquickcontrols2basicstyleplugin.dll` with a plain `LoadLibrary`, so the
  plugin's own Qt DLLs (`Qt6QuickControls2Basic.dll` ...) are found only through the process'
  DLL search path. PySide6 puts its folder only on PATH. If anything in the process switches
  Windows to the "safe" DLL search order, PATH is ignored, and the Chat and Settings windows
  fail with "Cannot load library … The specified module could not be found".
  - Before any panel loads, `qt_panel_bridge.prepare_qt_libraries()` (called by
    `ensure_style()`) adds the PySide6 folder to the DLL directories.
  - It also loads the Qt DLLs the panels' plugins need by full path. Windows reuses a loaded
    DLL by name, so the plugins then load however the search path is set.
  - If a needed file is genuinely missing, it prints which one and points to
    `tools\check_qt_install.py`.
  - The checker now also loads the plugin exactly the way Qt does, and tests the QML window
    with this preload applied.
  - Covered by `dev_tests/test_qt_dll_preload.py` (Windows simulated).

## 12. Read aloud sounds natural: even pauses, no stalls, Kokoro's own pronunciation

Read aloud (and every spoken reply) used to stall at full stops and sound stilted. There
were three causes, each fixed:

- **Long pauses at full stops.**
  - *Cause:* each piece was synthesized into its own WAV and played with winsound. The model
    pads every clip with silence (~0.05 s before, ~0.13 s after), and winsound needs time to
    start each file. Worse, the next piece was often not ready yet: on 2 cores Friday used
    only 1 synthesis thread (~0.86× realtime), so playback ran dry. A measured reply had
    1.1 s and 1.6 s silences.
  - *Fix:*
    - Each piece's padding is trimmed (`_trim_silence`, with a 4 ms fade so nothing
      clicks). It is then followed by a short, fixed pause set in `overlay_speech.py`:
      `KOKORO_SENTENCE_PAUSE` 0.28 s (+0.05 after ? and !), `KOKORO_CLAUSE_PAUSE` 0.12 s,
      `KOKORO_LINE_PAUSE` 0.38 s, `KOKORO_PARAGRAPH_PAUSE` 0.5 s.
    - On Windows the whole reply plays through **one continuous waveOut stream**
      (`_WaveOutPlayer`, plain ctypes on `winmm.dll`). Each sentence is queued straight
      behind the one playing, so there is no per-file start-up gap. Stop still cuts it off
      at once. If the audio device can't be opened, playback falls back to winsound clips;
      `KOKORO_STREAM_PLAYBACK = False` forces that fallback.
    - Synthesis uses all CPU cores (up to 4) instead of cores − 1, which doubles speed on a
      2-core PC.
    - **Pre-buffering** (`_SynthPace`): Friday measures how fast this PC synthesizes and
      starts talking once the rest of the reply will be ready in time. It waits at most
      `KOKORO_MAX_PREBUFFER` (2 s) after the first sentence is ready. Slow PCs start a moment
      later instead of stalling at every full stop.
  - *Result:* same reply, same PC. Every pause is an even ~0.34 s; the old version had
    1.1 s and 1.6 s stalls. The first word comes after 2.1 s instead of 3.7 s. With 1 core
    the pauses stay even, but the first word comes later (~5.9 s instead of ~3.6 s) while it
    buffers. Samples: `read_aloud_before.wav` and `read_aloud_after.wav` (next to the
    project folder).
- **Pieces split in the wrong places** (`_kokoro_pieces`):
  - One sentence per piece; very short sentences ("Great!") join the next one.
  - Overlong sentences split at a comma, semicolon or dash near the middle. The first piece
    is kept to ~110 characters so speech starts quickly.
  - "Mr.", "Dr.", "e.g." and "etc." no longer count as sentence ends.
  - The old fixed 90/80/160-character chunks are gone.
- **Pronunciation** (`kokoro_g2p.py`, used by both engines).
  - *Cause:* Kokoro was trained on *misaki* phonemes, where a diphthong is a single symbol:
    `I` (eye), `A` (day), `W` (now), `Q` (British "go"), `ʤ`, `ʧ`. Friday was feeding it raw
    espeak IPA, which spells these as two separate vowels.
  - *Fix:*
    - Words are looked up in Kokoro's own dictionary first. That is `lexicon-gb-en.txt`,
      192k words, part of the sherpa download; `setup_kokoro_voice.py` now also fetches this
      6 MB file for kokoro-onnx.
    - Names, numbers and new words go to espeak and are converted with misaki's own
      espeak→misaki table (British English, Kokoro v1.0).
    - misaki's rules for "a", "an", "the" and "to" are applied.
    - Possessives ("Grace's") are handled; acronyms are spelled out.
    - Money (₦1,250 → "1,250 naira", plus $ £ €) and times (3:45 → "3 45") are written out.
    - Punctuation is kept, so Kokoro phrases each sentence itself.
  - kokoro-onnx (Python 3.10–3.14) now gets these phonemes too (`is_phonemes=True`).
  - A speech recognizer understood both the old and new pronunciation almost perfectly
    (0/82 vs 1/82 word errors). The audible problem was the stalls; this part brings the
    input in line with what the model was trained on.
- Tests: `dev_tests/test_kokoro_voice.py`, now 54 tests (pieces and pauses, abbreviations,
  trimming, slow-PC buffering without stalls, the misaki conversion and dictionary rules,
  kokoro-onnx phonemes, the Windows stream with a fake `winmm`, and the fallback to clips).

## 13. The floating circle and the pills are QML now; Quick launcher removed

- **Right-click menu:** now just **Open panel ▸** and **Quit**.
  - The "Quick launcher (Ctrl+K)" entry is gone.
  - So are the Ctrl+K shortcut and the launcher popup (`PanelLauncherPopup`).
  - Typed or spoken "open settings" still opens panels instantly, without the AI.
- **The circle** (`friday_overlay/qml/Circle.qml`, hosted by `friday_overlay/circle.py`):
  - `CircleOverlay` keeps its window, mouse handling, drag/snap, long-press and state machine.
  - The QPainter drawing, the 33 ms repaint timer and the scale animation are deleted. Python
    only sets `state / hovered / pressed / error / working` and QML animates every change.
  - **Size:** a spring between the resting and active size. It grows slightly on hover,
    squeezes on press, and pops in at start-up.
  - **Colour:** a soft halo and border cross-fade in the state colour (white, blue listening,
    green answering, red error, orange while a panel works).
  - **Listening:** a waveform that grows over 0.7 s, plus sonar ripples.
  - **Thinking:** a spinning arc.
  - **Answering:** a 7-bar equalizer.
  - **Working:** an orange ring while a panel works and Friday is idle.
  - If QtQuick can't load, a plain static circle is drawn, so Friday stays usable.
- **The pills** (`friday_overlay/pills.py`, `qml/PillStack.qml`, `qml/Pill.qml`):
  - **Drawing:** one small QML window holds the whole stack. It is pinned under the circle and
    follows it directly while dragged. This replaces one Tk window per pill.
  - **Appearing:** the connector grows and the pill drops in with a small bounce.
  - **Restoring and reflowing:** a pill folds back into the circle when restored. The pills
    below slide up to close the gap.
  - **Status:** a busy panel's dot pulses. Status colours cross-fade and follow the IDE theme.
  - **Hover:** the pill lifts and the chevron nudges. The name is spoken after 220 ms.
  - **Two IDE workspaces:** they share one "2 IDE" pill. Hovering it slides out a list where
    you can pick one workspace.
  - **Same API:** `ide.MinimizedPill` is now a thread-safe handle with the same calls (create,
    `reposition`, `set_status`, `set_workspace_group`, `destroy`). The IDE and app panels still
    call it from their own Tk threads.
  - **Threading:** drawing happens on Qt's thread. Clicks run `restore` back on the owner's Tk
    thread (`after(0, …)`), exactly as before.
- Tests:
  - New: `dev_tests/test_qml_circle_pills.py` (8).
  - Updated for the new internals: `test_instant_panel_open`, `test_working_ring`,
    `test_friday_glow`, `test_ide_minimize_pill`, `test_panel_status_dispatch`,
    `test_panel_status_notifications`, `test_managed_workspace_group` (which now passes).

## 14. Settings → Permissions

- **Where:** a new page right after Profile (**Profile | Permissions | Keys & Connect**).
  - You can also open it with "open permissions" or `python -m settings_panel permissions`.
- **What it lists:** 16 permissions in 6 groups. Each has an icon, a description and a switch.
  - **Voice:** Microphone, Spoken replies, Spoken status updates.
  - **Internet:** Web search, Browser control.
  - **Files:** Read files, Create & change files.
  - **Apps & windows:** Open & arrange panels, Type & save in apps.
  - **Coding workspace:** Coding workspace, Run code & terminal commands, Delete files &
    folders, Git & repositories.
  - **Personal data:** Memory, Calendar, To-do list.
- **Page details:**
  - **Header:** an allowed counter ("16 / 16") with a segment bar, All / Allowed / Off filters
    and a search box.
  - **Bulk actions:** "Allow all", and "Turn all off" (which asks first).
  - **Sensitive:** browser, file writing, running code and deleting are marked "Sensitive".
  - **Off rows:** say what changes, e.g. "Friday writes code but you run it."
  - **Dependent rows:** Run code, Delete and Git lock with "Needs Coding workspace" while that
    is off.
  - **Animation:** switches glide, colours fade, notes slide open and groups fade in.
- **Saved** to `~/.friday/permissions.json` and applied immediately.
  - Changes made by a separate Settings window are picked up too.
  - Everything is on by default, which is the old behaviour.
- **Enforced** (`permissions.py`):
  - **Tools:** every one of Friday's 104 tools belongs to a permission. A switched-off tool is
    not offered to any AI model (Gemini, OpenAI-style, or the IDE chat). If a model asks for it
    anyway, `call_tool` refuses with a message telling the user it's off in Settings. A test
    fails if a new tool is added without a permission.
  - **Microphone:** off means voice chat won't open the mic, and an open mic closes.
  - **Spoken replies:** off means answers are shown, not spoken. Read aloud in Chat still works
    when you ask.
  - **Spoken status updates:** off means no hover names and no "the IDE is done" speech.
- Tests: `dev_tests/test_permissions.py` (19) covers the store, tool coverage, tool lists,
  `call_tool`, mic/voice/updates gates, and real clicks on the page.

## 15. One theme for every panel (right-click the circle → Theme); circle hover removed

- **Circle hover removed.** Pointing at the floating circle does nothing now: no grow, no
  brighter ring, no halo. A press still squeezes it (0.9), and a press that slides off is
  released. The `hovered` property is gone from the QML circle, as are `CircleOverlay._hover`
  and `enterEvent`.
- **Right-click → Theme ▸ Grey (default) / Black / White**, between "Open panel" and "Quit".
  - A tick shows the current theme, and the menu itself is drawn in the theme.
  - The choice applies at once to everything open:
    - **IDE windows:** rebuilt on their own Tk thread, keeping files, cursor, terminal and size.
    - **Settings and Chat (QML):** they re-read their palette and fade over. Chat also
      re-colours its reply text, headings, code and links.
    - **Notepad, Image/Video Generation and embedded apps (Tk):** recoloured in place, so
      unsaved text, cursor and size stay.
    - **Minimized pills:** body, text and status colours.
  - **Saved** to `~/.friday/theme.json`. Panels opened later, and the next Friday session, start
    in it.
- **The IDE's own View → Theme menu and the `ide_set_theme` tool** now switch the same theme
  for everything, so the IDE and the other panels never disagree.
- **How it works:**
  - `friday_theme.py` owns the choice, its storage and the listeners. It switches `ide.C` in
    place, the palette every Tk panel paints with. It has no Qt or Tk import.
  - `agent_overlay._apply_theme_everywhere` handles the broadcast: IDE windows via `after`,
    `AppPanelManager.apply_theme`, and `friday_overlay.pills.apply_theme`.
  - `QmlPanelAdapter.apply_theme` re-sets the `theme` context property (Chat also sets `chat`).
  - `friday_theme.retheme_tk(widget, old, new)` recolours a built Tk/CustomTkinter window:
    - Every colour that came from the old palette becomes the same role's colour in the new one,
      including CTk options, Text tags, canvas items and colours kept in Python attributes.
    - It reads every colour first and applies afterwards, so nothing is mapped twice.
    - Each spot remembers its role across switches.
  - Black and white versions of Chat's palette (`friday_chat/palette.py` `CHAT_PALETTES`) and of
    the pill colours.
- Tests: `dev_tests/test_theme_toggle.py` (15) covers:
  - Storage, aliases, listeners and corrupt files.
  - Tk/CTk recolouring, including grey→white→black→grey round trips with text kept.
  - The menu's items and tick, and a real menu click.
  - Live Settings/Chat restyling through the panel manager, and new panels opening in the saved
    theme.
  - Pills, a Tk panel on the real host thread, and IDE broadcast with the source skipped.

  `test_qml_circle_pills` now checks there is no hover effect and that the menu is Open panel /
  Theme / Quit. The IDE test files keep their saved theme in a temp file.

## 16. Arrows face the middle of the screen (menu and pills follow the circle's side)

- **Circle on the right half of its screen** (where it starts):
  - **Menu:** the submenu arrows sit at the left edge of "Open panel" and "Theme" and point
    left. Submenus open to the left, and the menu itself opens to the left of the pointer.
  - **Pills:** the restore chevron moves to the pill's left end and points left (‹ • Notepad).
  - **Two-IDE peek:** opens to the left.
- **Circle on the left half:** everything mirrors. Arrows sit on the right and point right,
  submenus open to the right, and the pills read • Notepad ›.
- **Live:** drag the circle across the middle and the pills flip straight away. The menu is
  built fresh on each right-click.
- **The pill stack stays on screen.** Near a screen edge it slides in, and the first connector
  still drops from the circle's centre. This fixes the pills being cut off at the right edge.
- **Item text** stays left-aligned. The arrow icons (`friday_overlay/icons/`) come in light and
  dark versions, with dark used for the White theme.
- **Code:**
  - `friday_overlay/side.py` (`is_right_side`, `widget_on_right`).
  - In `agent_overlay.py`: `CircleOverlay._menu_side`, `_menu_stylesheet(arrow_side=...)` and
    `_SubmenuSide`.
  - Pill controller properties `onRight` and `lineOffset`.
  - `Pill.qml` (`arrowLeft`) and `PillStack.qml` (`peek.toLeft`).
- Tests: `dev_tests/test_arrow_side.py` (7) covers:
  - Both sides, with real submenus opened from the keyboard.
  - The chevron glyph and its position.
  - The live flip, and dark arrows in the White theme.
  - The stack staying on screen at both edges, with the line still under the circle.

## 17. Keys & Connect: new models are checked automatically

Adding a model no longer leaves it "Not checked" until you press **Check all**.

- **Add one model** (Add model → Save): that model, and only that one, is checked straight away.
- **Add the free/trial list** (Fetch → Add all free/trial): every newly added row is checked in one batch, so a provider's free catalog is read once for all of them. Rows that were already in the list are skipped and not re-checked.
- **Edit a model:** the row is re-checked only when its model, key, URL or API style really changes. Renaming it keeps its status.
- **Every other model keeps its status** (Connected stays Connected). Nothing else is reset or re-checked, and a temporary problem (rate limit, outage) never turns a row red.
- **Tokens add up.** The automatic check uses the same mostly token-free engine as Check all (`settings_checks.check_many`: a free catalog lookup first, and a tiny capped ping only when the catalog can't tell). Any tokens a ping uses are added to the running total and to that row's own counter. Only "Reset" in the token calculator clears them.
- **Check all still works.** If you add a model while Check all is running, the new row gets its own check. Check all skips a row that is already being checked, so no model is checked twice. Each run settles only its own rows.
- **A status chip** next to the token meter shows "Checking 2 new models…", then the result ("New models: 2 connected", or "1 not connected") for 7 seconds. It's tinted for the Grey, Black and White themes.
- Keyless local engines (`check_kind` "local…") are checked too. A model with no key, URL or local engine has nothing to check, so it stays "Not checked".

Code: `settings_panel/backend.py` (`_check_new`, `_finish_auto_check`, `_settle`, `_checkable`, `autoChecking`/`autoSummary`, `_connection_changed`; scoped cleanup in `_finish_check_all`), `settings_panel/qml/AutoCheckChip.qml` (new), `KeysPage.qml`.
Tests: `dev_tests/test_auto_check_new_models.py` (9). `test_settings_qml` was updated: the circle menu reaches Settings through "Open panel".

## 18. Browser panel: Friday's own web browser (QML + Qt WebEngine)

A real browser that you and Friday share. You browse in it normally. When Friday researches, he works in the same window, in **his own tab**, so you can watch him search, read pages and click.

- **Open it:** say "open the browser" (or "web browser", "internet"). The circle's right-click **Open panel** menu and `open_app("browser", url=...)` work too. If the Browser is already open, a URL opens in a new tab. ("Chrome" now opens this too; see section 19.)
- **Core browsing:**
  - Tabs: new, close, switch, middle-click to close, Ctrl+T / Ctrl+W / Ctrl+Tab.
  - Back, forward, and reload/stop.
  - Address bar: type a URL or plain words. Words search **DuckDuckGo**. Suggestions come from your history, and a search page shows its query instead of a long link.
  - New-tab page with "Most visited" tiles; zoom with Ctrl +/−/0; F11 for full screen.
  - History drawer (Ctrl+H): searchable, grouped by day, remove a single entry, or clear everything (two clicks).
  - Cookies, logins and cache persist in `<Friday data>/browser_profile`. History is stored in `browser_history.json`.
  - Follows Friday's Grey/Black/White theme. It's a tracked panel, so it minimises to a pill, has the active glow, and supports resize and drag like the others.
- **Friday is browsing:**
  - When Friday works, his tab is marked with a spark and comes to the front.
  - The toolbar shows a **"Friday is browsing · Reading the page…"** badge, and his page gets a soft accent glow.
  - The badge's **×** stops him. His current step is cancelled, and for 20 seconds his `browser_*` tools answer "the user pressed Stop… check with them before going on" instead of carrying on.
  - Closing Friday's tab (`browser_close`) closes only his tab, never yours or the window.
- **No Playwright:** all the `browser_*` tools now drive this visible panel: navigate, click, fill, select, press_key (real keyboard events), wait_for, read_text, get_html, get_links, evaluate, console logs, screenshot, go_back, current_state and close.
  - **New:** `browser_search(query)` searches DuckDuckGo in Friday's tab and returns the top results (title, link, snippet).
  - `web_search` runs in the Browser (see section 19 for the Tavily backup).
  - Everything sits behind the existing **browser** permission.
  - If the panel is minimised, the next `browser_*` call restores it.
- **Requirements:** Qt WebEngine comes with the PySide6 wheel (PySide6 6.9 or newer). There's no `playwright install` step any more. You can also run it on its own with `python -m friday_browser [url or search]`.

Code: `friday_browser/`:
- `search.py`: address-bar logic and DuckDuckGo.
- `history.py`
- `js.py`: page scripts.
- `backend.py`: tabs model, Friday state, page commands.
- `control.py`: thread-safe API for the tools.
- `__init__.py`: WebEngine init, window, `BrowserPanel`.
- `qml/`: `Main`, `TabStrip`, `AddressBar`, `BrowserTab`, `NewTabPage`, `HistoryDrawer`, `Icon`.

Also changed: `browser_tools.py` (rewritten), `app_panels.py` ("browser" panel), `agent_overlay.py` (WebEngine init before the QApplication), `qt_panel_bridge.py` (WebEngine DLLs on Windows), `agent_tools.py`, `tool_schemas.py` and `permissions.py`.

Tests:
- `dev_tests/test_browser_panel.py` (16): address bar, history, tabs, Friday's tab, Stop button, real key input, no QML warnings, live DuckDuckGo search, registration, and the web_search fallback.
- `dev_tests/test_browser_tools.py` (45/45): rewritten for the panel. Every tool runs from a worker thread against `file://` fixtures, through the real panel manager.
- `test_app_panels` and `test_instant_panel_open` were updated: "open browser" now resolves to Browser, and there are 40/105 tools.

## 19. All of Friday's web work happens in his own Browser; Chrome and Calculator panels removed

Friday no longer uses an outside browser or a search API first. Anything on the web runs in his Browser panel, where you can see it:

- **Searching and research:** `web_search` now searches DuckDuckGo in Friday's Browser even when a Tavily key is set.
  - **Tavily is only the backup.** It's used when the Browser can't search: no results, an error, DuckDuckGo's human check, browser control turned off in Permissions, or Qt WebEngine missing. A backup answer says so ("Friday's browser couldn't search this time … so these come from Tavily").
  - With neither available, Friday says plainly why.
  - The system prompt (`personality.md`) now tells him to research in the Browser: search, open results with `browser_navigate`, read them with `browser_read_text`, then name his sources.
- **Web apps from the IDE:** these now open as a new tab in Friday's Browser instead of the system browser:
  - Run → Open in Browser (Ctrl+Shift+V).
  - The dev-server auto-open when a server starts.
  - The image viewer's "open externally".
  - `ide_open_in_browser`.

  Friday can then test the page with the `browser_*` tools in that same window. A standalone IDE (not inside Friday) still uses the system browser.
- **Links in Friday's chat replies** (http/https) open in his Browser. Other links (mailto:, files) still go to the OS.
- **Web tasks:** the `browser_*` tools were already on the Browser (section 18). The prompt and `ide_run_terminal_command`'s description now tell Friday never to launch Chrome/Firefox or `start`/`xdg-open` on a URL.
- **One entry point:** `agent_tools.open_in_friday_browser(url)` (a new Browser tab, opening the panel if needed) is used by the IDE and the chat.
- **Chrome panel removed:** "open chrome", "google chrome" and "open a browser" all open Friday's Browser. Chrome is gone from the circle's Open panel menu, `open_app`, the tool descriptions and the prompt. `RealLauncher` no longer launches Chrome.
- **Calculator panel removed:** "open calculator" is no longer a panel. Friday works sums out himself, or builds one in the IDE if you ask.
- The generic plumbing for embedding a native OS window (`EmbeddedAppPanel`, `RealWindowBackend`) stays but is unused (`EMBEDDABLE_APPS` is empty). The dev tests still cover it through stand-in apps in `dev_tests/_native_test_apps.py`.

Code:
- `agent_tools.py`: `web_search`, `_tavily_search`, `_browser_search_failed`, `open_in_friday_browser`, `ide_open_in_browser`, and the `open_app`/list/minimize/close docstrings.
- `ide/ide.py`: `IDEApp.open_url`.
- `friday_chat/backend.py` (`openLink`) and `qml/MessageDelegate.qml`.
- `app_panels.py`, `window_backend.py`, `tool_schemas.py`, `personality.md` (plus the `prompts/` copy), `README.md`.

Tests:
- `test_browser_panel.py` (25): adds panel removal, tool descriptions, the prompt, the web_search order and backup, the IDE open paths and chat links.
- `test_browser_tools.py` (48/48): adds the real `open_in_friday_browser` tab and browser-first `web_search` through the live panel.
- `test_app_panels`, `test_window_management_overhaul` and `test_panel_status_notifications` use the stand-in native apps.
- `test_instant_panel_open` (63/63): "open chrome" goes to Browser; "open calculator" goes to the AI.

## 20. Friday signs in to websites with your Profile's Web passwords

When a task needs you signed in to a site ("log in to GitHub and star this repo"), Friday does it himself in his Browser panel. He uses the login saved in **Settings → Profile → Web passwords**:

- **There's a saved login:** the new `browser_login(site, username="")` tool opens the site and finds the sign-in form, clicking a "Sign in" link first if there's no form yet. It fills the form and submits it.
  - Two-step forms (email → Next → password, as Google/Microsoft do it) are handled.
  - The password goes straight from the encrypted vault into the page. It never appears in a prompt, a tool result or a log, so Friday never "sees" it.
- **Several accounts for one site:** Friday asks which one, then passes `username`.
- **Nothing saved, or the saved password stopped working:** a bar appears in the Browser: *"Friday needs you to sign in to github.com"*, with the reason (including the page's own error, e.g. "Incorrect username or password").
  - You sign in on the page as usual. Friday carries on by himself once the page moves past the sign-in form, or when you press **I'm signed in**.
  - What you typed is saved to Web passwords. A **Save to Profile** box on the bar (ticked by default) lets you opt out.
  - A corrected password replaces the old one.
  - Even a password manager's instant fill-and-submit is caught.
  - **Cancel** stops it, and Friday is told not to retry unless you ask.
- **Two-factor codes and captchas** go to you through the same bar, without a Save box. Friday continues when the code page is gone.
- **Strict site matching**, the same rule a browser password manager follows:
  - A login saved for `github.com` is only used on github.com or its subdomains. It is never used on look-alikes (`github.com.evil.io`, `githubb.com`).
  - Shared hosting (`*.github.io`, `*.vercel.app` …) only matches the exact host.
- **Git tokens are left alone:** a Web-passwords row whose "password" is an access token (`ghp_…`, `github_pat_…`) keeps working for Git pushes and is never typed into a web page. A web login for that site is saved as its own row, "github.com (web login)".
- `list_saved_logins` shows which sites have logins, with account names only (no passwords).
- **Permissions:** a new **Sign in to websites** switch (sensitive, under Internet). It needs Browser control on. With it off, Friday won't use or save web passwords.
- **Live Settings:** if the Profile page is open when Friday saves a login, the row appears there immediately. A Save from a page loaded earlier can no longer wipe it, and your own unsaved deletions still stick.

Files:
- **New:** `friday_browser/logins.py`, `friday_browser/qml/LoginBar.qml`.
- **Changed:**
  - In `friday_browser/`: `js.py` (sign-in scripts), `control.py` (`login`, `request_user_login`), `backend.py` (sign-in bar state).
  - `browser_tools.py`, `agent_tools.py`, `tool_schemas.py`, `permissions.py`.
  - `user_profile.py` (change listeners), `settings_panel/backend.py` and `ProfilePage.qml`.
  - Both `personality.md` copies.
- **Test:** `dev_tests/test_web_logins.py` (56 checks, including live sign-ins against a local test site).

## 21. Friday can use every panel except Permissions; background research; his own email and accounts

**What changed for the user**
- **Research runs out of sight.** When you ask a research question in Chat, `web_search` and `read_webpage` use a hidden, off-the-record browser engine. Nothing opens on screen; you just get the answer with its sources. Tavily is used only if that fails.
- **Hands-on web tasks run where you can see them.** Signing in, filling forms, creating accounts and clicking through a site all happen in the visible Browser panel.
  - The Browser comes up by itself when such a task starts, even if it was minimized.
  - If you minimize it during the task, Friday carries on without popping it back up.
  - A sign-in hand-over always brings it up.
- **Friday's own email.** The email addresses in Settings › Profile now belong to Friday, not to you.
  - `create_web_account(site)` opens the sign-up form and fills in Friday's email, a username and a new strong password. The password is saved to Web passwords *before* anything is typed, and the AI never sees it.
  - It then lists the remaining fields, which Friday completes before pressing the sign-up button himself.
  - `check_email` reads the inbox and the spam folder (read-only) and picks out verification codes and links. `read_email` and `send_email` are also available.
  - If a site already holds one of your logins, Friday's account is saved alongside it as `site (username)`.
- **Every other panel is reachable.**
  - Profile: `get_profile`, `update_profile`. No secrets can be read or set.
  - Keys & Connect: `list_ai_models`, `check_ai_models`, `add_ai_model` (detects the provider from the key's shape and runs a live check), `remove_ai_model`.
  - Notepad: `read_app_text` (removed with Notepad in section 23; the To-do tools replace it).
  - Media: `generate_image`, `generate_video`.
  - Theme: `set_app_theme`.
  - Settings refreshes live when Friday changes something. A stale Profile page won't overwrite his edits.
- **Permissions belongs to the user alone.**
  - No tool exists that can change it.
  - `call_tool` refuses any file or terminal action aimed at the permissions files (`touches_protected`).
  - Each switch shows what Friday actually used ("Used 7 times · 2 min ago"). There's a "Used" filter, a "Clear activity" button and an "Only you can change this page" note.
  - New switches: Create website accounts, Read Friday's email, Send email, Know your profile, Edit your profile, Create images & videos, Change the theme, and Manage AI models. Every tool except the clock now has a switch.
  - Turning off "Know your profile" also removes the profile from the prompt.
- **The Profile page explains itself.** Each card has a one-line "what Friday does with this", plus a chip saying whether its permission is on: "Friday can use this" or "Off in Permissions".

**Files**
- **New:** `friday_browser/background.py`, `friday_mail.py`, `friday_access_tools.py`.
- **Edited:**
  - `friday_browser/js.py` (page text, sign-up scripts), `control.py` (visible-task rule, `create_account`) and `logins.py` (second-account rows, "site (user)" lookup).
  - `agent_tools.py`, `tool_schemas.py` (122 tools), `permissions.py`, `user_profile.py`, `settings_store.py` (change listeners).
  - `settings_panel/backend.py`, `ProfilePage.qml`, `PermissionsPage.qml`, `PermIcon.qml`.
  - Both `personality.md` copies and `README.md`.

**Tests**
- **New:** `dev_tests/test_friday_access.py` (91 checks: permissions guard and usage, profile tools, email with fake IMAP/SMTP, Keys & Connect, media, theme, background search; live hidden-browser reading, the visible-task rule, a real sign-up and a sign-in with the new account).
- **Updated:** `test_browser_panel`, `test_browser_tools`, `test_app_panels` (tool counts) and `test_profile_page_layout`.

## 22. Tool calls written as text now run (the "[[browser_login(...)]]" bug)

**What happened:** asked to "sign into github and create a repo named adams project", Friday wrote `[[browser_login(site="github.com")]]` and `[[open_app("browser")]]` into his reply. Nothing ran, and the brackets showed in the chat.
- Models added through "+ Add Model" get no built-in function calling, and they were never told how to write a call. This one copied the style of the Chat's own `[[generate_image: ...]]` line.
- The parser only knew `<tool_call>` and `<|tool_call|>` markup.

**Fixes (all in `agent_overlay.py`):**
- **A format guide for these models.** Every request sent through that path includes the exact form, `<tool_call>{"name": ..., "arguments": {...}}</tool_call>`, plus the tools that are on right now (respecting Agent Mode and Permissions) with their parameters.
- **More call styles are recognised:** `[[name(args)]]`, fenced `tool_code` blocks (including `print(default_api.name(...))`), and a line that is nothing but a call.
  - These only count for exact tool names. Mentions inside sentences, code samples, `[[Home]]` and the image line never run.
  - Arguments are read with Python's own parser, so quotes and positional values work (`open_app("browser")` becomes `name="browser"`).
- **Forgiving argument names.** When exactly one argument has a name the tool doesn't know and exactly one required parameter is missing, the value goes there (e.g. `browser_fill(value=...)` becomes `text=...`). Nothing is guessed when it's ambiguous.
- **The Chat panel gets the stall push too.** A web or app request answered with "I'll sign you in now" and no call gets one push to issue the real calls (previously IDE only). Writing requests such as poems are never pushed.
- **Native-tool models are covered as well.** If Gemini, Groq or Mistral writes calls as text, they run for real and the results go back through the same models until a plain answer.
- **Friday's instructions** now walk through finishing a multi-step web task with real calls, using the GitHub repo as the example. They also say not to call `open_app` before `browser_*` tools.

**Tests:** `dev_tests/test_text_tool_calls.py` is now 77 checks (24 new). They replay the exact live reply, run the Chat end to end, cover the stall push and the native-path rescue, and check that ambiguous arguments are never guessed. A replay against a local GitHub stand-in signed in, filled the form and created `adams-project`.

## 23. To-do panel replaces Notepad
- **Notepad is gone.** `notepad_panel.py` was deleted, along with the `type_in_app`,
  `save_app_file` and `read_app_text` tools and `AppPanelManager.type_text`/`save_file`.
  "Open notepad", "notes" and "my notes" now open the To-do panel (`app_panels` key `todo`;
  also "todo", "to-do list", "my tasks", "task list", "checklist").
- **To-do panel** (`todo_panel/`, Qt Quick, same chrome as Settings and Chat): opens with the
  shared fade-and-scale animation, glows when active, follows the grey/black/white theme live,
  minimizes to a pill and keeps the panel clock up.
  - Sidebar: search; **Today** (overdue + due today, badge turns red when something is overdue),
    **Planned** (Overdue / Today / Tomorrow / Next 7 days / Later), **All tasks** (by list),
    **Completed**; named lists (Personal and Work to start) with add, rename and delete.
  - Add bar: Enter adds; `!high`/`!medium`/`!low` and `#list` in the text; chips for the due
    date (quick picks, typed dates such as "fri 5pm" or "in 3 days", a calendar with dots on
    busy days, and a time), the priority and the list.
  - Task rows: checkbox (completing a task completes its subtasks), due/reminder/priority/list/
    subtask-count/notes chips, hover actions, drag to reorder, a right-click menu, the
    Active/Done/All filter, "Clear n done", and delete with **Undo**.
  - Details drawer: title, due date and reminder, priority, list, subtasks (done ones stay,
    struck through), and notes that save themselves.
- **One data layer:** `todo_data.py` (tasks in memory's encrypted `tasks/`, lists in
  `kv/todo_lists`). The panel, the voice tools and the clock all use it, and the panel updates
  live when Friday changes something.
- **Voice tools:** `add_task` (due, list, priority, notes, `subtask_of`; a list that doesn't exist
  yet is created), `list_tasks` (status, list, today/planned views), `complete_task` (with
  `undo`), new `update_task` and `manage_task_lists`, and `delete_task`. The "tasks" permission
  covers all six. Tool count is now 127.
- **Reminders:** a task with a due time rings once at that minute through the clock's alarm card.
  The card is labelled "To-do", offers Snooze / Dismiss / **Done**, and Friday says the reminder.
- `personality.md` teaches Friday the to-do tools.
- Tests:
  - New: `dev_tests/test_todo_data.py` (73 checks) and `dev_tests/test_todo_panel.py` (14 tests:
    backend, QML window with no warnings, adapter).
  - The Notepad-based suites now use a test-only Tk "Scratchpad" panel (`_native_test_apps.py`).
  - Tool counts are updated to 56 / 127.
- Run the panel by itself: `python -m todo_panel [--memory DIR]`.

## 24. To-do as a kanban board
- **Board is the default layout** of the To-do panel: **To do / In progress / Done** columns
  with counts. **Board / List** in the header (Ctrl+B) switches to the earlier list view, and
  the choice is remembered (`kv/todo_prefs`).
- **Drag and drop:** grab a card (normal drag threshold, so a click still opens the details) and
  drop it in another column or another position; a tilted, opaque copy follows the pointer, the
  source card dims, the target column lights up, a line marks the landing spot, and the board
  auto-scrolls near the edges. Dropping on Done completes the task; dragging out of Done reopens it.
- **Sidebar still filters the board.** In **Today** and **Planned**, cards keep due-time order and a
  drop only changes the column; in **All** (grouped by list) and each list, you set the order.
- Per-column **+** adds straight into that column; Done has **Clear** (with a confirmation).
- The right-click menu gains **To do / In progress / Done**, the details drawer gets a status
  switch, and in the list layout an **In progress** chip marks started tasks.
- **Voice:** `update_task(status=...)` moves a card ("I've started the slides", "send the report
  back to to-do"; words like started/WIP/finished work), and `list_tasks(status="in progress")`
  answers "what am I working on?". No new tools; still 127.
- Data: tasks gain `stage` ("doing" or ""); `todo_data.column()`, `board()`, `set_column()`,
  `layout()`/`set_layout()`, `add(column=)`, and `counts()["doing"]`.
- Fixed along the way: the details drawer fades as it closes, so Qt's software renderer no
  longer leaves its trash/close icons behind as stale pixels.
- Tests: `test_todo_data.py` 73 → 95 checks (board, drops, layout pref, voice status);
  `test_todo_panel.py` 14 → 27 tests (board backend, real mouse drag vs click, Board/List
  switch, sorted views, column add, Clear with confirm, status switch, card menu).

## 25. Settings is the only source of models, with automatic routing
- **No built-in models.** The Gemini (`gemini-3.8-flash` + flash/flash-lite fallbacks), Groq
  (`openai/gpt-oss-120b`/`20b`) and Mistral (`mistral-small-latest`/`ministral-8b-latest`) model
  names are gone from Act Script, AIWorker and the Settings Check. Each call uses the Settings
  entry's own model; an entry with no model name says so instead of pinging a substitute.
- **No `.env`.** Both `.env` loaders are removed, and no key is read from the environment any
  more: not chat models, not Tavily (`web_search` backup), not the Gemini/Mistral embedding keys.
  Settings → Keys & Connect is the only key source; the Tavily and embedding rows start empty.
- **Automatic router (`model_router.py`).** The faculty routing (`ROLE_FACULTY`, "Coding drives
  the IDE, Voice drives the circle") is replaced: every callable chat model in Settings is one
  pool, ranked per step by capability (chat models only, vision when images are attached, context
  length when known) → `model_rank` score (measured beats estimated) → health (last Check, recent
  failures) → balanced cost/speed (fast for classify and chat replies, strongest for thinking,
  planning, verify and review, coding profile for IDE work, writing for drafting) → independence.
  The text buckets in Settings are storage only now.
- **Failover with a note.** When a model fails, Friday tries the next best and says so ("Gemini
  Flash didn't answer (rate limit) — switched to GPT-OSS"): an IDE progress line, or the Chat
  panel's status line (`AIWorker.routeNote`). A failed model sinks for ten minutes; a success
  clears that.
- **One model still works.** Act Script runs open with "Only one model is set up in Settings, so
  the same model reviews its own work — reviews aren't independent", and the run headers say when
  a review, critique or final read could not be independent (Debate now reports it too).
- **Which model did each step** is shown on every Act Script progress line ("Review — … · My
  Gemini") and in the run header.
- Wording updated: Settings (Keys & Connect subtitle), the Chat panel (Auto = "Best fit from
  Settings"), `REGIONAL_PROTOCOL.md` (Laws 1–3, 5, 6 and Parts III–IV rewritten for the router),
  README (setup without `.env`, "How Friday picks a model"), ARCHITECTURE §1.2.
- Tests: new `test_model_router.py` (22 tests); `test_act_script.py` 131 → 129 checks (built-in
  fallback and per-faculty key checks replaced with router/independence checks); memory, Tavily and
  Settings-routing tests updated for "no environment keys".

## 26. The Browser Act Script (per-panel Act Scripts start here)
- **One tool for whole web tasks: `browser_run_task`.** Friday hands it a task in the user's words.
  It picks the kind and the effort itself; the user's "go deep" or "just do it quickly" wins:

  | Kind | Browser | Default effort |
  |---|---|---|
  | Look up | hidden | Quick |
  | Research and compare | hidden | Deep |
  | Do on a site | visible Browser panel | Guided |
  | Check a web page | visible Browser panel | Guided |

- **The steps:**
  1. **Understand:** the kind, the effort, and what "done" looks like. One question first if
     something essential is missing.
  2. **Plan:** numbered steps with the expected page state, shown in the progress messages.
  3. **Act:** one action per short model call.
  4. **Check:** after each action Friday reads the page: the address, the title, the text and the
     controls, each with a working selector.
  5. **Recover:** up to 2 retries: wait, try another control, or go back. Then he stops, says
     where he got stuck, and leaves the page open.
  6. **Ask first:** see below.
  7. **Report:** what was done, proof from the page, a screenshot, the sources, and anything left.
- **Ask first, enforced in code.** Friday looks at the real element before acting. The run
  PAUSES and Friday asks the user before:
  - submitting **any** form (pressing Enter in one counts),
  - paying or buying,
  - sending messages or emails,
  - posting publicly,
  - deleting,
  - changing account settings,
  - accepting terms.

  Friday resumes with `resume_id` and the user's answer. "Yes" runs that one step, "no" stops,
  and anything else becomes an instruction. **One exception:** a site's own search box. It isn't
  asked about, and the report says so. **Cookie banners:** Friday prefers "Reject". If "Accept"
  is the only choice, he asks.
- **Rules:**
  - He signs in only with `browser_login`; a password field is never typed into.
  - "Done" needs evidence copied from the page on screen.
  - Research facts come only from pages actually read: 1, 2+ or 3+ by effort. Unread links and
    bad citation numbers are flagged, and a "Sources read" list is added.
  - Reading stays in the hidden browser.
  - He stops clearly when Browser control, Web research or Sign in to websites is off, or when
    Stop is pressed.
- **30 steps per task**, then Friday asks whether to keep going (another 30).
- **Models:** the script names needs, never models. Two new router steps: `understand` (fast) and
  `browse` (strong, with a bonus for native tool calling). Planning uses `planning`, the report
  `writing`, and Deep's review `review`, always by a model other than the report's. With one
  model, the report says the review isn't independent. Every progress line names its model.
- **Shared engine:** `act_scripts/engine.py` owns the steps, levels, pause/resume and the cap, so
  other panels can get their own script later. The plain-language guide is
  `act_scripts/browser.md`.
- **Wiring:** `browser_run_task` is general-purpose (not Agent-Mode-only) and sits under the
  "Browser control" permission. That makes 128 tools in all, 57 with Agent Mode off.
  `personality.md` tells Friday to use it for multi-step web work and to relay PAUSED questions.
  The `web_search` schema now correctly says it runs hidden, and the `ide_run_act_script`
  docstring no longer names Gemini/Groq/Mistral.
- **Tests:** new `test_act_script_browser.py` (37 tests), which includes a real QtWebEngine check
  of the new `js.snapshot()` and `js.element_info()`. The tool counts were updated in
  `test_agent_tools_ide` and `test_app_panels`.

## Follow-up 33 — one production harness for every model (2026-11-23)

**Why:** two bugs in the Chat panel. "Generate the image of an axe with flame effect…" failed
with `HTTP 404: No endpoint found for model "recraft/recraft-v4.1-flash-v2:free"`, and "what's the
top ranking anime right now" showed raw `<｜DSML｜invoke name="browser_navigate">…` markup with
nothing run. The user asked to remove the Gemini, Groq and Mistral loops and use one full
production harness.

- **Removed:** `AIWorker._try_gemini_with/_try_groq_with/_try_mistral_with`, `_run_tool_loop`,
  the text tool bridge (`_run_text_tool_entry` and friends), `_attempt_settings_entry`,
  `_try_voice_extras`, `_rescue_text_calls` and the old retry/timeout constants. Act Script's
  `_dispatch_*` now call the harness adapters too, so each wire format exists once.
- **New `harness/` package** (see ARCHITECTURE §1.2.2): `loop.py` (failover with history,
  text-mode fallback, stall push, empty-reply nudges, parallel reads, no-repeat, budgets,
  honest close-out), `adapters.py` (OpenAI-compatible incl. Groq/Mistral/OpenRouter, Gemini REST,
  Anthropic; error classification; timeouts; Stop; token metering), `markup.py` (every text
  tool-call dialect incl. DSML, DeepSeek tokens, Kimi, Mistral `[TOOL_CALLS]`, harmony,
  python_tag, Qwen3), `registry.py`, `approval.py`, `context.py`, `trace.py`.
- **Defaults:** traces on (`FRIDAY_TRACE=0` to disable); chat budget 12 steps / 60 tool calls /
  10 min, IDE 40 / 200 / 30 min; approval needed for `send_email`, `ide_git_push`,
  `remove_ai_model`, `delete_task`, `forget` unless the user asked for it.
- **Custom "+ Add Model" connections now get native tool calling**, falling back to text tool
  calls automatically if the endpoint refuses tools.
- **Image fix:** new `OpenRouterImageBackend` posts to `https://openrouter.ai/api/v1/images`
  (the image-only models' endpoint); SVG results are rasterized (cairosvg, else QtSvg).
- **Token metering is back:** every harness reply (chat, IDE, Act Script) is counted in
  Settings → token usage, plus cloud image replies that report usage (`_meter_image`) and memory
  embeddings (`memory._meter_embedding`); `token_meter.flush` runs on quit.
- **Tests:** new `dev_tests/test_harness.py` (37 tests) and `dev_tests/_harness_fakes.py`;
  rewritten on the harness: `test_empty_final_reply`, `test_tool_loop_iteration_limit`,
  `test_text_tool_calls`, parts of `test_panel_status_notifications`,
  `test_settings_panel_calls_work`, `test_friday_voice_confirmation`, `test_ide_task_steps`,
  `test_act_script`, `test_model_router`, `test_model_rank_tokens`, `test_friday_chat_qml`;
  7 new image tests in `test_friday_image_cloud`.
