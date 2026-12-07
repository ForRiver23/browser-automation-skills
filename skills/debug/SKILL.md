---
name: debug
description: >-
  Diagnose broken web pages by inspecting HTTP network failures, JavaScript
  console errors, uncaught exceptions, CSS/DOM layout defects, and slow-network
  reproductions. Use when troubleshooting web bugs, 4xx/5xx API failures,
  blank screens, or UI regressions. Don't use for performance/Lighthouse scoring
  (use audit) or full end-to-end QA test reports (use test).
---

# Debug

Inspect runtime browser diagnostics to isolate the root cause of frontend and API issues.

## Diagnostic Surface

| Signal | What to Check | Chrome DevTools MCP | Playwright CDP CLI |
|--------|---------------|---------------------|--------------------|
| Network | 4xx/5xx responses, failed/CORS requests, payload headers | `list_network_requests`, `get_network_request` | `browser.py network [--reload] [--failed]` |
| Console & Exceptions | JS errors, unhandled rejections, deprecation warnings | `list_console_messages` | `browser.py console [--reload] [--errors]` |
| DOM & CSS | Broken images, empty mount nodes, computed styles | `take_snapshot`, `get_css_styles` | `browser.py snapshot`, `browser.py dom --selector` |
| State & Expressions | Runtime store/DOM state inspection | `evaluate_script` (policy-gated) | `browser.py eval "<expr>"` |
| Throttling & Responsive | Race conditions on Slow 3G, mobile overflow | `emulate`, `resize_page` | `browser.py emulate --network slow-3g --preset mobile` |
| Visual Confirmation | Layout glitches, clipped elements, blank renders | `take_screenshot` | `browser.py screenshot` |

> **Antigravity Note**: On Antigravity App (`v2.30+` personal accounts), the built-in browser subagent can inspect console messages, sanitized network requests, snapshots, and screenshots directly. For deep DevTools inspection (`evaluate_script`, `get_css_styles`, network/CPU throttling), use `/browser` via Chrome DevTools MCP (subject to **Browser JavaScript Execution Policy**: `Request Review`, `Always Proceed`, or `Disabled`).

## Workflows

### 1. Reproduce & Triage a Bug
1. Open the target URL (or reuse the active session via `send_message`; `browser.py network` / `console` listen without reloading unless `--reload` is passed).
2. Capture a screenshot of the broken state.
3. Collect console errors + uncaught `pageerror` exceptions.
4. Collect failed HTTP responses (`>= 400`) and aborted/CORS network errors.
5. Inspect the relevant DOM subtree or snapshot to correlate console/network failures with missing or misrendered UI.

### 2. Responsive & Dark-Mode Glitch Check
1. Capture default viewport screenshot.
2. Check `mobile` (`390×844`), `tablet` (`768×1024`), and `desktop` (`1440×900` / `1920×1080`), plus `--color-scheme dark` when applicable.
3. Reset emulation (`browser.py emulate --reset`) after reproducing throttled issues.

## Report Template

```markdown
## Debug Report: {URL}

### Summary
- Primary symptom: ...
- Likely root cause: ...

### Network
- Total: X | Failed HTTP (4xx/5xx): X | Network/CORS Errors: X
- Failing endpoints: `METHOD /path -> STATUS`

### Console & Uncaught Errors
- Errors: X | Warnings: X
- Key stack traces / messages: ...

### Recommended Fix
1. ...
```

See [browser-context](../browser-context/SKILL.md) for backend selection.
