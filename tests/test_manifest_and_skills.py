"""Validate Antigravity v1 plugin manifest, skills, custom agents, and rules."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent

ALLOWED_PLUGIN_KEYS = {
    "$schema",
    "name",
    "displayName",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
ALLOWED_AUTHOR_KEYS = {"name", "email", "url"}
KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(-[a-zA-Z0-9.-]+)?$")
BUILTIN_ANTIGRAVITY_AGENTS = {"self", "browser", "research", "deepagent", "review-agent"}
VALID_RULE_TRIGGERS = {"always_on", "model_decision", "glob", "manual"}
FORBIDDEN_DISPLAY_PREFIXES = ("antigravity", "gemini", "claude", "cursor")
FORBIDDEN_DISPLAY_SUFFIXES = ("plugin", "mcp")


def parse_frontmatter(path: Path) -> tuple[dict[str, object], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"{path} does not start with YAML frontmatter '---'")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise AssertionError(f"{path} has unclosed YAML frontmatter")
    raw_yaml = text[4:end]
    body = text[end + 5 :]

    # Minimal YAML parser supporting single-line scalars, folded blocks (>-), and lists (- item).
    data: dict[str, object] = {}
    lines = raw_yaml.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in line or line.startswith(" "):
            i += 1
            continue
        key, raw_val = line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()
        if val in (">-", ">", "|", "|-"):
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block_lines.append(lines[i].strip())
                i += 1
            data[key] = " ".join(part for part in block_lines if part)
            continue
        if val == "":
            # Either list or nested mapping
            i += 1
            items: list[str] = []
            mapping: dict[str, str] = {}
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                stripped = lines[i].strip()
                if stripped.startswith("- "):
                    items.append(stripped[2:].strip().strip('"').strip("'"))
                elif ":" in stripped:
                    mk, mv = stripped.split(":", 1)
                    mapping[mk.strip()] = mv.strip().strip('"').strip("'")
                i += 1
            data[key] = items if items else mapping
            continue
        if val in ("true", "false"):
            data[key] = val == "true"
        else:
            data[key] = val.strip('"').strip("'")
        i += 1

    return data, body


class TestAntigravityPluginManifest(unittest.TestCase):
    def test_plugin_json_schema_compliance(self):
        manifest_path = REPO_ROOT / "plugin.json"
        self.assertTrue(manifest_path.exists(), "plugin.json must exist at repository root")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        # additionalProperties: false
        extra = set(manifest.keys()) - ALLOWED_PLUGIN_KEYS
        self.assertEqual(extra, set(), f"Unexpected keys in plugin.json: {extra}")

        self.assertEqual(
            manifest.get("$schema"),
            "https://antigravity.google/schemas/v1/plugin.json",
        )
        self.assertRegex(manifest["name"], KEBAB_CASE_RE)
        self.assertRegex(manifest["version"], SEMVER_RE)

        display_name = manifest["displayName"]
        self.assertFalse(
            display_name.lower().startswith(FORBIDDEN_DISPLAY_PREFIXES),
            f"displayName should not start with provider brand: {display_name}",
        )
        self.assertFalse(
            display_name.lower().endswith(FORBIDDEN_DISPLAY_SUFFIXES),
            f"displayName should not end with Plugin/MCP: {display_name}",
        )

        desc = manifest["description"]
        self.assertGreaterEqual(len(desc), 40)
        self.assertLessEqual(len(desc), 200)

        prompts = manifest.get("suggestedPrompts", [])
        self.assertGreaterEqual(len(prompts), 1)
        self.assertLessEqual(len(prompts), 3)
        for p in prompts:
            self.assertTrue(isinstance(p, str) and p.strip())

        logo_path = REPO_ROOT / manifest["logo"]
        self.assertTrue(logo_path.exists(), f"Bundled logo missing: {manifest['logo']}")
        self.assertIn("<svg", logo_path.read_text(encoding="utf-8"))

        author = manifest["author"]
        self.assertIsInstance(author, dict)
        self.assertEqual(set(author.keys()) - ALLOWED_AUTHOR_KEYS, set())
        self.assertTrue(author["url"].startswith("https://"))

        for url_field in ("homepage", "repository"):
            self.assertTrue(manifest[url_field].startswith("https://"))


class TestSkillsCompliance(unittest.TestCase):
    def test_pure_antigravity_plugin_root_without_legacy_files(self):
        for forbidden in ("SKILL.md", ".mcp.json", "mcp.json", "AGENTS.md", "GEMINI.md"):
            self.assertFalse(
                (REPO_ROOT / forbidden).exists(),
                f"Unexpected root file '{forbidden}' would be ignored or warned by agy plugin validate --strict",
            )

    def test_no_legacy_v1_references(self):
        legacy_tokens = (
            "browser_subagent",
            "ReusedSubagentId",
            "click_browser_pixel",
            "RecordingName",
            "CLAUDE_SKILL_DIR",
            ".agent/skills",
            "--no-reload",
        )
        scan_paths = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "docs" / "api-reference.md",
            REPO_ROOT / "scripts" / "browser.py",
            *sorted((REPO_ROOT / "skills").glob("*/SKILL.md")),
            *sorted((REPO_ROOT / "agents").glob("*.md")),
            *sorted((REPO_ROOT / "rules").glob("*.md")),
        ]
        for path in scan_paths:
            content = path.read_text(encoding="utf-8")
            for token in legacy_tokens:
                self.assertNotIn(token, content, f"Stale legacy token '{token}' found in {path}")

    def test_all_bundled_skills(self):
        skills_dir = REPO_ROOT / "skills"
        skill_folders = sorted(p for p in skills_dir.iterdir() if p.is_dir())
        self.assertGreaterEqual(len(skill_folders), 9)

        link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)\)")
        for folder in skill_folders:
            skill_md = folder / "SKILL.md"
            self.assertTrue(skill_md.exists(), f"Missing SKILL.md in {folder}")
            fm, body = parse_frontmatter(skill_md)

            name = str(fm.get("name", ""))
            desc = str(fm.get("description", ""))
            self.assertEqual(name, folder.name, f"name '{name}' must match folder '{folder.name}'")
            self.assertRegex(name, KEBAB_CASE_RE)
            self.assertLessEqual(len(name), 64)
            self.assertGreater(len(desc), 20)
            self.assertLessEqual(len(desc), 1024)
            self.assertIn(
                "Don't",
                desc,
                f"Skill '{name}' should include an explicit negative trigger in description",
            )
            self.assertNotIn("allowed-tools", fm, f"Remove non-portable allowed-tools from {name}")
            self.assertNotIn("user-invocable", fm, f"Remove non-standard user-invocable from {name}")

            # Antigravity runtime limits
            self.assertLess(len(body.splitlines()), 500, f"{skill_md} exceeds 500-line guideline")
            self.assertLess(len(body.encode("utf-8")), 24_000, f"{skill_md} exceeds 24KB preload limit")

            # Verify every relative markdown link resolves cleanly
            for target in link_re.findall(body):
                if target.startswith(("http://", "https://", "mailto:", "antigravity://")):
                    continue
                resolved = (folder / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative link '{target}' in {skill_md} -> {resolved}",
                )


class TestAgentsRulesAndScripts(unittest.TestCase):
    def test_custom_agents(self):
        agents_dir = REPO_ROOT / "agents"
        agent_files = sorted(agents_dir.glob("*.md"))
        self.assertGreaterEqual(len(agent_files), 1)
        for agent_file in agent_files:
            fm, body = parse_frontmatter(agent_file)
            name = str(fm.get("name", ""))
            self.assertRegex(name, KEBAB_CASE_RE)
            self.assertNotIn(
                name,
                BUILTIN_ANTIGRAVITY_AGENTS,
                f"Agent '{name}' collides with built-in Antigravity agent",
            )
            self.assertTrue(str(fm.get("description", "")).strip())
            self.assertTrue(body.strip())
            for skill_ref in fm.get("skills", []):
                self.assertTrue(
                    (REPO_ROOT / skill_ref / "SKILL.md").exists(),
                    f"Agent {name} references missing skill path: {skill_ref}",
                )

    def test_plugin_rules(self):
        rules_dir = REPO_ROOT / "rules"
        rule_files = sorted(rules_dir.glob("*.md"))
        self.assertGreaterEqual(len(rule_files), 1)
        for rule_file in rule_files:
            if rule_file.name in ("AGENTS.md", "GEMINI.md"):
                continue
            fm, body = parse_frontmatter(rule_file)
            trigger = str(fm.get("trigger", ""))
            self.assertIn(trigger, VALID_RULE_TRIGGERS)
            if trigger == "model_decision":
                self.assertTrue(str(fm.get("description", "")).strip())
            self.assertTrue(body.strip())

    def test_browser_script_executable(self):
        script = REPO_ROOT / "scripts" / "browser.py"
        self.assertTrue(script.exists())
        mode = os.stat(script).st_mode
        self.assertTrue(mode & stat.S_IXUSR, "scripts/browser.py must be executable (0755)")


if __name__ == "__main__":
    unittest.main()
