---
name: test
description: >-
  Run structured automated QA checks and end-to-end browser test flows with
  before/after screenshot verification, responsive checks, console/network
  validation, and PASS/WARN/FAIL reports. Use only when explicitly invoked via
  /test. Don't use for ad-hoc page visits (use navigate) or isolated bug
  debugging (use debug).
disable-model-invocation: true
---

# Test

Run automated browser QA checks and produce an evidence-backed `PASS` / `WARN` / `FAIL` report.

## Usage

```text
/test https://example.com
/test http://localhost:3000 Verify signup form validation and checkout flow
```

## Workflows

### 1. General Health Check (URL only)
1. **Navigation**: Open the target URL and verify status/title.
2. **Visual & Snapshot**: Capture a screenshot and accessibility snapshot (`take_snapshot` / `scripts/browser.py snapshot`).
3. **Responsive Matrix**: Check Mobile (`390×844`), Tablet (`768×1024`), and Desktop (`1440×900` or `1920×1080`). On Antigravity App (`v2.30+` personal accounts), independent viewport checks may run in parallel `browser` subagents.
4. **Network**: Flag 4xx/5xx responses and failed/CORS requests (`list_network_requests` / `browser.py network --failed`).
5. **Console**: Flag JS errors and uncaught exceptions (`list_console_messages` / `browser.py console --errors`).
6. **Quick Accessibility & Perf**: Run `a11y` and `perf` (or `lighthouse_audit` when using Chrome DevTools MCP).

### 2. Specific End-to-End Flow (URL + Test Description)
For each step in the flow:
1. Capture a **BEFORE** snapshot/screenshot.
2. Execute the step using structured `uid`/`ref` locators (or delegate to `browser` subagent; reuse the same subagent via `send_message` across steps).
3. Capture an **AFTER** screenshot and inspect it directly (`view_file` / `read_file`).
4. Assert the expected outcome against visible UI + DOM/network/console state, and cross-check `BROWSER_HOST_FACTS` when using Antigravity's built-in browser subagent.

### 3. Visual Regression Against a Mockup (Antigravity)
- Stage the expected reference screenshot in `<ArtifactDir>/browser_sandbox/references/<filename>` before delegating to the `browser` subagent so it can inspect both expected and actual visuals.

## Report Format

```markdown
## Test Report: {URL}
**Timestamp**: {ISO-8601} | **Backend**: {Built-in / Chrome DevTools MCP / Playwright CLI}

| Check | Status | Details / Evidence |
|-------|--------|--------------------|
| Page Load | PASS | ... |
| Visual / Responsive | WARN | ... |
| Flow Assertions | PASS | ... |
| Network | FAIL | ... |
| Console | PASS | ... |
| Accessibility | WARN | ... |

### Failures & Follow-ups
1. ...
```

See [browser-context](../browser-context/SKILL.md) for backend details.
