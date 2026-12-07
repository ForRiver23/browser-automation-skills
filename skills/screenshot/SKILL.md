---
name: screenshot
description: >-
  Capture visual screenshots of the current page, a specific URL, an individual
  element, full scrollable pages, or responsive/dark-mode viewports. Use when
  the user wants to see how a page looks, preview a layout, capture a visual
  snapshot, or compare against a reference mockup. Don't use for video
  recordings (use record) or full QA reports (use test).
---

# Screenshot

Capture clean visual snapshots of web pages across viewports, themes, or specific elements.

## Capture Modes

Choose the mode that matches the request (see [browser-context](../browser-context/SKILL.md) for backend selection):

### 1. Current Viewport or Specific URL
- **Antigravity Built-in**: Delegate to `browser` subagent to open the URL (if specified), wait for main content, and capture a screenshot.
- **Chrome DevTools MCP**: `navigate_page` (if URL given) -> wait briefly for render stability -> `take_screenshot`.
- **Playwright CLI**: `python3 scripts/browser.py screenshot [url] -o page.png` (automatically hides the control overlay unless `--with-overlay` is passed).

### 2. Full Page
- **Playwright CLI**: `python3 scripts/browser.py screenshot [url] --full -o full.png`.
- **MCP / Built-in**: Use full-page screenshot option if supported, or capture viewport-by-viewport while scrolling.

### 3. Single Element
- Capture a snapshot first (`take_snapshot` / `scripts/browser.py snapshot`), then target the element:
  - **Chrome DevTools MCP**: `take_screenshot` with element `uid`.
  - **Playwright CLI**: `python3 scripts/browser.py screenshot --ref e1 -o component.png` (or `--selector ".hero"`).

### 4. Responsive & Theme Matrix
Common viewport presets (`scripts/browser.py emulate --preset <name>` or `resize_page`):
- **Mobile**: `390×844` (`mobile` / `iphone`) or `375×667` (`mobile-sm`)
- **Tablet**: `768×1024` (`tablet`)
- **Desktop**: `1440×900` (`desktop`) or `1920×1080` (`desktop-hd`)
- **Color Scheme**: `scripts/browser.py emulate --color-scheme dark` (or `light`) before capturing to verify dark-mode styling.

### 5. Reference Mockup Comparison (Antigravity)
- Stage the expected mockup image at `<ArtifactDir>/browser_sandbox/references/<filename>` and pass that full path in the `browser` subagent prompt so it can inspect the reference side-by-side.

## Verification

1. Always inspect the resulting image file (`view_file` / `read_file`) before reporting success.
2. Confirm no broken images, clipped modals, or half-loaded skeleton states appear in the capture.
3. On Antigravity, cross-check the latest screenshot path against `BROWSER_HOST_FACTS`.
