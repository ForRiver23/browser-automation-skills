---
name: browser-context
description: >-
  Shared reference for browser automation backends, tool mapping, session
  lifecycle, sandbox file staging, and safety guardrails across Antigravity's
  built-in browser, Chrome DevTools MCP, and the Playwright CDP CLI. Use when
  selecting a browser backend or mapping actions across platforms. Don't invoke
  directly for standalone browsing tasks (use navigate, interact, screenshot,
  scrape, debug, audit, test, or record instead).
---

# Browser Automation Context

Use this reference to pick the right browser backend, map actions cleanly, and follow Antigravity 2.x verification and safety rules. For full tool schemas and setup details, read [api-reference.md](../../docs/api-reference.md).

## Backend Selection Decision Tree

Choose the highest-priority backend available in your runtime:

1. **Antigravity Built-in Browser Subagent (`invoke_subagent` -> `browser`)**
   - Available on **Antigravity App (`v2.30.0+`, personal Google Accounts)** and remote agent environments with the built-in webview browser.
   - Delegate with `invoke_subagent` (`TypeName: "browser"`, `Model: "flash"`, clear completion condition).
   - Leave idle browser subagents running and resume the same flow with `send_message`; spawn a fresh subagent for unrelated sites or parallel tabs.
   - Stage local uploads in `<ArtifactDir>/browser_sandbox/uploads/<filename>` (pass bare filename) and visual references in `<ArtifactDir>/browser_sandbox/references/<filename>`.
   - Verify outcomes against screenshots and host-provided `BROWSER_HOST_FACTS` (never trust unverified subagent text alone).

2. **Chrome DevTools MCP (`/browser` or direct MCP tools)**
   - Used automatically by `/browser` in **Antigravity CLI (`v1.5.9+`)**, **Antigravity IDE (`v2.6.0+`)**, **VS Code Extension (`v1.9.0+`)**, and **Antigravity App business/enterprise accounts** (connecting to local Chrome `v144+` with `chrome://inspect/#remote-debugging` enabled).
   - Also works in any MCP client configured with `npx -y chrome-devtools-mcp@latest`.
   - Call `take_snapshot` first to obtain element `uid`s, then call `click`, `fill`, `fill_form`, `hover`, `drag`, or `upload_file` by `uid`.
   - Exposes DevTools profiling & auditing: `evaluate_script`, `performance_start_trace`, `lighthouse_audit`, `take_heapsnapshot`, `emulate`.

3. **Playwright CDP CLI (`scripts/browser.py`)**
   - Universal fallback for any AI model with shell/terminal access and Chrome running with `--remote-debugging-port=9222`.
   - Run `python3 scripts/browser.py --help` first as a black box rather than reading its source.
   - Supports `snapshot` (`e1`/`e2` refs), `click`/`fill`/`select`/`hover`/`drag` (by `--ref`, `--selector`, or `x y`), multi-tab control, `network`, `console`, `perf`, `a11y`, `emulate`, `record`, `batch`, and Antigravity-style `lock`/`unlock` visual overlay with Stop takeover detection.

## Tool Mapping Across Backends

| Action | Antigravity Built-in (`browser`) | Chrome DevTools MCP | Playwright CDP CLI (`scripts/browser.py`) |
|--------|----------------------------------|---------------------|-------------------------------------------|
| Navigate | Delegate URL + goal via `invoke_subagent` | `navigate_page` / `new_page` | `navigate <url>` / `back` / `forward` / `reload` |
| Tabs | Parallel `browser` subagents | `list_pages` / `select_page` / `close_page` | `tabs list\|new\|select\|close` (`--tab N`) |
| Snapshot | Built-in page snapshot | `take_snapshot` (returns `uid`s) | `snapshot [--interactive]` (returns `e1`/`e2`) |
| Screenshot | Built-in screenshot + `BROWSER_HOST_FACTS` | `take_screenshot` | `screenshot [url] [-o path] [--full\|--ref]` |
| Click / Hover | Natural-language subagent prompt | `click` / `hover` (by `uid`) | `click --ref e1` (or `x y`) / `hover` |
| Fill / Type | Natural-language subagent prompt | `fill` / `fill_form` / `type_text` | `fill <val> --ref e1` / `type <text>` |
| Key / Select | Natural-language subagent prompt | `press_key` / `fill` | `key <name>` / `select <val> --ref e1` |
| Drag / Scroll | Natural-language subagent prompt | `drag` / `press_key` | `drag --from-ref e1 --to-ref e2` / `scroll <dir>` |
| Upload | Stage in `browser_sandbox/uploads/` | `upload_file` | `upload <files...> --ref e1` |
| Network | Sanitized network inspection | `list_network_requests` / `get_network_request` | `network [--reload] [--failed]` |
| Console | Console message inspection | `list_console_messages` | `console [--reload] [--errors]` |
| Perf / Audit | Viewport & visual verification | `performance_start_trace` / `lighthouse_audit` | `perf [--reload]` / `a11y` |
| Emulate / Resize | Resize viewport | `resize_page` / `emulate` | `resize <w> <h>` / `emulate --preset\|--network\|--cpu` |
| JS Eval | Not used in built-in browser | `evaluate_script` (policy-gated) | `eval "<js>"` |
| Record | Live side panel + artifacts | Auto WebM (IDE) / MP4 (CLI v1.5.9+) | `record --duration 5 --fps 2 [--video out.mp4]` |
| Takeover UI | Built-in live cursor + Stop button | Chrome live tab | `lock` / `unlock` (`stopped_by_user` exit code 2) |

## Core Discipline

1. **Observe -> Act -> Verify**: Snapshot first, act using structured `uid`/`ref` locators (coordinates only as fallback), then verify via screenshot.
2. **Human Handoff & Safety**: Pause and ask the user for sign-in, 2FA, or `PAYMENT_REQUIRED` pages; never bypass CAPTCHAs or bot checks; honor `stopped_by_user` and Browser Actuation Rules.
3. **Token Hygiene**: Prefer `snapshot --interactive` or scoped `text --selector` over dumping raw full-page `dom`.
