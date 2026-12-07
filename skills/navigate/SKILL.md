---
name: navigate
description: >-
  Open a URL, switch or manage browser tabs, wait for page rendering, and
  summarize page content with visual verification. Use when the user asks to
  open, visit, go to, load, or preview a website or localhost URL. Don't use
  for structured data scraping (use scrape), interactive form flows (use
  interact), error inspection (use debug), or Lighthouse/performance checks
  (use audit).
---

# Navigate

Open a target URL in the browser, verify that it loaded cleanly, and summarize what is rendered.

## Workflow

1. **Select backend** per [browser-context](../browser-context/SKILL.md):
   - **Antigravity Built-in**: Call `invoke_subagent` (`TypeName: "browser"`, `Model: "flash"`) with the target URL and clear completion criteria (page title, rendered content summary, screenshot).
   - **Chrome DevTools MCP**: Call `navigate_page` (or `new_page` for a separate tab), `wait_for` if the page is a JS-heavy SPA, then `take_snapshot` and `take_screenshot`.
   - **Playwright CLI**: Run `python3 scripts/browser.py navigate <url> --wait domcontentloaded`, then `snapshot --interactive` (or `text`) and `screenshot`.
2. **Verify visually**: Inspect the captured screenshot (and `BROWSER_HOST_FACTS` when using Antigravity's browser subagent) to confirm the page rendered instead of a blank screen, error page, or redirect wall.
3. **Scroll if needed**: If key content sits below the fold, scroll down and capture an additional snapshot or screenshot.
4. **Report**: Share the final URL, page title, key visible content, and any redirects or load issues.

## Handling Blocks & Edge Cases

- **Allowlist / Browser Actuation Rules**: If the browser subagent pauses for site approval or reports an origin blocked/declined, report it clearly to the user—never attempt to bypass origin blocks.
- **Sign-in / 2FA / CAPTCHA**: Pause and ask the user to sign in or complete the challenge directly in the browser, then resume the same session (`send_message` on Antigravity) once ready.
- **Multi-tab workflows**: Use `list_pages` / `select_page` (MCP) or `scripts/browser.py tabs list|new|select|close` (CLI) to avoid clobbering unrelated tabs.
- **Localhost URLs**: Remember per-port isolation in Antigravity (`localhost:3000` is distinct from `localhost:8080`). Start local dev servers before navigating.
