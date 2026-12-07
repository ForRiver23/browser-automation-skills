#!/usr/bin/env python3
"""
Browser automation CLI adapter (v2.0) — unified CDP backend for AI coding agents.
Controls an existing Google Chrome instance via Chrome DevTools Protocol (CDP),
mirroring Google Antigravity 2.x capabilities (accessibility snapshots & element refs,
multi-tab control, live cursor & Stop takeover pill, DevTools perf/a11y/emulation,
screencast recording, and batch execution).

浏览器自动化 CLI 适配器 (v2.0) — 面向 AI 编码助手的统一 CDP 后端。
通过 Chrome DevTools Protocol (CDP) 控制已有的 Google Chrome 实例（无自动化检测横幅），
对齐最新 Antigravity 2.x 能力：无障碍快照与元素引用、多标签页管理、动态光标与接管停止浮窗、
性能与可访问性审计、网络/CPU 模拟、录屏及批处理执行。

=== Setup / 初始设置 ===

Step 1: Start Chrome with remote debugging enabled / 启动 Chrome 并启用远程调试:

  Windows:
    chrome.exe --remote-debugging-port=9222

  macOS:
    /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222

  Linux:
    google-chrome --remote-debugging-port=9222

  Note: On Antigravity IDE / CLI with Chrome v144+, `/browser` uses Chrome DevTools MCP
  and connects via chrome://inspect/#remote-debugging ("Allow remote debugging for this
  browser instance") without needing --remote-debugging-port=9222. This Playwright CDP
  script uses the standard CDP HTTP endpoint (default http://localhost:9222).

Step 2: Install dependency / 安装依赖:
    pip install playwright
    (No `playwright install` needed — connects to your existing Chrome.)

Step 3: Inspect commands / 查看所有命令:
    python3 scripts/browser.py --help
"""

from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from typing import Any
from urllib.parse import urlparse, urlunparse

DEFAULT_CDP_ENDPOINT = os.environ.get("BROWSER_CDP_ENDPOINT", "http://localhost:9222")
DEFAULT_TIMEOUT_MS = int(os.environ.get("BROWSER_TIMEOUT_MS", "30000"))

DEVICE_PRESETS: dict[str, dict[str, Any]] = {
    "mobile": {"width": 390, "height": 844},
    "mobile-sm": {"width": 375, "height": 667},
    "iphone": {"width": 390, "height": 844},
    "pixel": {"width": 412, "height": 915},
    "tablet": {"width": 768, "height": 1024},
    "desktop": {"width": 1440, "height": 900},
    "desktop-hd": {"width": 1920, "height": 1080},
}

NETWORK_PROFILES: dict[str, dict[str, Any]] = {
    "offline": {
        "offline": True,
        "latency": 0,
        "downloadThroughput": 0,
        "uploadThroughput": 0,
    },
    "slow-3g": {
        "offline": False,
        "latency": 400,
        "downloadThroughput": int(500 * 1024 / 8),
        "uploadThroughput": int(500 * 1024 / 8),
    },
    "fast-3g": {
        "offline": False,
        "latency": 150,
        "downloadThroughput": int(1.6 * 1024 * 1024 / 8),
        "uploadThroughput": int(750 * 1024 / 8),
    },
    "4g": {
        "offline": False,
        "latency": 40,
        "downloadThroughput": int(9 * 1024 * 1024 / 8),
        "uploadThroughput": int(3 * 1024 * 1024 / 8),
    },
    "reset": {
        "offline": False,
        "latency": 0,
        "downloadThroughput": -1,
        "uploadThroughput": -1,
    },
}


def emit_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def resolve_cdp_candidates(endpoint: str) -> list[str]:
    """Return CDP endpoint plus 127.0.0.1 fallback when localhost is used.
    Avoids IPv6 (::1) vs IPv4 bind mismatches on Chrome 145+."""
    candidates = [endpoint]
    parsed = urlparse(endpoint)
    if parsed.hostname == "localhost":
        netloc = f"127.0.0.1:{parsed.port}" if parsed.port else "127.0.0.1"
        fallback = urlunparse(parsed._replace(netloc=netloc))
        if fallback not in candidates:
            candidates.append(fallback)
    return candidates


def _import_playwright():
    try:
        from playwright.async_api import async_playwright
        return async_playwright
    except ImportError:
        print("ERROR: playwright not installed.", file=sys.stderr)
        print("  Install: pip install playwright", file=sys.stderr)
        print(
            "  Note: No need to run 'playwright install' — connects to your existing Chrome.",
            file=sys.stderr,
        )
        print("", file=sys.stderr)
        print("ERROR: 未安装 playwright。", file=sys.stderr)
        print("  安装: pip install playwright", file=sys.stderr)
        print(
            "  注意: 无需运行 'playwright install' — 连接你已有的 Chrome，不使用 Playwright 自带浏览器。",
            file=sys.stderr,
        )
        sys.exit(1)


@asynccontextmanager
async def connect_browser(cdp_endpoint: str, timeout_ms: int = DEFAULT_TIMEOUT_MS):
    """Connect to an existing Chrome instance over CDP and clean up Playwright on exit."""
    async_playwright = _import_playwright()
    p = await async_playwright().start()
    last_error: Exception | None = None
    connected_endpoint = cdp_endpoint
    browser = None
    try:
        for candidate in resolve_cdp_candidates(cdp_endpoint):
            try:
                browser = await p.chromium.connect_over_cdp(candidate, timeout=timeout_ms)
                connected_endpoint = candidate
                break
            except Exception as exc:
                last_error = exc
        if browser is None:
            print(f"ERROR: Cannot connect to Chrome at {cdp_endpoint}", file=sys.stderr)
            if last_error:
                print(f"  {last_error}", file=sys.stderr)
            print("", file=sys.stderr)
            print("Start Chrome with remote debugging enabled:", file=sys.stderr)
            print("  Windows: chrome.exe --remote-debugging-port=9222", file=sys.stderr)
            print(
                "  macOS:   /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222",
                file=sys.stderr,
            )
            print("  Linux:   google-chrome --remote-debugging-port=9222", file=sys.stderr)
            print("", file=sys.stderr)
            print(f"ERROR: 无法连接到 Chrome ({cdp_endpoint})", file=sys.stderr)
            print("请确保 Chrome 已开启远程调试端口 (--remote-debugging-port=9222)。", file=sys.stderr)
            sys.exit(1)
        yield browser, connected_endpoint
    finally:
        # Stopping the Playwright driver closes the CDP websocket without closing Chrome.
        try:
            await p.stop()
        except Exception:
            pass


async def get_context(browser):
    if browser.contexts:
        return browser.contexts[0]
    return await browser.new_context()


async def get_page(browser, tab_index: int | None = None, create_new: bool = False):
    """Get a specific tab by index, create a new tab, or return the active/latest page."""
    context = await get_context(browser)
    if create_new:
        return await context.new_page()

    pages = context.pages
    if not pages:
        return await context.new_page()

    if tab_index is not None:
        if tab_index < 0 or tab_index >= len(pages):
            raise ValueError(
                f"Tab index {tab_index} out of range (0..{len(pages) - 1})"
            )
        return pages[tab_index]

    return pages[-1]


# ---------------------------------------------------------------------------
# Antigravity 2.x style visual control overlay, animated cursor & Stop pill
# ---------------------------------------------------------------------------

