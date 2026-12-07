---
name: interact
description: >-
  Click buttons, fill forms, type text, select dropdowns, hover, drag, scroll,
  upload files, and complete multi-step web UI workflows. Use when the user
  wants to interact with a web page, submit a form, click UI controls, or walk
  through an interactive flow. Don't use for read-only browsing (use navigate),
  data extraction (use scrape), or formal PASS/FAIL QA suites (use test).
---

# Interact

Execute reliable, verified UI interactions on live web pages.

## Core Pattern: Snapshot -> Act -> Verify

1. **Observe (Snapshot First)**
   - **Chrome DevTools MCP**: Call `take_snapshot` to inspect the accessibility tree and get element `uid`s.
   - **Playwright CLI**: Run `python3 scripts/browser.py snapshot --interactive` to get `e1`, `e2`, ... element refs and coordinates.
   - **Antigravity Built-in**: Delegate the flow to the `browser` subagent (`invoke_subagent`, `Model: "flash"`), specifying exact goals and completion checks without inventing unspecified user choices (variant, size, tier, delivery).

2. **Act (Prefer Structured Refs over Raw Pixels)**
   - **Click / Hover**: `click` / `hover` by `uid` (MCP) or `browser.py click --ref e1` / `hover --ref e1` (CLI). Fall back to pixel coordinates (`click <x> <y>`) only for canvas/WebGL or unlabeled targets.
   - **Forms**: Use `fill` / `fill_form` (MCP) or `browser.py fill "value" --ref e2` / `select "opt" --ref e3` (CLI) for reliable input events.
   - **File Upload**:
     - *Antigravity Built-in*: Copy file to `<ArtifactDir>/browser_sandbox/uploads/<filename>` and pass the bare `<filename>` to the subagent.
     - *Chrome DevTools MCP*: Call `upload_file` with the element `uid` and file path.
     - *Playwright CLI*: Run `python3 scripts/browser.py upload ./file.pdf --ref e4`.
   - **Multi-step CLI Sequences**: Prefer `browser.py batch --file steps.json --lock` to run multiple actions over one CDP connection with the Antigravity-style live cursor & Stop takeover pill. If any command returns `stopped_by_user` (exit code 2), stop immediately and hand control back to the user.

3. **Verify**
   - Capture a fresh screenshot or snapshot after state-changing actions to confirm the UI updated as expected.
   - Re-snapshot after navigation or major DOM mutations—element `uid`s and `e1`/`e2` refs become stale when the page re-renders.

## Pause-and-Resume Human Handoff

- **Sign-in / 2FA / Payment (`BLOCKED / PAYMENT_REQUIRED`)**: Do not guess credentials or attempt to automate protected auth/payment frames. Ask the user to complete that step in the browser pane, then resume the **same** subagent via `send_message` (Antigravity) or continue in the same Chrome tab (CLI).
- **CAPTCHAs & Anti-Bot Gates**: Never attempt to solve, wait out, or bypass CAPTCHAs or bot challenges; stop and notify the user.

See [browser-context](../browser-context/SKILL.md) for the complete backend tool mapping.
