---
name: record
description: >-
  Record a guided browser interaction session as a video or storyboard frame
  sequence for demos, bug reproductions, tutorials, or documentation. Use only
  when explicitly invoked via /record. Don't use for single static captures
  (use screenshot) or full QA verification suites (use test).
disable-model-invocation: true
---

# Record

Capture a repeatable, clearly paced recording of a browser workflow for demos, tutorials, or bug reproductions.

## Usage

```text
/record https://example.com Open the site, navigate to Docs, and toggle dark mode
```

## Workflow

1. **Parse Inputs**: Extract the target URL and the step-by-step interaction script.
2. **Prepare Viewport**: Resize to a clean framing preset before recording (e.g. `1280×720` or `1440×900` for desktop demos, `390×844` for mobile demos).
3. **Execute & Capture**:
   - **Antigravity CLI (`v1.5.9+`) via `/browser`**: When the Chrome DevTools MCP subagent interacts with a page (clicking, typing, filling forms), Antigravity CLI can produce an **MP4** session recording automatically in the subagent's artifacts.
   - **Antigravity IDE (`v2.6.0+`) via `/browser`**: Interactive sessions can produce a **WebM** recording (`recording.webm`) in the browser subagent's artifacts. Note that read-only sessions (navigate/screenshot only) do not generate a recording, and recording is best-effort—always capture keyframe screenshots as reliable fallbacks.
   - **Antigravity App (`v2.30.0+` built-in browser)**: Watch live animated cursor playback in the side-panel browser and save milestone screenshots to conversation artifacts (or click *Add screenshot to conversation*).
   - **Playwright CDP CLI (`scripts/browser.py`)**:
     - For timed live capture (with optional video encoding when `ffmpeg` is installed):
       ```bash
       python3 scripts/browser.py record --duration 8 --fps 3 --output-dir ./demo_frames --video demo.mp4
       ```
     - For deterministic step-by-step demos with the Antigravity-style live cursor overlay visible, run `scripts/browser.py batch --file steps.json --lock` and include `screenshot` steps (with `with_overlay: true` if desired) at each milestone.
4. **Verify & Report**: Inspect the saved recording or storyboard frames and return the output paths plus a brief timeline of captured steps.

## Tips

- Pause briefly (`wait --ms 600`) after major clicks or transitions so viewers can follow each step clearly.
- Keep recordings focused on a single cohesive flow (10–30 seconds).
- Always save at least start, mid-action, and final screenshots alongside video outputs.

See [browser-context](../browser-context/SKILL.md) for backend details.