OVERLAY_INSTALL_JS = """({ blockInput, label }) => {
    const existing = document.getElementById('__browser_automation_overlay');
    if (existing) {
        const actionEl = document.getElementById('__ba_action');
        if (actionEl && label) actionEl.textContent = label;
        const shield = document.getElementById('__ba_shield');
        if (shield) {
            shield.style.display = blockInput ? 'block' : 'none';
            shield.style.pointerEvents = blockInput ? 'auto' : 'none';
        }
        window.__browser_automation_stopped = false;
        return;
    }

    const root = document.createElement('div');
    root.id = '__browser_automation_overlay';
    root.setAttribute('data-ba-internal', 'true');
    root.style.cssText = `
        position: fixed; inset: 0; z-index: 2147483646;
        pointer-events: none;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    `;

    // Optional strict input-blocking shield (disabled temporarily during programmatic clicks)
    const shield = document.createElement('div');
    shield.id = '__ba_shield';
    shield.style.cssText = `
        position: fixed; inset: 0;
        background: rgba(15, 23, 42, 0.18);
        cursor: not-allowed;
        display: ${blockInput ? 'block' : 'none'};
        pointer-events: ${blockInput ? 'auto' : 'none'};
    `;
    const swallow = (e) => {
        if (e.target && e.target.closest && e.target.closest('#__ba_pill')) return;
        e.preventDefault();
        e.stopPropagation();
    };
    shield.addEventListener('mousedown', swallow, true);
    shield.addEventListener('click', swallow, true);
    shield.addEventListener('wheel', swallow, { capture: true, passive: false });
    root.appendChild(shield);

    // Pulsing Antigravity-style viewport glow border
    const border = document.createElement('div');
    border.id = '__ba_border';
    border.style.cssText = `
        position: fixed; inset: 0;
        border: 3px solid rgba(59, 130, 246, 0.85);
        box-shadow: inset 0 0 24px rgba(59, 130, 246, 0.22);
        pointer-events: none;
        animation: __ba_pulse 2s ease-in-out infinite;
    `;
    root.appendChild(border);

    // Live animated cursor indicator
    const cursor = document.createElement('div');
    cursor.id = '__ba_cursor';
    cursor.style.cssText = `
        position: fixed; left: 0; top: 0;
        width: 22px; height: 22px;
        transform: translate(-100px, -100px);
        transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.15s ease;
        pointer-events: none; z-index: 2147483647; opacity: 0;
    `;
    cursor.innerHTML = `
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
            <path d="M4 3L19 12L12 13.8L9.2 20.5L4 3Z" fill="#3B82F6" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/>
        </svg>
    `;
    root.appendChild(cursor);

    // Compact bottom-center floating control pill (non-obstructive)
    const pill = document.createElement('div');
    pill.id = '__ba_pill';
    pill.style.cssText = `
        position: fixed; left: 50%; bottom: 18px;
        transform: translateX(-50%);
        pointer-events: auto;
        z-index: 2147483647;
        display: flex; align-items: center; gap: 12px;
        background: rgba(15, 23, 42, 0.92);
        border: 1px solid rgba(59, 130, 246, 0.55);
        border-radius: 9999px;
        padding: 8px 14px 8px 16px;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
        backdrop-filter: blur(10px);
        color: #F8FAFC; font-size: 13px; line-height: 1.2;
        user-select: none;
    `;

    const dot = document.createElement('span');
    dot.style.cssText = `
        width: 9px; height: 9px; border-radius: 50%;
        background: #38BDF8;
        box-shadow: 0 0 8px #38BDF8;
        animation: __ba_dot 1.4s ease-in-out infinite;
        flex-shrink: 0;
    `;
    pill.appendChild(dot);

    const textWrap = document.createElement('div');
    textWrap.style.cssText = 'display: flex; flex-direction: column; gap: 2px;';

    const title = document.createElement('div');
    title.textContent = 'AI is controlling this tab · AI 控制中';
    title.style.cssText = 'font-weight: 600; font-size: 12.5px; color: #F1F5F9;';
    textWrap.appendChild(title);

    const actionEl = document.createElement('div');
    actionEl.id = '__ba_action';
    actionEl.textContent = label || 'Active session / 自动化会话运行中';
    actionEl.style.cssText = 'font-size: 11px; color: #94A3B8; max-width: 280px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;';
    textWrap.appendChild(actionEl);
    pill.appendChild(textWrap);

    const stopBtn = document.createElement('button');
    stopBtn.id = '__ba_stop_btn';
    stopBtn.type = 'button';
    stopBtn.textContent = '⏹ Stop / 接管';
    stopBtn.style.cssText = `
        background: rgba(239, 68, 68, 0.18);
        border: 1px solid rgba(239, 68, 68, 0.6);
        color: #FECACA;
        padding: 6px 12px;
        border-radius: 9999px;
        font-size: 12px; font-weight: 600;
        cursor: pointer; transition: all 0.15s ease;
    `;
    stopBtn.onmouseenter = () => {
        stopBtn.style.background = '#EF4444';
        stopBtn.style.color = '#FFFFFF';
    };
    stopBtn.onmouseleave = () => {
        stopBtn.style.background = 'rgba(239, 68, 68, 0.18)';
        stopBtn.style.color = '#FECACA';
    };
    stopBtn.onclick = (e) => {
        e.stopPropagation();
        const ov = document.getElementById('__browser_automation_overlay');
        if (ov) ov.remove();
        const st = document.getElementById('__ba_styles');
        if (st) st.remove();
        window.__browser_automation_stopped = true;
    };
    pill.appendChild(stopBtn);
    root.appendChild(pill);

    const style = document.createElement('style');
    style.id = '__ba_styles';
    style.textContent = `
        @keyframes __ba_pulse {
            0%, 100% { border-color: rgba(59, 130, 246, 0.85); }
            50% { border-color: rgba(14, 165, 233, 0.35); }
        }
        @keyframes __ba_dot {
            0%, 100% { transform: scale(0.85); opacity: 0.6; }
            50% { transform: scale(1.15); opacity: 1; }
        }
    `;
    (document.head || document.documentElement).appendChild(style);
    (document.body || document.documentElement).appendChild(root);
    window.__browser_automation_stopped = false;
}"""


async def set_input_lock(
    page,
    locked: bool,
    *,
    block_input: bool = False,
    label: str = "",
) -> None:
    """Install or remove the Antigravity-style live control overlay."""
    if locked:
        await page.evaluate(
            OVERLAY_INSTALL_JS,
            {"blockInput": block_input, "label": label},
        )
    else:
        await page.evaluate(
            """() => {
                const ov = document.getElementById('__browser_automation_overlay');
                if (ov) ov.remove();
                const st = document.getElementById('__ba_styles');
                if (st) st.remove();
                window.__browser_automation_stopped = false;
            }"""
        )


async def get_overlay_state(page) -> dict[str, bool]:
    try:
        return await page.evaluate(
            """() => ({
                locked: Boolean(document.getElementById('__browser_automation_overlay')),
                stopped_by_user: Boolean(window.__browser_automation_stopped)
            })"""
        )
    except Exception:
        return {"locked": False, "stopped_by_user": False}


async def check_user_stopped(page) -> bool:
    state = await get_overlay_state(page)
    return state["stopped_by_user"]


async def animate_cursor(page, x: float, y: float, label: str = "") -> None:
    """Move the live visual cursor if the Antigravity-style overlay is active."""
    try:
        await page.evaluate(
            """({ x, y, label }) => {
                const cursor = document.getElementById('__ba_cursor');
                if (cursor) {
                    cursor.style.opacity = '1';
                    cursor.style.transform = `translate(${x}px, ${y}px)`;
                }
                const actionEl = document.getElementById('__ba_action');
                if (actionEl && label) {
                    actionEl.textContent = label;
                }
            }""",
            {"x": x, "y": y, "label": label},
        )
    except Exception:
        pass


@asynccontextmanager
async def bypass_shield_temporarily(page):
    """Temporarily disable pointer interception on __ba_shield so programmatic clicks hit the page."""
    was_blocking = False
    try:
        was_blocking = await page.evaluate(
            """() => {
                const shield = document.getElementById('__ba_shield');
                if (shield && shield.style.pointerEvents === 'auto') {
                    shield.style.pointerEvents = 'none';
                    return true;
                }
                return false;
            }"""
        )
    except Exception:
        pass
    try:
        yield
    finally:
        if was_blocking:
            try:
                await page.evaluate(
                    """() => {
                        const shield = document.getElementById('__ba_shield');
                        if (shield) shield.style.pointerEvents = 'auto';
                    }"""
                )
            except Exception:
                pass


@asynccontextmanager
async def hide_overlay_temporarily(page, keep_visible: bool = False):
    """Hide the visual control overlay during screenshots unless --with-overlay is requested."""
    if keep_visible:
        yield
        return
    was_present = False
    try:
        was_present = await page.evaluate(
            """() => {
                const ov = document.getElementById('__browser_automation_overlay');
                if (ov && ov.style.display !== 'none') {
                    ov.style.display = 'none';
                    return true;
                }
                return false;
            }"""
        )
    except Exception:
        pass
    try:
        yield
    finally:
        if was_present:
            try:
                await page.evaluate(
                    """() => {
                        const ov = document.getElementById('__browser_automation_overlay');
                        if (ov) ov.style.display = '';
                    }"""
                )
            except Exception:
                pass


def abort_if_stopped() -> dict[str, Any]:
    return {
        "status": "stopped_by_user",
        "message": "User clicked Stop to take over browser control / 用户已点击停止并接管浏览器",
    }


# ---------------------------------------------------------------------------
# Accessibility / Interactive Snapshot & Element Locator Helpers
# ---------------------------------------------------------------------------

