# Browser Automation Skills / 浏览器自动化技能包

> **[English](#english)** | **[中文](#中文)**

Cross-platform **Agent Skills & Antigravity Plugin** for driving and verifying web pages — supporting **Antigravity 2.x** (Built-in Browser & Chrome DevTools MCP) and **any AI coding agent** via the bundled Playwright CDP CLI.

跨平台 **Agent Skills 与 Antigravity 原生插件** — 完整适配最新 **Antigravity 2.x**（内置侧边栏浏览器与 Chrome DevTools MCP），并通过自带 Playwright CDP CLI 兼容所有支持终端的 AI 编码助手。

## Highlights / 亮点

- 🧩 **Antigravity Plugin Ready** — ships `plugin.json`, `assets/logo.svg`, `agents/browser-qa.md`, and `rules/browser-automation.md` (`agy plugin install`) / 原生 Antigravity 插件结构
- 🎯 **Snapshot-First Interaction** — targets elements by accessibility `uid` / `e1` refs instead of brittle raw pixels (with coordinate fallback) / 无障碍快照与元素引用定位
- 🌐 **Navigate & Tabs** — open URLs, manage multiple tabs, wait for SPAs / 网页导航与多标签页管理
- 📸 **Screenshot** — viewport, full-page, element, responsive presets & dark-mode captures / 多模式与暗黑模式截图
- 🖱️ **Interact & Batch** — click, hover, fill forms, select, drag, upload, and single-connection `batch` flows / 表单交互与批处理
- 🕷️ **Scrape** — extract structured tables, lists, paginated & infinite-scroll data / 结构化抓取
- 🔍 **Debug** — network failures (`requestfailed` + 4xx/5xx), console + uncaught `pageerror`, CSS/DOM / 网页调试
- ⚡ **Audit (New in v2.0)** — Core Web Vitals (TTFB, FCP, CLS), performance traces, Lighthouse, accessibility & Slow-3G/CPU emulation / 性能与无障碍审计
- 🧪 **Test & QA Agent** — `/test` workflows + `browser-qa` custom subagent with evidence-verified PASS/WARN/FAIL reports / 自动化测试与专属 QA 子代理
- 🎬 **Record & Live Takeover** — MP4/WebM recordings, frame sequences, plus Antigravity 2.x style live cursor & Stop takeover pill / 录制与实时接管浮窗

---

<a id="english"></a>

## English

### Three Backends, One Skill Pack

| Backend | Platform | How It Works |
|---------|----------|--------------|
| **Antigravity Built-in Browser** | Antigravity App (`v2.30.0+`, personal Google Accounts) | Zero setup — built-in side-panel browser via `invoke_subagent` (`browser`) + `send_message`, parallel tabs, live cursor & Stop takeover |
| **Chrome DevTools MCP** | Antigravity CLI (`v1.5.9+`), IDE (`v2.6.0+`), VS Code Ext (`v1.9.0+`), App enterprise (`/browser`), or MCP clients | Local Chrome `v144+` (`chrome://inspect/#remote-debugging`) -> `chrome-devtools-mcp` (`take_snapshot`, `evaluate_script`, traces, Lighthouse) |
| **Playwright CDP CLI** | Any AI model with terminal access (Claude Code, Cursor, Gemini CLI, Codex, etc.) | `scripts/browser.py` -> Playwright -> CDP (`--remote-debugging-port=9222`) -> existing Chrome (no automation banner) |

### Included Components

#### Skills (`skills/`)

| Skill | What It Does | Invocation |
|-------|--------------|------------|
| `navigate` | Open URLs, manage tabs, summarize rendered page | Auto + `/navigate` |
| `screenshot` | Capture viewport, full-page, element, responsive & dark-mode visuals | Auto + `/screenshot` |
| `interact` | Snapshot-first click, fill, select, hover, drag, upload, batch flows | Auto + `/interact` |
| `scrape` | Extract structured tables, lists, pagination, infinite scroll | Auto + `/scrape` |
| `debug` | Inspect failed network requests, console/page errors, CSS/DOM | Auto + `/debug` |
| `audit` | Profile Core Web Vitals, performance traces, Lighthouse, a11y & throttling | Auto + `/audit` |
| `test` | Automated QA with screenshot-verified PASS/WARN/FAIL reports | `/test` only |
| `record` | Record browser demos (MP4/WebM or PNG storyboard) | `/record` only |
| `browser-context` | Backend decision tree, 3-backend tool mapping & safety rules | Reference |

#### Bundled Antigravity Plugin Extras

- **`plugin.json`** — Antigravity v1 plugin manifest (`$schema: https://antigravity.google/schemas/v1/plugin.json`)
- **`agents/browser-qa.md`** — Custom `browser-qa` agent (`agy --agent browser-qa` or delegated via `invoke_subagent`)
- **`rules/browser-automation.md`** — `model_decision` guardrails (Observe -> Act -> Verify, `BROWSER_HOST_FACTS`, `browser_sandbox`, human handoff for login/payment/CAPTCHA)
- **`assets/logo.svg`** — 1:1 square plugin icon legible on Light and Dark themes

### Installation

#### Option 1: Antigravity Plugin (Recommended)
```bash
# Install directly from GitHub
agy plugin install https://github.com/ForRiver23/browser-automation-skills

# Or validate & install from a local clone
git clone https://github.com/ForRiver23/browser-automation-skills.git
agy plugin validate --strict ./browser-automation-skills
agy plugin install ./browser-automation-skills
agy plugin list
```

#### Option 2: Antigravity Workspace or Global Skills
```bash
# Workspace-level (shared with your team via git; Antigravity defaults to .agents/)
mkdir -p .agents/skills
cp -r browser-automation-skills/skills/* .agents/skills/

# Global (shared across Antigravity App, CLI, and IDE)
mkdir -p ~/.gemini/config/skills
cp -r browser-automation-skills/skills/* ~/.gemini/config/skills/
```

Or register via an Antigravity discovery manifest (`.agents/skills.json` or `~/.gemini/config/skills.json`):
```json
{
  "entries": [
    { "path": "/absolute/path/to/browser-automation-skills/skills" }
  ]
}
```

#### Option 3: Universal / Other Coding Agents (`npx skills`, Claude Code, Cursor, Gemini CLI)
```bash
# Universal Agent Skills installer
npx skills add ForRiver23/browser-automation-skills

# Claude Code (project or global)
cp -r browser-automation-skills/skills/* .claude/skills/
# or: cp -r browser-automation-skills/skills/* ~/.claude/skills/

# Cursor / Gemini CLI
cp -r browser-automation-skills/skills/* .cursor/skills/
cp -r browser-automation-skills/skills/* ~/.gemini/skills/
```

### Browser Setup

- **Antigravity App (`v2.30.0+`, personal Google Accounts)**: Nothing to set up—just ask in plain language or run `/browser`.
- **Antigravity CLI / IDE / VS Code Extension / Enterprise (`/browser`)**:
  1. Ensure Node.js `v22+` (`npx` on `PATH`).
  2. In local Google Chrome `v144+`, open `chrome://inspect/#remote-debugging` and turn on **Allow remote debugging for this browser instance**.
  3. Run `/browser <task>` and click **Allow** in Chrome within 60 seconds.
- **Playwright CDP CLI (`scripts/browser.py`)**:
  ```bash
  # 1. Launch existing Chrome with CDP port
  google-chrome --remote-debugging-port=9222   # Windows: chrome.exe --remote-debugging-port=9222

  # 2. Install Playwright (no `playwright install` needed)
  pip install playwright

  # 3. Try v2.0 CLI commands
  python3 scripts/browser.py status
  python3 scripts/browser.py navigate https://example.com
  python3 scripts/browser.py snapshot --interactive
  python3 scripts/browser.py click --ref e1
  python3 scripts/browser.py perf --reload
  python3 scripts/browser.py a11y
  python3 scripts/browser.py screenshot --full -o example.png
  ```

### Directory Structure

```text
browser-automation-skills/
├── plugin.json                     ← Antigravity v1 plugin manifest
├── README.md
├── assets/
│   └── logo.svg                    ← 1:1 square icon for Marketplace & UI
├── agents/
│   └── browser-qa.md               ← Custom QA & verification subagent
├── rules/
│   └── browser-automation.md       ← model_decision browser safety & verification rule
├── scripts/
│   └── browser.py                  ← Universal Playwright CDP CLI adapter (v2.0, 0755)
├── docs/
│   └── api-reference.md            ← Full 3-backend API reference
├── skills/
│   ├── browser-context/SKILL.md    ← Backend decision tree & tool mapping
│   ├── navigate/SKILL.md
│   ├── screenshot/SKILL.md
│   ├── interact/SKILL.md
│   ├── scrape/SKILL.md
│   ├── debug/SKILL.md
│   ├── audit/SKILL.md              ← Core Web Vitals, Lighthouse, a11y & throttling
│   ├── test/SKILL.md               ← Manual /test QA suite
│   └── record/SKILL.md             ← Manual /record demo capture
└── tests/
    ├── test_manifest_and_skills.py ← Antigravity plugin & SKILL.md schema validation
    └── test_browser_cli.py         ← CLI unit + live headless Chrome CDP integration tests
```

### License

MIT

---

<a id="中文"></a>

## 中文

### 三大后端，同一套技能包

| 后端 | 平台 | 工作方式 |
|------|------|----------|
| **Antigravity 内置浏览器** | Antigravity App（`v2.30.0+` 个人账号） | 零配置 — 通过 `invoke_subagent`（`browser`）+ `send_message` 驱动内置侧边栏浏览器，支持并发多标签、动态光标与一键接管 |
| **Chrome DevTools MCP** | Antigravity CLI（`v1.5.9+`）、IDE（`v2.6.0+`）、VS Code 扩展（`v1.9.0+`）、企业账号（`/browser`）或任意 MCP 客户端 | 本地 Chrome `v144+`（`chrome://inspect/#remote-debugging`）-> `chrome-devtools-mcp`（无障碍快照 `uid`、JS 求值、性能追踪、Lighthouse） |
| **Playwright CDP CLI** | 任何有终端权限的 AI 助手（Claude Code、Cursor、Gemini CLI、Codex 等） | `scripts/browser.py` -> Playwright -> CDP（`--remote-debugging-port=9222`）-> 已有 Chrome（无自动化横幅） |

### 包含的技能与组件

| 技能 | 功能 | 调用方式 |
|------|------|----------|
| `navigate` | 打开 URL、管理标签页、读取并总结页面 | 自动 + `/navigate` |
| `screenshot` | 视口/全页/单元素/响应式/暗黑模式截图 | 自动 + `/screenshot` |
| `interact` | 快照引用定位点击、表单填写、下拉、拖拽、上传、批处理 | 自动 + `/interact` |
| `scrape` | 表格/列表/分页/无限滚动结构化数据抓取 | 自动 + `/scrape` |
| `debug` | 网络失败（含 `requestfailed`）、控制台与未捕获异常、CSS/DOM 诊断 | 自动 + `/debug` |
| `audit` | Core Web Vitals、性能追踪、Lighthouse、无障碍检查、弱网/CPU 模拟 | 自动 + `/audit` |
| `test` | 带截图核验的自动化 QA 测试（PASS/WARN/FAIL 报告） | 仅 `/test` |
| `record` | 录制操作演示（MP4/WebM 或 PNG 帧序列） | 仅 `/record` |
| `browser-context` | 三后端决策树、工具映射表与安全规范 | 参考技能 |

同时作为原生 Antigravity 插件内置：
- `plugin.json`（Antigravity v1 插件清单）与 `assets/logo.svg`
- `agents/browser-qa.md`（专属 QA 与视觉验收自定义子代理，可通过 `agy --agent browser-qa` 或 `invoke_subagent` 调用）
- `rules/browser-automation.md`（`model_decision` 按需加载规则：观察→行动→验证、`BROWSER_HOST_FACTS` 核验、`browser_sandbox` 文件暂存、登录/支付/验证码人工交接）

### 安装方法

#### 方式一：Antigravity 插件一键安装（推荐）
```bash
# 直接从 GitHub 安装
agy plugin install https://github.com/ForRiver23/browser-automation-skills

# 或本地校验并安装
git clone https://github.com/ForRiver23/browser-automation-skills.git
agy plugin validate --strict ./browser-automation-skills
agy plugin install ./browser-automation-skills
agy plugin list
```

#### 方式二：Antigravity 工作区 / 全局技能目录
```bash
# 项目级（推荐，最新 Antigravity 默认扫描 .agents/skills/）
mkdir -p .agents/skills
cp -r browser-automation-skills/skills/* .agents/skills/

# 全局级（Antigravity App、CLI、IDE 共享）
mkdir -p ~/.gemini/config/skills
cp -r browser-automation-skills/skills/* ~/.gemini/config/skills/
```

也可通过 Antigravity 发现清单（`.agents/skills.json` 或 `~/.gemini/config/skills.json`）直接引用本仓库目录：
```json
{
  "entries": [
    { "path": "/绝对路径/browser-automation-skills/skills" }
  ]
}
```

#### 方式三：跨平台安装（`npx skills` / Claude Code / Cursor / Gemini CLI）
```bash
npx skills add ForRiver23/browser-automation-skills

# Claude Code / Cursor / Gemini CLI
cp -r browser-automation-skills/skills/* .claude/skills/
cp -r browser-automation-skills/skills/* .cursor/skills/
cp -r browser-automation-skills/skills/* ~/.gemini/skills/
```

### 浏览器配置与快速开始

- **Antigravity App（`v2.30.0+` 个人账号）**：免配置，直接用自然语言或 `/browser` 触发内置浏览器。
- **Antigravity CLI / IDE / VS Code 扩展 / 企业账号（`/browser`）**：
  1. 确保本地已安装 Node.js `v22+`（`npx` 在 `PATH` 中）。
  2. 打开 Chrome `v144+`，访问 `chrome://inspect/#remote-debugging` 并开启 **Allow remote debugging for this browser instance**。
  3. 运行 `/browser <任务>`，在 60 秒内于 Chrome 弹窗点击 **Allow**。
- **Playwright CDP CLI（`scripts/browser.py`）**：
  ```bash
  # 1. 启动 Chrome 远程调试端口
  chrome.exe --remote-debugging-port=9222   # Linux: google-chrome --remote-debugging-port=9222

  # 2. 安装依赖（无需 playwright install）
  pip install playwright

  # 3. 试一试 v2.0 命令
  python3 scripts/browser.py status
  python3 scripts/browser.py navigate https://example.com
  python3 scripts/browser.py snapshot --interactive
  python3 scripts/browser.py click --ref e1
  python3 scripts/browser.py perf --reload
  python3 scripts/browser.py a11y
  python3 scripts/browser.py screenshot --full -o example.png
  ```

### 验证与测试

```bash
python3 -m unittest discover -s tests -v
```

### 许可证

MIT
