---
name: audit
description: >-
  Audit web page performance, Core Web Vitals (TTFB, FCP, LCP, CLS), Lighthouse
  scores, memory/DOM metrics, and accessibility compliance under desktop or
  throttled mobile/Slow-3G conditions. Use when the user asks to profile page
  speed, run a Lighthouse or a11y audit, or find performance bottlenecks. Don't
  use for functional bug debugging (use debug) or E2E flow testing (use test).
---

# Audit

Profile web page performance, Core Web Vitals, resource weight, and accessibility using Antigravity's Chrome DevTools MCP or the Playwright CDP CLI.

## Capabilities by Backend

| Audit Check | Chrome DevTools MCP (`/browser`) | Playwright CDP CLI (`scripts/browser.py`) |
|-------------|----------------------------------|-------------------------------------------|
| Lighthouse Categories | `lighthouse_audit` (Perf, A11y, Best Practices, SEO) | Combine `perf`, `a11y`, `network`, `console` |
| Performance Trace | `performance_start_trace` -> `performance_stop_trace` -> `performance_analyze_insight` | `perf --reload` (Navigation/Paint timing, CLS, slowest resources, CDP metrics) |
| Accessibility | `lighthouse_audit` + `take_snapshot` | `a11y` (lang, title, alt, form labels, empty links/buttons, headings, duplicate IDs, landmarks) |
| Memory / Heap | `take_heapsnapshot` | `perf` (`JSHeapUsedSize`, `JSHeapTotalSize`, `Nodes`, `LayoutCount`) |
| Throttled Profile | `emulate` (Slow 3G, CPU 4x) + `resize_page` | `emulate --preset mobile --network slow-3g --cpu 4` (reset with `emulate --reset`) |

> **Antigravity Note**: Built-in side-panel browser sessions focus on visual/functional verification without arbitrary DevTools tracing. For full Lighthouse audits, performance traces, and heap snapshots in Antigravity, run via Chrome DevTools MCP (`/browser` in CLI, IDE, or enterprise) or `scripts/browser.py`.

## Workflow

1. **Baseline Capture**: Navigate to the URL and verify the page loads cleanly (`screenshot`).
2. **Performance Audit**:
   - **MCP**: Run `performance_start_trace` (with reload) and `performance_analyze_insight`, plus `lighthouse_audit`.
   - **CLI**: Run `python3 scripts/browser.py perf --reload`.
3. **Accessibility Audit**:
   - **MCP**: Review `lighthouse_audit` accessibility findings and `take_snapshot` accessible names.
   - **CLI**: Run `python3 scripts/browser.py a11y`.
4. **Throttled Mobile Check (Optional)**:
   - Apply mobile viewport + `slow-3g` network + `4x` CPU throttling -> re-run `perf --reload` -> `emulate --reset`.
5. **Prioritize Findings**: Rank bottlenecks by user impact (blocking scripts, oversized assets, CLS shifts, missing labels/alt text).

## Report Template

```markdown
## Audit Report: {URL}

### Performance & Core Web Vitals
| Metric | Value | Status |
|--------|-------|--------|
| TTFB | X ms | PASS / WARN / FAIL |
| FCP / LCP | X ms | PASS / WARN / FAIL |
| CLS | X | PASS / WARN / FAIL |
| Total Resources / Transfer | X / Y KB | ... |

### Accessibility
- Errors: X | Warnings: X
- Key issues: ...

### Top Optimizations
1. ...
```

See [browser-context](../browser-context/SKILL.md) for backend details.