SNAPSHOT_JS = """({ interactiveOnly, maxElements }) => {
    const prev = document.querySelectorAll('[data-ba-ref]');
    for (const el of prev) el.removeAttribute('data-ba-ref');
    window.__ba_refs = {};

    const isVisible = (el) => {
        if (!el || el.closest('[data-ba-internal="true"]')) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const getAccessibleName = (el) => {
        const ariaLabel = el.getAttribute('aria-label');
        if (ariaLabel && ariaLabel.trim()) return ariaLabel.trim();

        const labelledBy = el.getAttribute('aria-labelledby');
        if (labelledBy) {
            const parts = labelledBy.split(/\\s+/).map(id => {
                const target = document.getElementById(id);
                return target ? (target.innerText || target.textContent || '').trim() : '';
            }).filter(Boolean);
            if (parts.length) return parts.join(' ');
        }

        if (el.id) {
            const labelEl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
            if (labelEl) {
                const txt = (labelEl.innerText || labelEl.textContent || '').trim();
                if (txt) return txt;
            }
        }
        const parentLabel = el.closest('label');
        if (parentLabel && parentLabel !== el) {
            const clone = parentLabel.cloneNode(true);
            for (const ctrl of clone.querySelectorAll('input,select,textarea,button')) ctrl.remove();
            const txt = (clone.textContent || '').trim();
            if (txt) return txt;
        }

        if (el.getAttribute('placeholder')) return el.getAttribute('placeholder').trim();
        if (el.getAttribute('title')) return el.getAttribute('title').trim();
        if (el.getAttribute('alt')) return el.getAttribute('alt').trim();

        const inner = (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
        return inner.slice(0, 120);
    };

    const inferRole = (el) => {
        const explicit = el.getAttribute('role');
        if (explicit) return explicit;
        const tag = el.tagName.toLowerCase();
        if (tag === 'a' && el.hasAttribute('href')) return 'link';
        if (tag === 'button') return 'button';
        if (tag === 'textarea') return 'textbox';
        if (tag === 'select') return 'combobox';
        if (tag === 'summary') return 'button';
        if (tag === 'input') {
            const t = (el.getAttribute('type') || 'text').toLowerCase();
            if (t === 'submit' || t === 'button' || t === 'reset') return 'button';
            if (t === 'checkbox') return 'checkbox';
            if (t === 'radio') return 'radio';
            if (t === 'search') return 'searchbox';
            if (t === 'file') return 'file-input';
            return 'textbox';
        }
        if (/^h[1-6]$/.test(tag)) return 'heading';
        return tag;
    };

    const interactiveSelector = [
        'a[href]', 'button', 'input:not([type="hidden"])', 'select', 'textarea',
        'summary', '[role="button"]', '[role="link"]', '[role="textbox"]',
        '[role="searchbox"]', '[role="checkbox"]', '[role="radio"]',
        '[role="combobox"]', '[role="tab"]', '[role="menuitem"]',
        '[role="switch"]', '[contenteditable="true"]', '[tabindex]:not([tabindex="-1"])'
    ].join(',');

    const structureSelector = interactiveSelector + ', h1, h2, h3, main, nav, form, [role="alert"], [role="dialog"]';
    const selector = interactiveOnly ? interactiveSelector : structureSelector;
    const nodes = Array.from(document.querySelectorAll(selector));

    const elements = [];
    let refCounter = 0;

    for (const el of nodes) {
        if (elements.length >= maxElements) break;
        if (!isVisible(el)) continue;

        const rect = el.getBoundingClientRect();
        const tag = el.tagName.toLowerCase();
        const role = inferRole(el);
        const name = getAccessibleName(el);
        const isInteractive = el.matches(interactiveSelector);

        const item = {
            role,
            tag,
            name,
            x: Math.round(rect.left + rect.width / 2),
            y: Math.round(rect.top + rect.height / 2),
            bbox: {
                x: Math.round(rect.left),
                y: Math.round(rect.top),
                width: Math.round(rect.width),
                height: Math.round(rect.height),
            },
            in_viewport: rect.bottom >= 0 && rect.right >= 0 && rect.top <= window.innerHeight && rect.left <= window.innerWidth,
        };

        if (isInteractive) {
            refCounter += 1;
            const ref = `e${refCounter}`;
            el.setAttribute('data-ba-ref', ref);
            window.__ba_refs[ref] = el;
            item.ref = ref;
        }

        if (tag === 'input' || tag === 'textarea' || tag === 'select') {
            const inputType = (el.getAttribute('type') || '').toLowerCase();
            if (inputType) item.type = inputType;
            if (inputType === 'password') {
                item.value = el.value ? '***' : '';
            } else if (inputType === 'checkbox' || inputType === 'radio') {
                item.checked = Boolean(el.checked);
            } else if (tag === 'select') {
                const selected = el.options[el.selectedIndex];
                item.value = el.value;
                item.selected_label = selected ? selected.text : '';
                item.options = Array.from(el.options).slice(0, 20).map(o => ({
                    value: o.value,
                    label: o.text.trim(),
                }));
            } else {
                item.value = (el.value || '').slice(0, 120);
            }
            if (el.disabled) item.disabled = true;
            if (el.required) item.required = true;
        } else if (tag === 'a' && el.getAttribute('href')) {
            item.href = el.getAttribute('href');
        } else if (el.disabled || el.getAttribute('aria-disabled') === 'true') {
            item.disabled = true;
        }

        elements.push(item);
    }

    return {
        url: window.location.href,
        title: document.title,
        viewport: { width: window.innerWidth, height: window.innerHeight },
        scroll: {
            x: Math.round(window.scrollX),
            y: Math.round(window.scrollY),
            max_y: Math.max(0, document.documentElement.scrollHeight - window.innerHeight),
        },
        total_matched: nodes.length,
        element_count: elements.length,
        elements,
    };
}"""


def format_snapshot_text(data: dict[str, Any]) -> str:
    lines = [
        f"Page: {data.get('title', '')}",
        f"URL: {data.get('url', '')}",
        (
            f"Viewport: {data['viewport']['width']}x{data['viewport']['height']} | "
            f"ScrollY: {data['scroll']['y']}/{data['scroll']['max_y']} | "
            f"Elements: {data['element_count']}"
        ),
        "",
    ]
    for item in data.get("elements", []):
        ref_prefix = f"[{item['ref']}] " if item.get("ref") else "     "
        role = item.get("role", item.get("tag", ""))
        name = item.get("name", "")
        extras: list[str] = []
        if item.get("type"):
            extras.append(f"type={item['type']}")
        if "value" in item and item["value"] != "":
            extras.append(f"value={json.dumps(item['value'], ensure_ascii=False)}")
        if "checked" in item:
            extras.append(f"checked={str(item['checked']).lower()}")
        if item.get("disabled"):
            extras.append("disabled")
        if item.get("href"):
            extras.append(f"href={item['href'][:80]}")
        coords = f"@({item['x']},{item['y']})"
        extra_str = f" ({', '.join(extras)})" if extras else ""
        lines.append(f"{ref_prefix}{role} {json.dumps(name, ensure_ascii=False)}{extra_str} {coords}")
    return "\n".join(lines)


def _selector_for_target(ref: str | None, selector: str | None) -> str:
    if ref:
        clean_ref = ref.lstrip("@")
        return f'[data-ba-ref="{clean_ref}"]'
    if selector:
        return selector
    raise ValueError("Specify either --ref, --selector, or coordinates.")


