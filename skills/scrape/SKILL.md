---
name: scrape
description: >-
  Extract structured data, tables, lists, cards, links, or clean text from web
  pages, including paginated and infinite-scroll views. Use when the user wants
  to collect, parse, or export data from a live website into JSON, CSV, or
  Markdown. Don't use for simply opening/reading a single page (use navigate),
  filling forms (use interact), or diagnosing errors (use debug).
---

# Scrape

Extract clean, structured data from live rendered web pages (including client-rendered SPAs).

## Choosing an Extraction Method

| Method | Best For | Commands / Tools |
|--------|----------|------------------|
| Accessibility Snapshot | Structured links, controls, headings, cards | `take_snapshot` (MCP) / `browser.py snapshot --format json` |
| Scoped Visible Text | Articles, readable copy without markup noise | `browser.py text --selector "main"` |
| Scoped DOM / HTML | Complex tables, nested attributes, metadata | `browser.py dom --selector "table" --max-chars 30000` |
| Structured JS Extraction | Fast tabular/card extraction to JSON | `evaluate_script` (MCP, subject to JS policy) / `browser.py eval "<js>"` |

## Workflows

### 1. Structured Page Extraction
1. Navigate to the URL and wait until target content is visible (`wait_for` / `browser.py wait --selector "..."`).
2. Extract only the relevant container rather than dumping the entire document HTML.
3. Normalize whitespace, deduplicate items, and format as requested (JSON, CSV, or Markdown table).

### 2. Pagination & Infinite Scroll
- **Pagination**: Extract page 1 -> find the Next link/button in the snapshot (`uid`/`ref`) -> click -> wait for content update -> repeat up to the requested page limit.
- **Infinite Scroll**: Capture initial item count -> scroll down (`browser.py scroll down 1200`) -> wait for new items -> stop once item count stabilizes or the target limit is reached.
- **Multi-URL Parallelism (Antigravity App `v2.30+`)**: For independent public URLs, you may launch parallel `browser` subagents to speed up extraction across separate tabs.

### 3. Saving Large Outputs
- Write datasets exceeding ~50 rows directly to a file (`.json` or `.csv`) and show a small preview plus row count in chat.

## Boundaries

- Respect Browser Actuation Rules, site access prompts, and login walls; never bypass CAPTCHAs or bot challenges.
- Prefer direct HTTP/API tools if the user explicitly asks for a public JSON API or static documentation page that doesn't require browser rendering.

See [browser-context](../browser-context/SKILL.md) for backend details.
