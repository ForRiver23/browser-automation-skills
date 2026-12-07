---
trigger: model_decision
description: Guardrails and verification discipline for browser automation tasks across Antigravity's built-in browser subagent, Chrome DevTools MCP, and Playwright CDP CLI.
---

# Browser Automation Guardrails

Apply these rules whenever driving, inspecting, or verifying a live web page or web application:

1. **Observe -> Act -> Verify**: Capture a snapshot (`take_snapshot` / `scripts/browser.py snapshot`) or screenshot before interacting, and verify the resulting state via a fresh screenshot after mutating actions.
2. **Prefer Structured Element References over Raw Coordinates**: Target interactive elements by snapshot `uid` (Chrome DevTools MCP) or `--ref` / CSS selector (`scripts/browser.py`) whenever available; fall back to pixel coordinates only for canvas/WebGL or unlabeled targets.
3. **Verify Evidence Independently**: Treat browser subagent text replies as unverified claims until confirmed by inspecting screenshots (`view_file` / `read_file`) and host-verified origin facts (`BROWSER_HOST_FACTS`). Never claim a page rendered or an action succeeded without visual or DOM confirmation.
4. **Reuse Active Sessions Carefully**: On Antigravity, delegate via `invoke_subagent` (`TypeName: "browser"`, `Model: "flash"`) or `/browser`. Leave idle browser subagents open and resume them with `send_message` for follow-ups on the same site/flow; spawn a new subagent only for unrelated tasks.
5. **Human Handoff & Strict Safety**:
   - Pause and ask the user to complete sign-in, 2FA, MFA, or payment steps (`BLOCKED / PAYMENT_REQUIRED`), then resume the same browser session.
   - Never solve, click through, or bypass CAPTCHAs, anti-bot gates, or proof-of-work challenges.
   - Never inflate engagement metrics, submit fake reviews, or bypass access controls.
6. **File Staging & Permissions**:
   - In Antigravity's built-in browser sandbox, stage local uploads in `<ArtifactDir>/browser_sandbox/uploads/<filename>` (pass bare filename) and visual reference files in `<ArtifactDir>/browser_sandbox/references/<filename>`.
   - Respect Browser Actuation Rules (`execute_url` / `download_url`), per-port `localhost` isolation, and the Chrome DevTools MCP JavaScript Execution Policy (`evaluate_script`).
7. **User Takeover Awareness**: When using `scripts/browser.py` in locked mode, honor `stopped_by_user` immediately and stop issuing further actions until the user instructs otherwise.