async def resolve_target_center(page, ref: str | None, selector: str | None) -> tuple[float, float] | None:
    try:
        loc = page.locator(_selector_for_target(ref, selector)).first
        box = await loc.bounding_box()
        if box:
            return (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Command Implementations
# ---------------------------------------------------------------------------

async def cmd_status(page, browser, endpoint: str, args) -> dict[str, Any]:
    context = await get_context(browser)
    pages = context.pages
    active_idx = pages.index(page) if page in pages else 0
    overlay = await get_overlay_state(page)
    return {
        "status": "connected",
        "cdp": endpoint,
        "tab_index": active_idx,
        "tab_count": len(pages),
        "url": page.url,
        "title": await page.title(),
        "viewport": page.viewport_size,
        "overlay": overlay,
    }


async def cmd_tabs(page, browser, endpoint: str, args) -> dict[str, Any]:
    context = await get_context(browser)
    action = args.action or "list"

    if action == "list":
        tabs = []
        for idx, p in enumerate(context.pages):
            try:
                title = await p.title()
            except Exception:
                title = ""
            tabs.append({"index": idx, "url": p.url, "title": title})
        return {"status": "ok", "count": len(tabs), "tabs": tabs}

    if action == "new":
        new_page = await context.new_page()
        if args.url:
            await new_page.goto(args.url, wait_until="domcontentloaded", timeout=args.timeout)
        idx = context.pages.index(new_page)
        return {
            "status": "ok",
            "action": "new",
            "index": idx,
            "url": new_page.url,
            "title": await new_page.title(),
        }

    if action == "select":
        if args.index is None:
            raise ValueError("tabs select requires --index <N>")
        target = await get_page(browser, tab_index=args.index)
        await target.bring_to_front()
        return {
            "status": "ok",
            "action": "select",
            "index": args.index,
            "url": target.url,
            "title": await target.title(),
        }

    if action == "close":
        target = await get_page(browser, tab_index=args.index)
        closed_url = target.url
        await target.close()
        return {
            "status": "ok",
            "action": "close",
            "closed_url": closed_url,
            "remaining_tabs": len(context.pages),
        }

    raise ValueError(f"Unknown tabs action: {action}")


async def cmd_navigate(page, browser, endpoint: str, args) -> dict[str, Any]:
    target = await get_page(browser, create_new=True) if getattr(args, "new_tab", False) else page
    wait_until = getattr(args, "wait", "domcontentloaded") or "domcontentloaded"
    await target.goto(args.url, wait_until=wait_until, timeout=args.timeout)
    return {
        "status": "ok",
        "url": target.url,
        "title": await target.title(),
    }


async def _navigate_history(page, direction: str, wait_until: str, timeout: int) -> dict[str, Any]:
    cdp = await page.context.new_cdp_session(page)
    try:
        hist = await cdp.send("Page.getNavigationHistory")
        cur_idx = hist["currentIndex"]
        entries = hist["entries"]
        target_idx = cur_idx - 1 if direction == "back" else cur_idx + 1
        if target_idx < 0 or target_idx >= len(entries):
            cur = entries[cur_idx]
            return {
                "status": "ok",
                "action": direction,
                "changed": False,
                "url": cur["url"],
                "title": cur.get("title", ""),
            }

        entry = entries[target_idx]
        await cdp.send("Page.navigateToHistoryEntry", {"entryId": entry["id"]})
        url, title = entry["url"], entry.get("title", "")

        deadline = time.monotonic() + (timeout / 1000.0)
        while time.monotonic() < deadline:
            try:
                updated = await cdp.send("Page.getNavigationHistory")
                if updated["currentIndex"] == target_idx:
                    cur = updated["entries"][target_idx]
                    url = cur["url"]
                    title = cur.get("title", title)
                    break
            except Exception:
                # Chrome BFCache RenderFrameHost swaps detach the old CDP session once committed.
                await asyncio.sleep(0.1)
                break
            await asyncio.sleep(0.05)

        return {
            "status": "ok",
            "action": direction,
            "changed": True,
            "url": url,
            "title": title,
        }
    finally:
        try:
            await cdp.detach()
        except Exception:
            pass


async def cmd_back(page, browser, endpoint: str, args) -> dict[str, Any]:
    return await _navigate_history(page, "back", args.wait, args.timeout)


async def cmd_forward(page, browser, endpoint: str, args) -> dict[str, Any]:
    return await _navigate_history(page, "forward", args.wait, args.timeout)


async def cmd_reload(page, browser, endpoint: str, args) -> dict[str, Any]:
    await page.reload(wait_until=args.wait, timeout=args.timeout)
    return {"status": "ok", "action": "reload", "url": page.url, "title": await page.title()}


async def cmd_snapshot(page, browser, endpoint: str, args) -> dict[str, Any] | str:
    data = await page.evaluate(
        SNAPSHOT_JS,
        {
            "interactiveOnly": getattr(args, "interactive", False),
            "maxElements": getattr(args, "max_elements", 150),
        },
    )
    if getattr(args, "format", "text") == "json":
        return {"status": "ok", **data}
    return format_snapshot_text(data)


async def cmd_screenshot(page, browser, endpoint: str, args) -> dict[str, Any]:
    if getattr(args, "url", None):
        await page.goto(args.url, wait_until="domcontentloaded", timeout=args.timeout)

    img_format = getattr(args, "format", "png") or "png"
    ext = "jpg" if img_format == "jpeg" else "png"
    output = args.output or f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
    shot_kwargs: dict[str, Any] = {"path": output, "type": img_format}
    if img_format == "jpeg" and getattr(args, "quality", None) is not None:
        shot_kwargs["quality"] = args.quality

    with_overlay = getattr(args, "with_overlay", False)
    async with hide_overlay_temporarily(page, keep_visible=with_overlay):
        ref = getattr(args, "ref", None)
        selector = getattr(args, "selector", None)
        if ref or selector:
            loc = page.locator(_selector_for_target(ref, selector)).first
            await loc.screenshot(**shot_kwargs)
        else:
            shot_kwargs["full_page"] = getattr(args, "full", False)
            await page.screenshot(**shot_kwargs)

    return {
        "status": "ok",
        "path": os.path.abspath(output),
        "url": page.url,
        "title": await page.title(),
    }


async def cmd_dom(page, browser, endpoint: str, args) -> str:
    selector = getattr(args, "selector", None)
    if selector:
        content = await page.locator(selector).first.inner_html(timeout=args.timeout)
    else:
        content = await page.content()
    max_chars = getattr(args, "max_chars", None)
    if max_chars and len(content) > max_chars:
        return content[:max_chars] + f"\n<!-- truncated to {max_chars} chars of {len(content)} -->"
    return content


async def cmd_text(page, browser, endpoint: str, args) -> str:
    selector = getattr(args, "selector", None) or "body"
    text = await page.inner_text(selector, timeout=args.timeout)
    max_chars = getattr(args, "max_chars", None)
    if max_chars and len(text) > max_chars:
        return text[:max_chars] + f"\n... [truncated to {max_chars} chars of {len(text)}]"
    return text


async def cmd_lock(page, browser, endpoint: str, args) -> dict[str, Any]:
    block_input = getattr(args, "block_input", False)
    label = getattr(args, "label", "") or ""
    await set_input_lock(page, True, block_input=block_input, label=label)
    return {
        "status": "ok",
        "input": "locked" if block_input else "active_overlay",
        "block_input": block_input,
        "note": "Antigravity-style control overlay active with Stop takeover button / 视觉控制浮窗与停止接管按钮已激活",
    }


async def cmd_unlock(page, browser, endpoint: str, args) -> dict[str, Any]:
    await set_input_lock(page, False)
    return {
        "status": "ok",
        "input": "unlocked",
        "note": "Control overlay removed and user input restored / 控制浮窗已移除，用户输入已恢复",
    }


async def cmd_click(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)
    coords = getattr(args, "coords", None) or []
    button = "right" if getattr(args, "right", False) else "left"
    click_count = 2 if getattr(args, "double", False) else 1
    delay = getattr(args, "delay", 0) or 0

    async with bypass_shield_temporarily(page):
        if ref or selector:
            target_sel = _selector_for_target(ref, selector)
            center = await resolve_target_center(page, ref, selector)
            if center:
                await animate_cursor(page, center[0], center[1], f"Click {ref or selector}")
            loc = page.locator(target_sel).first
            await loc.click(
                button=button,
                click_count=click_count,
                delay=delay,
                timeout=args.timeout,
                force=getattr(args, "force", False),
            )
            return {
                "status": "ok",
                "target": ref or selector,
                "button": button,
                "click_count": click_count,
            }

        if len(coords) == 2:
            x, y = coords[0], coords[1]
            await animate_cursor(page, x, y, f"Click ({int(x)}, {int(y)})")
            await page.mouse.click(x, y, button=button, click_count=click_count, delay=delay)
            return {
                "status": "ok",
                "clicked": [x, y],
                "button": button,
                "click_count": click_count,
            }

        raise ValueError("Provide either '<x> <y>', '--ref <id>', or '--selector <css>'.")


async def cmd_hover(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)
    coords = getattr(args, "coords", None) or []

    async with bypass_shield_temporarily(page):
        if ref or selector:
            center = await resolve_target_center(page, ref, selector)
            if center:
                await animate_cursor(page, center[0], center[1], f"Hover {ref or selector}")
            await page.locator(_selector_for_target(ref, selector)).first.hover(timeout=args.timeout)
            return {"status": "ok", "hovered": ref or selector}

        if len(coords) == 2:
            x, y = coords[0], coords[1]
            await animate_cursor(page, x, y, f"Hover ({int(x)}, {int(y)})")
            await page.mouse.move(x, y)
            return {"status": "ok", "hovered": [x, y]}

        raise ValueError("Provide either '<x> <y>', '--ref <id>', or '--selector <css>'.")


async def cmd_fill(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)
    target_sel = _selector_for_target(ref, selector)

    async with bypass_shield_temporarily(page):
        center = await resolve_target_center(page, ref, selector)
        if center:
            await animate_cursor(page, center[0], center[1], f"Fill {ref or selector}")
        await page.locator(target_sel).first.fill(args.value, timeout=args.timeout)
    return {"status": "ok", "target": ref or selector, "filled_length": len(args.value)}


async def cmd_type(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)
    delay = getattr(args, "delay", 0) or 0

    async with bypass_shield_temporarily(page):
        if ref or selector:
            loc = page.locator(_selector_for_target(ref, selector)).first
            center = await resolve_target_center(page, ref, selector)
            if center:
                await animate_cursor(page, center[0], center[1], f"Type into {ref or selector}")
            await loc.click(timeout=args.timeout)
            if getattr(args, "clear", False):
                await loc.fill("", timeout=args.timeout)
            await loc.press_sequentially(args.text, delay=delay, timeout=args.timeout)
        else:
            await page.keyboard.type(args.text, delay=delay)

        if getattr(args, "submit", False):
            await page.keyboard.press("Enter")

    return {"status": "ok", "typed": args.text, "submitted": bool(getattr(args, "submit", False))}


async def cmd_key(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()
    await page.keyboard.press(args.key_name)
    return {"status": "ok", "key": args.key_name}


async def cmd_select(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)
    loc = page.locator(_selector_for_target(ref, selector)).first
    async with bypass_shield_temporarily(page):
        if getattr(args, "by_label", False):
            selected = await loc.select_option(label=args.value, timeout=args.timeout)
        else:
            selected = await loc.select_option(value=args.value, timeout=args.timeout)
    return {"status": "ok", "target": ref or selector, "selected": selected}


async def cmd_drag(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    from_ref = getattr(args, "from_ref", None)
    to_ref = getattr(args, "to_ref", None)
    from_sel = getattr(args, "from_selector", None)
    to_sel = getattr(args, "to_selector", None)
    coords = getattr(args, "coords", None) or []

    async with bypass_shield_temporarily(page):
        if (from_ref or from_sel) and (to_ref or to_sel):
            src = page.locator(_selector_for_target(from_ref, from_sel)).first
            dst = page.locator(_selector_for_target(to_ref, to_sel)).first
            await src.drag_to(dst, timeout=args.timeout)
            return {
                "status": "ok",
                "from": from_ref or from_sel,
                "to": to_ref or to_sel,
            }

        if len(coords) == 4:
            x1, y1, x2, y2 = coords
            await animate_cursor(page, x1, y1, f"Drag ({int(x1)},{int(y1)}) -> ({int(x2)},{int(y2)})")
            await page.mouse.move(x1, y1)
            await page.mouse.down()
            await animate_cursor(page, x2, y2, f"Drop ({int(x2)},{int(y2)})")
            await page.mouse.move(x2, y2, steps=getattr(args, "steps", 10))
            await page.mouse.up()
            return {"status": "ok", "from": [x1, y1], "to": [x2, y2]}

        raise ValueError(
            "Provide either '<x1> <y1> <x2> <y2>' or '--from-ref/--from-selector' with '--to-ref/--to-selector'."
        )


async def cmd_scroll(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    direction = args.direction
    delta = args.amount or 500
    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None)

    if direction == "top":
        await page.evaluate("() => window.scrollTo({ top: 0, behavior: 'instant' })")
        return {"status": "ok", "direction": "top"}
    if direction == "bottom":
        await page.evaluate("() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' })")
        return {"status": "ok", "direction": "bottom"}

    dx, dy = 0, 0
    if direction == "down":
        dy = delta
    elif direction == "up":
        dy = -delta
    elif direction == "right":
        dx = delta
    elif direction == "left":
        dx = -delta

    async with bypass_shield_temporarily(page):
        if ref or selector:
            center = await resolve_target_center(page, ref, selector)
            if center:
                await page.mouse.move(center[0], center[1])
        await page.mouse.wheel(dx, dy)

    return {"status": "ok", "direction": direction, "amount": delta}


async def cmd_upload(page, browser, endpoint: str, args) -> dict[str, Any]:
    if await check_user_stopped(page):
        return abort_if_stopped()

    files = [os.path.abspath(f) for f in args.files]
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        raise FileNotFoundError(f"Upload file(s) not found: {missing}")

    ref = getattr(args, "ref", None)
    selector = getattr(args, "selector", None) or 'input[type="file"]'
    loc = page.locator(_selector_for_target(ref, selector)).first
    await loc.set_input_files(files, timeout=args.timeout)
    return {"status": "ok", "target": ref or selector, "files": files}


async def cmd_wait(page, browser, endpoint: str, args) -> dict[str, Any]:
    if getattr(args, "text", None):
        await page.get_by_text(args.text).first.wait_for(state="visible", timeout=args.timeout)
        return {"status": "ok", "waited_for": "text", "text": args.text}
    if getattr(args, "selector", None):
        state = getattr(args, "state", "visible") or "visible"
        await page.locator(args.selector).first.wait_for(state=state, timeout=args.timeout)
        return {"status": "ok", "waited_for": "selector", "selector": args.selector, "state": state}
    if getattr(args, "load", None):
        await page.wait_for_load_state(args.load, timeout=args.timeout)
        return {"status": "ok", "waited_for": "load_state", "state": args.load}
    ms = getattr(args, "ms", 1000) or 1000
    await page.wait_for_timeout(ms)
    return {"status": "ok", "waited_for": "timeout", "ms": ms}


async def cmd_eval(page, browser, endpoint: str, args) -> dict[str, Any]:
    result = await page.evaluate(args.expression)
    return {"status": "ok", "result": result}


async def cmd_resize(page, browser, endpoint: str, args) -> dict[str, Any]:
    await page.set_viewport_size({"width": args.width, "height": args.height})
    return {"status": "ok", "width": args.width, "height": args.height}


async def cmd_network(page, browser, endpoint: str, args) -> dict[str, Any]:
    requests_log: list[dict[str, Any]] = []
    failed_log: list[dict[str, Any]] = []

    def on_response(response):
        requests_log.append(
            {
                "url": response.url,
                "status": response.status,
                "method": response.request.method,
                "resource_type": response.request.resource_type,
                "content_type": response.headers.get("content-type", ""),
            }
        )

    def on_request_failed(request):
        failure = request.failure
        failed_log.append(
            {
                "url": request.url,
                "method": request.method,
                "resource_type": request.resource_type,
                "error": failure if isinstance(failure, str) else str(failure),
            }
        )

    page.on("response", on_response)
    page.on("requestfailed", on_request_failed)
    try:
        if getattr(args, "reload", False):
            await page.reload(wait_until="domcontentloaded", timeout=args.timeout)
        wait_ms = getattr(args, "wait", 2000)
        if wait_ms > 0:
            await page.wait_for_timeout(wait_ms)
    finally:
        page.remove_listener("response", on_response)
        page.remove_listener("requestfailed", on_request_failed)

    substr = getattr(args, "filter", None)
    if substr:
        requests_log = [r for r in requests_log if substr in r["url"]]
        failed_log = [r for r in failed_log if substr in r["url"]]

    if getattr(args, "failed", False):
        requests_log = [r for r in requests_log if r["status"] >= 400]

    return {
        "status": "ok",
        "total": len(requests_log),
        "failed_http_count": sum(1 for r in requests_log if r["status"] >= 400),
        "network_error_count": len(failed_log),
        "requests": requests_log,
        "network_errors": failed_log,
    }


async def cmd_console(page, browser, endpoint: str, args) -> dict[str, Any]:
    logs: list[dict[str, Any]] = []
    page_errors: list[dict[str, Any]] = []

    def on_console(msg):
        loc = msg.location or {}
        logs.append(
            {
                "type": msg.type,
                "text": msg.text,
                "url": loc.get("url", ""),
                "line": loc.get("lineNumber"),
            }
        )

    def on_pageerror(err):
        page_errors.append({"type": "pageerror", "text": str(err)})

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    try:
        if getattr(args, "reload", False):
            await page.reload(wait_until="domcontentloaded", timeout=args.timeout)
        wait_ms = getattr(args, "wait", 2000)
        if wait_ms > 0:
            await page.wait_for_timeout(wait_ms)
    finally:
        page.remove_listener("console", on_console)
        page.remove_listener("pageerror", on_pageerror)

    if getattr(args, "errors", False):
        logs = [entry for entry in logs if entry["type"] in ("error", "warning")]

    return {
        "status": "ok",
        "error_count": sum(1 for entry in logs if entry["type"] == "error") + len(page_errors),
        "warning_count": sum(1 for entry in logs if entry["type"] == "warning"),
        "logs": logs,
        "page_errors": page_errors,
    }


PERF_JS = """() => {
    const nav = performance.getEntriesByType('navigation')[0];
    const paints = performance.getEntriesByType('paint');
    const fcp = paints.find(p => p.name === 'first-contentful-paint');
    const fp = paints.find(p => p.name === 'first-paint');
    const resources = performance.getEntriesByType('resource');

    let totalTransfer = 0;
    const slowest = resources
        .map(r => {
            totalTransfer += r.transferSize || 0;
            return {
                name: r.name,
                initiator: r.initiatorType,
                duration_ms: Math.round(r.duration),
                transfer_bytes: r.transferSize || 0,
            };
        })
        .sort((a, b) => b.duration_ms - a.duration_ms)
        .slice(0, 5);

    const clsEntries = performance.getEntriesByType('layout-shift') || [];
    const cls = clsEntries
        .filter(e => !e.hadRecentInput)
        .reduce((acc, e) => acc + (e.value || 0), 0);

    return {
        url: window.location.href,
        title: document.title,
        navigation: nav ? {
            ttfb_ms: Math.round(nav.responseStart - nav.requestStart),
            dom_interactive_ms: Math.round(nav.domInteractive),
            dom_content_loaded_ms: Math.round(nav.domContentLoadedEventEnd),
            load_ms: Math.round(nav.loadEventEnd),
            transfer_bytes: nav.transferSize || 0,
        } : null,
        paint: {
            fp_ms: fp ? Math.round(fp.startTime) : null,
            fcp_ms: fcp ? Math.round(fcp.startTime) : null,
            cls: Number(cls.toFixed(4)),
        },
        resources: {
            count: resources.length,
            total_transfer_bytes: totalTransfer,
            slowest_5: slowest,
        },
    };
}"""


async def cmd_perf(page, browser, endpoint: str, args) -> dict[str, Any]:
    if getattr(args, "reload", False):
        await page.reload(wait_until="load", timeout=args.timeout)
        await page.wait_for_timeout(500)

    web_metrics = await page.evaluate(PERF_JS)
    cdp_metrics: dict[str, float] = {}
    try:
        cdp = await page.context.new_cdp_session(page)
        await cdp.send("Performance.enable")
        raw = await cdp.send("Performance.getMetrics")
        wanted = {
            "Nodes",
            "Documents",
            "LayoutCount",
            "RecalcStyleCount",
            "JSHeapUsedSize",
            "JSHeapTotalSize",
            "ScriptDuration",
            "TaskDuration",
        }
        for m in raw.get("metrics", []):
            if m["name"] in wanted:
                cdp_metrics[m["name"]] = m["value"]
        await cdp.detach()
    except Exception:
        pass

    return {
        "status": "ok",
        **web_metrics,
        "cdp_metrics": cdp_metrics,
    }


A11Y_JS = """() => {
    const issues = [];
    const add = (severity, rule, message, sample = null) => {
        issues.push({ severity, rule, message, ...(sample ? { sample } : {}) });
    };

    const lang = document.documentElement.getAttribute('lang');
    if (!lang || !lang.trim()) {
        add('error', 'html-has-lang', 'Missing lang attribute on <html> element.');
    }

    if (!document.title || !document.title.trim()) {
        add('error', 'document-title', 'Document has an empty or missing <title>.');
    }

    const viewportMeta = document.querySelector('meta[name="viewport"]');
    if (!viewportMeta) {
        add('warn', 'meta-viewport', 'Missing <meta name="viewport"> tag for responsive scaling.');
    }

    const imgsMissingAlt = Array.from(document.querySelectorAll('img')).filter(img => {
        if (img.getAttribute('role') === 'presentation' || img.getAttribute('aria-hidden') === 'true') return false;
        return !img.hasAttribute('alt');
    });
    if (imgsMissingAlt.length) {
        add('error', 'image-alt', `${imgsMissingAlt.length} <img> element(s) missing alt attribute.`, imgsMissingAlt.slice(0, 5).map(i => i.src || i.outerHTML.slice(0, 80)));
    }

    const inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]), select, textarea'));
    const unlabeledInputs = inputs.filter(el => {
        if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) return false;
        if (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) return false;
        if (el.closest('label')) return false;
        return true;
    });
    if (unlabeledInputs.length) {
        add('error', 'label', `${unlabeledInputs.length} form control(s) missing an associated <label> or aria-label.`, unlabeledInputs.slice(0, 5).map(i => i.outerHTML.slice(0, 80)));
    }

    const buttons = Array.from(document.querySelectorAll('button, [role="button"]'));
    const emptyButtons = buttons.filter(b => {
        const text = (b.innerText || b.textContent || '').trim();
        return !text && !b.getAttribute('aria-label') && !b.getAttribute('aria-labelledby') && !b.getAttribute('title');
    });
    if (emptyButtons.length) {
        add('error', 'button-name', `${emptyButtons.length} button(s) have no accessible name.`, emptyButtons.slice(0, 5).map(b => b.outerHTML.slice(0, 80)));
    }

    const links = Array.from(document.querySelectorAll('a[href]'));
    const emptyLinks = links.filter(a => {
        const text = (a.innerText || a.textContent || '').trim();
        const imgAlt = a.querySelector('img[alt]')?.getAttribute('alt')?.trim();
        return !text && !imgAlt && !a.getAttribute('aria-label') && !a.getAttribute('aria-labelledby');
    });
    if (emptyLinks.length) {
        add('error', 'link-name', `${emptyLinks.length} link(s) have no accessible name.`, emptyLinks.slice(0, 5).map(a => a.outerHTML.slice(0, 80)));
    }

    const headings = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6'));
    const h1Count = headings.filter(h => h.tagName === 'H1').length;
    if (h1Count === 0) {
        add('warn', 'page-has-heading-one', 'Page has no <h1> heading.');
    } else if (h1Count > 1) {
        add('warn', 'multiple-h1', `Page has ${h1Count} <h1> headings.`);
    }

    let prevLevel = 0;
    const skipped = [];
    for (const h of headings) {
        const level = parseInt(h.tagName[1], 10);
        if (prevLevel > 0 && level > prevLevel + 1) {
            skipped.push(`h${prevLevel} -> h${level}`);
        }
        prevLevel = level;
    }
    if (skipped.length) {
        add('warn', 'heading-order', `Heading levels skip order: ${skipped.slice(0, 5).join(', ')}`);
    }

    const seenIds = new Map();
    for (const el of document.querySelectorAll('[id]')) {
        const id = el.id;
        seenIds.set(id, (seenIds.get(id) || 0) + 1);
    }
    const dupIds = Array.from(seenIds.entries()).filter(([, c]) => c > 1).map(([id]) => id);
    if (dupIds.length) {
        add('error', 'duplicate-id', `${dupIds.length} duplicate id attribute(s) found.`, dupIds.slice(0, 5));
    }

    const landmarks = {
        main: document.querySelectorAll('main, [role="main"]').length,
        nav: document.querySelectorAll('nav, [role="navigation"]').length,
        header: document.querySelectorAll('header, [role="banner"]').length,
        footer: document.querySelectorAll('footer, [role="contentinfo"]').length,
    };
    if (landmarks.main === 0) {
        add('warn', 'landmark-one-main', 'Page has no <main> landmark.');
    }

    return {
        url: window.location.href,
        title: document.title,
        summary: {
            errors: issues.filter(i => i.severity === 'error').length,
            warnings: issues.filter(i => i.severity === 'warn').length,
            landmarks,
            counts: {
                images: document.querySelectorAll('img').length,
                links: links.length,
                buttons: buttons.length,
                inputs: inputs.length,
                headings: headings.length,
            },
        },
        issues,
    };
}"""


async def cmd_a11y(page, browser, endpoint: str, args) -> dict[str, Any]:
    result = await page.evaluate(A11Y_JS)
    return {"status": "ok", **result}


async def cmd_emulate(page, browser, endpoint: str, args) -> dict[str, Any]:
    applied: dict[str, Any] = {}

    if getattr(args, "reset", False):
        cdp = await page.context.new_cdp_session(page)
        try:
            await cdp.send("Network.enable")
            await cdp.send("Network.emulateNetworkConditions", NETWORK_PROFILES["reset"])
            await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
            await cdp.send("Emulation.setEmulatedMedia", {"features": []})
        finally:
            await cdp.detach()
        return {"status": "ok", "reset": True}

    if getattr(args, "preset", None):
        dims = DEVICE_PRESETS[args.preset]
        await page.set_viewport_size(dims)
        applied["preset"] = args.preset
        applied["viewport"] = dims

    cdp_needed = bool(
        getattr(args, "network", None)
        or getattr(args, "cpu", None) is not None
        or getattr(args, "color_scheme", None)
    )
    if cdp_needed:
        cdp = await page.context.new_cdp_session(page)
        try:
            if getattr(args, "network", None):
                profile = NETWORK_PROFILES[args.network]
                await cdp.send("Network.enable")
                await cdp.send("Network.emulateNetworkConditions", profile)
                applied["network"] = args.network

            if getattr(args, "cpu", None) is not None:
                await cdp.send("Emulation.setCPUThrottlingRate", {"rate": args.cpu})
                applied["cpu_throttling_rate"] = args.cpu

            if getattr(args, "color_scheme", None):
                scheme = args.color_scheme
                features = (
                    []
                    if scheme == "no-preference"
                    else [{"name": "prefers-color-scheme", "value": scheme}]
                )
                await cdp.send("Emulation.setEmulatedMedia", {"features": features})
                applied["color_scheme"] = scheme
        finally:
            await cdp.detach()

    return {"status": "ok", "applied": applied}


async def cmd_record(page, browser, endpoint: str, args) -> dict[str, Any]:
    duration = max(0.5, float(args.duration))
    fps = max(1, min(10, int(args.fps)))
    interval = 1.0 / fps
    out_dir = args.output_dir or f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(out_dir, exist_ok=True)

    frames: list[str] = []
    start = time.monotonic()
    idx = 0
    while (time.monotonic() - start) < duration:
        idx += 1
        frame_path = os.path.abspath(os.path.join(out_dir, f"frame_{idx:04d}.png"))
        await page.screenshot(path=frame_path)
        frames.append(frame_path)
        next_tick = start + idx * interval
        sleep_s = next_tick - time.monotonic()
        if sleep_s > 0:
            await asyncio.sleep(sleep_s)

    video_path = None
    video_note = None
    if getattr(args, "video", None):
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg and frames:
            target_video = os.path.abspath(args.video)
            cmd = [
                ffmpeg,
                "-y",
                "-framerate",
                str(fps),
                "-i",
                os.path.join(out_dir, "frame_%04d.png"),
                "-pix_fmt",
                "yuv420p",
                target_video,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0:
                video_path = target_video
            else:
                video_note = f"ffmpeg encoding failed: {proc.stderr.strip()[:200]}"
        else:
            video_note = "ffmpeg not found; kept PNG frame sequence"

    manifest = {
        "status": "ok",
        "output_dir": os.path.abspath(out_dir),
        "frame_count": len(frames),
        "fps": fps,
        "duration_s": round(time.monotonic() - start, 2),
        "frames": frames,
        **({"video": video_path} if video_path else {}),
        **({"note": video_note} if video_note else {}),
    }
    manifest_path = os.path.join(out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    manifest["manifest"] = os.path.abspath(manifest_path)
    return manifest


async def cmd_batch(page, browser, endpoint: str, args) -> dict[str, Any]:
    if getattr(args, "file", None):
        with open(args.file, "r", encoding="utf-8") as fh:
            steps = json.load(fh)
    elif getattr(args, "json", None):
        steps = json.loads(args.json)
    else:
        raise ValueError("batch requires --file <steps.json> or --json '[...]'")

    if not isinstance(steps, list):
        raise ValueError("Batch payload must be a JSON array of step objects.")

    use_lock = getattr(args, "lock", False)
    stop_on_error = not getattr(args, "continue_on_error", False)
    results: list[dict[str, Any]] = []

    if use_lock:
        await set_input_lock(page, True, block_input=False, label=f"Running {len(steps)} steps...")

    try:
        for i, step in enumerate(steps):
            if not isinstance(step, dict) or "action" not in step:
                raise ValueError(f"Step {i} must be an object with an 'action' key.")

            action = step["action"]
            if action not in BATCH_CMD_MAP:
                raise ValueError(f"Unsupported batch action at step {i}: {action}")

            step_ns = argparse.Namespace(timeout=args.timeout)
            for k, v in step.items():
                if k != "action":
                    setattr(step_ns, k.replace("-", "_"), v)
            # Fill sensible defaults for batch steps
            _apply_batch_defaults(action, step_ns)

            if use_lock:
                try:
                    await page.evaluate(
                        """({ text }) => {
                            const el = document.getElementById('__ba_action');
                            if (el) el.textContent = text;
                        }""",
                        {"text": f"Step {i + 1}/{len(steps)}: {action}"},
                    )
                except Exception:
                    pass

            try:
                res = await BATCH_CMD_MAP[action](page, browser, endpoint, step_ns)
            except Exception as exc:
                entry = {"step": i, "action": action, "status": "error", "error": str(exc)}
                results.append(entry)
                if stop_on_error:
                    return {
                        "status": "error",
                        "completed_steps": i,
                        "total_steps": len(steps),
                        "results": results,
                    }
                continue

            if use_lock and action in ("navigate", "back", "forward", "reload"):
                try:
                    await set_input_lock(
                        page,
                        True,
                        block_input=False,
                        label=f"Step {i + 1}/{len(steps)}: {action}",
                    )
                except Exception:
                    pass

            if isinstance(res, dict) and res.get("status") == "stopped_by_user":
                results.append({"step": i, "action": action, **res})
                return {
                    "status": "stopped_by_user",
                    "completed_steps": i,
                    "total_steps": len(steps),
                    "results": results,
                }

            results.append(
                {
                    "step": i,
                    "action": action,
                    "result": res,
                }
            )
    finally:
        if use_lock:
            try:
                if not await check_user_stopped(page):
                    await set_input_lock(page, False)
            except Exception:
                pass

    return {
        "status": "ok",
        "completed_steps": len(results),
        "total_steps": len(steps),
        "results": results,
    }


def _apply_batch_defaults(action: str, ns: argparse.Namespace) -> None:
    defaults: dict[str, dict[str, Any]] = {
        "navigate": {"wait": "domcontentloaded", "new_tab": False},
        "back": {"wait": "domcontentloaded"},
        "forward": {"wait": "domcontentloaded"},
        "reload": {"wait": "domcontentloaded"},
        "snapshot": {"interactive": False, "max_elements": 150, "format": "json"},
        "screenshot": {
            "url": None,
            "output": None,
            "full": False,
            "ref": None,
            "selector": None,
            "format": "png",
            "quality": None,
            "with_overlay": False,
        },
        "click": {
            "ref": None,
            "selector": None,
            "coords": [],
            "double": False,
            "right": False,
            "delay": 0,
            "force": False,
        },
        "hover": {"ref": None, "selector": None, "coords": []},
        "fill": {"ref": None, "selector": None},
        "type": {"ref": None, "selector": None, "delay": 0, "clear": False, "submit": False},
        "select": {"ref": None, "selector": None, "by_label": False},
        "drag": {
            "from_ref": None,
            "to_ref": None,
            "from_selector": None,
            "to_selector": None,
            "coords": [],
            "steps": 10,
        },
        "scroll": {"amount": 500, "ref": None, "selector": None},
        "wait": {"text": None, "selector": None, "state": "visible", "ms": 1000, "load": None},
        "network": {"reload": False, "wait": 1000, "failed": False, "filter": None},
        "console": {"reload": False, "wait": 1000, "errors": False},
        "perf": {"reload": False},
        "emulate": {"reset": False, "preset": None, "network": None, "cpu": None, "color_scheme": None},
        "lock": {"block_input": False, "label": ""},
    }
    for key, val in defaults.get(action, {}).items():
        if not hasattr(ns, key):
            setattr(ns, key, val)


CMD_MAP = {
    "status": cmd_status,
    "tabs": cmd_tabs,
    "navigate": cmd_navigate,
    "back": cmd_back,
    "forward": cmd_forward,
    "reload": cmd_reload,
    "snapshot": cmd_snapshot,
    "screenshot": cmd_screenshot,
    "dom": cmd_dom,
    "text": cmd_text,
    "click": cmd_click,
    "hover": cmd_hover,
    "fill": cmd_fill,
    "type": cmd_type,
    "key": cmd_key,
    "select": cmd_select,
    "drag": cmd_drag,
    "scroll": cmd_scroll,
    "upload": cmd_upload,
    "wait": cmd_wait,
    "eval": cmd_eval,
    "resize": cmd_resize,
    "network": cmd_network,
    "console": cmd_console,
    "perf": cmd_perf,
    "a11y": cmd_a11y,
    "emulate": cmd_emulate,
    "record": cmd_record,
    "lock": cmd_lock,
    "unlock": cmd_unlock,
    "batch": cmd_batch,
}

BATCH_CMD_MAP = {k: v for k, v in CMD_MAP.items() if k != "batch"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Browser automation CLI (v2.0) — controls existing Chrome via CDP\n"
            "浏览器自动化 CLI (v2.0) — 通过 CDP 控制已有 Google Chrome"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--cdp",
        default=DEFAULT_CDP_ENDPOINT,
        help=f"CDP endpoint (default: {DEFAULT_CDP_ENDPOINT})",
    )
    parser.add_argument(
        "--tab",
        type=int,
        default=None,
        help="Target tab index (0-based; see `tabs list`) / 指定标签页索引",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_MS,
        help=f"Action timeout in milliseconds (default: {DEFAULT_TIMEOUT_MS})",
    )

    sub = parser.add_subparsers(dest="command")

    # Connection & Tabs
    sub.add_parser("status", help="Check browser connection and overlay state / 检查连接与状态")

    p_tabs = sub.add_parser("tabs", help="Manage browser tabs / 管理标签页")
    p_tabs.add_argument("action", nargs="?", choices=["list", "new", "select", "close"], default="list")
    p_tabs.add_argument("--url", default=None, help="URL for `tabs new`")
    p_tabs.add_argument("--index", type=int, default=None, help="Tab index for select/close")

    # Navigation
    p_nav = sub.add_parser("navigate", help="Navigate to URL / 导航到 URL")
    p_nav.add_argument("url")
    p_nav.add_argument(
        "--wait",
        choices=["commit", "domcontentloaded", "load", "networkidle"],
        default="domcontentloaded",
    )
    p_nav.add_argument("--new-tab", action="store_true", help="Open in a new tab / 在新标签页打开")

    for nav_cmd, nav_help in [
        ("back", "Navigate back / 后退"),
        ("forward", "Navigate forward / 前进"),
        ("reload", "Reload page / 刷新页面"),
    ]:
        p_sub = sub.add_parser(nav_cmd, help=nav_help)
        p_sub.add_argument(
            "--wait",
            choices=["commit", "domcontentloaded", "load", "networkidle"],
            default="domcontentloaded",
        )

    # Observation
    p_snap = sub.add_parser(
        "snapshot",
        help="Capture accessibility & interactive element snapshot with e1/e2 refs / 获取带元素引用的无障碍快照",
    )
    p_snap.add_argument("--interactive", action="store_true", help="Interactive elements only / 仅交互元素")
    p_snap.add_argument("--max-elements", type=int, default=150)
    p_snap.add_argument("--format", choices=["text", "json"], default="text")

    p_ss = sub.add_parser("screenshot", help="Capture viewport, full-page, or element screenshot / 截图")
    p_ss.add_argument("url", nargs="?", default=None)
    p_ss.add_argument("--output", "-o", default=None)
    p_ss.add_argument("--full", action="store_true", help="Full page / 全页截图")
    p_ss.add_argument("--ref", default=None, help="Capture element by snapshot ref (e.g. e1)")
    p_ss.add_argument("--selector", default=None, help="Capture element by CSS selector")
    p_ss.add_argument("--format", choices=["png", "jpeg"], default="png")
    p_ss.add_argument("--quality", type=int, default=None, help="JPEG quality 0-100")
    p_ss.add_argument("--with-overlay", action="store_true", help="Keep control overlay in screenshot")

    p_dom = sub.add_parser("dom", help="Get page or element HTML / 获取 HTML")
    p_dom.add_argument("--selector", default=None)
    p_dom.add_argument("--max-chars", type=int, default=None)

    p_text = sub.add_parser("text", help="Get visible page or element text / 获取页面文本")
    p_text.add_argument("--selector", default=None)
    p_text.add_argument("--max-chars", type=int, default=None)

    # Interaction
    p_click = sub.add_parser("click", help="Click by ref, CSS selector, or x y coordinates / 点击元素或坐标")
    p_click.add_argument("coords", nargs="*", type=float, help="Optional x y coordinates")
    p_click.add_argument("--ref", default=None, help="Snapshot element ref (e.g. e1)")
    p_click.add_argument("--selector", default=None, help="CSS selector")
    p_click.add_argument("--double", action="store_true", help="Double click / 双击")
    p_click.add_argument("--right", action="store_true", help="Right click / 右键")
    p_click.add_argument("--delay", type=int, default=0, help="Mouse down duration (ms)")
    p_click.add_argument("--force", action="store_true", help="Bypass Playwright actionability checks")

    p_hover = sub.add_parser("hover", help="Hover over ref, CSS selector, or x y / 悬停")
    p_hover.add_argument("coords", nargs="*", type=float)
    p_hover.add_argument("--ref", default=None)
    p_hover.add_argument("--selector", default=None)

    p_fill = sub.add_parser("fill", help="Clear and fill an input field / 清空并填充输入框")
    p_fill.add_argument("value")
    p_fill.add_argument("--ref", default=None)
    p_fill.add_argument("--selector", default=None)

    p_type = sub.add_parser("type", help="Type text into focused or targeted element / 输入文字")
    p_type.add_argument("text")
    p_type.add_argument("--ref", default=None)
    p_type.add_argument("--selector", default=None)
    p_type.add_argument("--delay", type=int, default=0, help="Per-character delay (ms)")
    p_type.add_argument("--clear", action="store_true", help="Clear existing text before typing")
    p_type.add_argument("--submit", action="store_true", help="Press Enter after typing")

    p_key = sub.add_parser("key", help="Press a keyboard key or shortcut (e.g. Enter, Control+a) / 按键")
    p_key.add_argument("key_name")

    p_select = sub.add_parser("select", help="Select dropdown option by value or label / 下拉选择")
    p_select.add_argument("value")
    p_select.add_argument("--ref", default=None)
    p_select.add_argument("--selector", default=None)
    p_select.add_argument("--by-label", action="store_true")

    p_drag = sub.add_parser("drag", help="Drag between elements or coordinates / 拖拽")
    p_drag.add_argument("coords", nargs="*", type=float, help="Optional x1 y1 x2 y2")
    p_drag.add_argument("--from-ref", default=None)
    p_drag.add_argument("--to-ref", default=None)
    p_drag.add_argument("--from-selector", default=None)
    p_drag.add_argument("--to-selector", default=None)
    p_drag.add_argument("--steps", type=int, default=10)

    p_scroll = sub.add_parser("scroll", help="Scroll page or container / 滚动页面")
    p_scroll.add_argument("direction", choices=["up", "down", "left", "right", "top", "bottom"])
    p_scroll.add_argument("amount", type=int, nargs="?", default=500)
    p_scroll.add_argument("--ref", default=None)
    p_scroll.add_argument("--selector", default=None)

    p_upload = sub.add_parser("upload", help="Upload local files to a file input / 上传文件")
    p_upload.add_argument("files", nargs="+")
    p_upload.add_argument("--ref", default=None)
    p_upload.add_argument("--selector", default=None)

    p_wait = sub.add_parser("wait", help="Wait for text, selector, load state, or time / 等待条件")
    p_wait.add_argument("--text", default=None)
    p_wait.add_argument("--selector", default=None)
    p_wait.add_argument("--state", choices=["visible", "hidden", "attached", "detached"], default="visible")
    p_wait.add_argument("--load", choices=["load", "domcontentloaded", "networkidle"], default=None)
    p_wait.add_argument("--ms", type=int, default=1000)

    p_eval = sub.add_parser("eval", help="Evaluate JavaScript expression in page / 执行 JS 表达式")
    p_eval.add_argument("expression")

    # Window & Emulation
    p_resize = sub.add_parser("resize", help="Resize viewport / 调整视口尺寸")
    p_resize.add_argument("width", type=int)
    p_resize.add_argument("height", type=int)

    p_emulate = sub.add_parser("emulate", help="Emulate device preset, network, CPU, or color scheme / 模拟环境")
    p_emulate.add_argument("--preset", choices=sorted(DEVICE_PRESETS.keys()), default=None)
    p_emulate.add_argument("--network", choices=sorted(NETWORK_PROFILES.keys()), default=None)
    p_emulate.add_argument("--cpu", type=float, default=None, help="CPU slowdown multiplier (e.g. 4)")
    p_emulate.add_argument("--color-scheme", choices=["dark", "light", "no-preference"], default=None)
    p_emulate.add_argument("--reset", action="store_true", help="Reset network, CPU, and media emulation")

    # Debugging & Auditing
    p_net = sub.add_parser("network", help="Capture HTTP responses and network errors / 捕获网络请求")
    p_net.add_argument("--reload", action="store_true", help="Reload page to capture initial requests / 刷新页面以捕获初始请求")
    p_net.add_argument("--wait", type=int, default=2000, help="Observation window in ms (default: 2000)")
    p_net.add_argument("--failed", action="store_true", help="Show 4xx/5xx responses only")
    p_net.add_argument("--filter", default=None, help="Substring filter on URL")

    p_con = sub.add_parser("console", help="Capture console logs and uncaught page errors / 捕获控制台日志")
    p_con.add_argument("--reload", action="store_true", help="Reload page to capture startup logs / 刷新页面以捕获启动日志")
    p_con.add_argument("--wait", type=int, default=2000, help="Observation window in ms (default: 2000)")
    p_con.add_argument("--errors", action="store_true", help="Show errors and warnings only")

    p_perf = sub.add_parser("perf", help="Capture Core Web Vitals, timing, and CDP metrics / 性能指标采集")
    p_perf.add_argument("--reload", action="store_true", help="Reload page before collecting metrics")

    sub.add_parser("a11y", help="Run built-in accessibility audit / 无障碍检查")

    # Recording & Visual Control
    p_rec = sub.add_parser("record", help="Record frame sequence (and optional MP4/WebM via ffmpeg) / 录制页面")
    p_rec.add_argument("--duration", type=float, default=5.0, help="Recording duration in seconds")
    p_rec.add_argument("--fps", type=int, default=2, help="Frames per second (1-10)")
    p_rec.add_argument("--output-dir", default=None)
    p_rec.add_argument("--video", default=None, help="Optional output video path (.mp4 or .webm via ffmpeg)")

    p_lock = sub.add_parser("lock", help="Show Antigravity-style control overlay & Stop takeover button / 启用控制浮窗")
    p_lock.add_argument("--block-input", action="store_true", help="Also block user clicks/scrolls behind overlay")
    p_lock.add_argument("--label", default="", help="Optional status text shown in the floating control pill")

    sub.add_parser("unlock", help="Remove control overlay & restore user input / 移除控制浮窗")

    p_batch = sub.add_parser("batch", help="Execute a JSON sequence of actions over one CDP connection / 批量执行")
    p_batch.add_argument("--file", default=None, help="Path to JSON file containing action array")
    p_batch.add_argument("--json", default=None, help="Inline JSON array of actions")
    p_batch.add_argument("--lock", action="store_true", help="Keep Antigravity overlay active across steps")
    p_batch.add_argument("--continue-on-error", action="store_true")

    return parser


async def run_command(args: argparse.Namespace) -> int:
    async with connect_browser(args.cdp, timeout_ms=args.timeout) as (browser, endpoint):
        page = await get_page(browser, tab_index=args.tab)
        handler = CMD_MAP[args.command]
        result = await handler(page, browser, endpoint, args)
        if isinstance(result, str):
            print(result)
            return 0
        emit_json(result)
        if isinstance(result, dict) and result.get("status") == "stopped_by_user":
            return 2
        if isinstance(result, dict) and result.get("status") == "error":
            return 1
        return 0


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        exit_code = asyncio.run(run_command(args))
    except Exception as exc:
        emit_json({"status": "error", "command": args.command, "error": str(exc)})
        sys.exit(1)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
