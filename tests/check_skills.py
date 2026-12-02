"""Checks that every skill in skills/ is well formed, that the bundled
profile script is read-only and standard library only, and that it prints
the numbers samples/expected-findings.md promises for each sample.

Run from the repository folder:

    python3 tests/check_skills.py            # offline checks
    python3 tests/check_skills.py --online   # also checks every link opens

Needs only Python 3.9 or later, no extra packages.
"""

import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ONLINE = "--online" in sys.argv
OWN_REPO_URL = "https://github.com/DynAax-AB/dynaax-d365fo-performance-analyzer"
SKILL = SKILLS / "performance-analyzer"
SCRIPT = SKILL / "scripts" / "profile_telemetry.py"
SAMPLES = ROOT / "samples"
EXPECTED = SAMPLES / "expected-findings.md"

REQUIRED_SECTIONS = [
    "## When to use this skill",
    "## Ask these first",
    "## How to work through it",
    "## How to answer",
    "## When to hand over to a person",
    "## Ground rules",
    "## Further reading (Microsoft Learn)",
]
NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_PATTERN = re.compile(r"\[[^\]]*\]\((https?://[^)\s]+)\)")
ALLOWED_LINK_HOST = "https://learn.microsoft.com/"
ANSWER_PARTS = ["Measure first", "Low-risk tuning", "Needs development", "Needs Microsoft support",
                "VERIFIED", "HYPOTHESIS", "MISSING EVIDENCE"]
STDLIB = {"argparse", "csv", "json", "math", "re", "sys", "collections", "datetime", "statistics",
          "itertools", "functools", "os", "pathlib", "io", "typing"}
NOT_ALLOWED_IN_SCRIPT = ["subprocess", "socket", "urllib", "http.client", "requests", "os.remove",
                         "unlink(", "rmtree", "write_text", "write_bytes"]
EXPECTED_KEYS = {
    "Rows": int,
    "Change point": str,
    "Time per record before": float,
    "Time per record after": float,
    "Change percent": float,
    "Correlation duration vs records": float,
    "Records change percent": float,
    "Share from volume percent": float,
    "Throttled runs before": int,
    "Throttled runs after": int,
    "Retries total": int,
    "Pattern": str,
}
PATTERNS = {"growth", "slowdown", "slowdown, with growth", "gradual slowdown", "no clear change"}
EM_DASH, EN_DASH = chr(0x2014), chr(0x2013)
TEXT_SUFFIXES = {".md", ".py", ".csv", ".json", ".yml", ".txt"}


def skill_dirs():
    return sorted(p for p in SKILLS.iterdir() if p.is_dir())


def parse_frontmatter(text):
    """Reads the simple YAML used in SKILL.md: top-level keys plus one nested map."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter line")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("frontmatter has no closing '---' line") from exc

    data, current_map = {}, None
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, _, value = line.strip().partition(":")
        value = value.strip().strip('"')
        if line.startswith((" ", "\t")):
            if current_map is None:
                raise ValueError(f"indented line outside a map: {line!r}")
            current_map[key] = value
        elif value:
            data[key], current_map = value, None
        else:
            current_map = data[key] = {}
    return data, "\n".join(lines[end + 1 :])


def links_in(path):
    return LINK_PATTERN.findall(path.read_text(encoding="utf-8"))


def repo_files():
    return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "dist" not in p.parts]


class SkillChecks(unittest.TestCase):
    def test_there_are_skills(self):
        self.assertTrue(skill_dirs(), "no skill folders found under skills/")

    def test_frontmatter(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                meta, _ = parse_frontmatter((folder / "SKILL.md").read_text(encoding="utf-8"))
                name = meta.get("name", "")
                self.assertEqual(name, folder.name, "name must match the folder name")
                self.assertRegex(name, NAME_PATTERN)
                self.assertLessEqual(len(name), 64)

                description = meta.get("description", "")
                self.assertTrue(description, "description is missing")
                self.assertLessEqual(len(description), 1024, "description is too long")
                self.assertNotRegex(description, r"[<>]", "description must not contain < or >")

                self.assertEqual(meta.get("license"), "MIT")
                extra = meta.get("metadata", {})
                self.assertIsInstance(extra, dict, "metadata must be a map")
                status = extra.get("status", "")
                self.assertTrue(
                    status.startswith("draft") or status == "reviewed",
                    f"status must start with 'draft' or be 'reviewed', got {status!r}",
                )
                self.assertTrue(extra.get("checked-against"), "checked-against is missing")

    def test_body(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                text = (folder / "SKILL.md").read_text(encoding="utf-8")
                meta, body = parse_frontmatter(text)
                for heading in REQUIRED_SECTIONS:
                    self.assertIn(heading, body, f"missing section {heading!r}")
                self.assertLess(len(text.splitlines()), 500, "keep SKILL.md under 500 lines")
                if meta["metadata"]["status"].startswith("draft"):
                    self.assertIn("**Draft: Nurlin to review.**", body, "draft banner missing")

    def test_answer_format(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for part in ANSWER_PARTS:
            with self.subTest(part=part):
                self.assertIn(part, text, "the answer format must keep this part")

    def test_referenced_files_exist(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                text = (folder / "SKILL.md").read_text(encoding="utf-8")
                for ref in re.findall(r"`((?:references|scripts|assets)/[\w./-]+\.\w+)`", text):
                    self.assertTrue((folder / ref).is_file(), f"{ref} is mentioned but missing")

    def test_test_questions(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                path = folder / "test-questions.md"
                self.assertTrue(path.is_file(), "test-questions.md is missing")
                questions = re.split(r"^### ", path.read_text(encoding="utf-8"), flags=re.M)[1:]
                self.assertTrue(3 <= len(questions) <= 5, f"need 3-5 questions, found {len(questions)}")
                for question in questions:
                    self.assertIn("Must cover:", question, f"no 'Must cover:' under {question.splitlines()[0]!r}")

    def test_skill_links_point_to_learn(self):
        for path in SKILLS.rglob("*.md"):
            for url in links_in(path):
                with self.subTest(file=str(path.relative_to(ROOT)), url=url):
                    self.assertTrue(url.startswith(ALLOWED_LINK_HOST), "skills link only to Microsoft Learn")
                    self.assertNotIn("?", url, "drop tracking or context parameters from links")

    def test_no_long_dashes(self):
        for path in repo_files():
            if path.suffix not in TEXT_SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertFalse(EM_DASH in text, "use a comma, colon or full stop instead of an em dash")
                self.assertFalse(EN_DASH in text, "use 'to' or a hyphen instead of an en dash")

    @unittest.skipUnless(ONLINE, "run with --online to check links")
    def test_links_open(self):
        urls = sorted({u for p in ROOT.rglob("*.md") if ".git" not in p.parts for u in links_in(p)})
        urls = [u for u in urls if "..." not in u and "<" not in u]
        # Links to this repo's own GitHub pages (badges, Actions) only open
        # once the repo is public, so they're left out.
        urls = [u for u in urls if not u.startswith(OWN_REPO_URL)]
        for url in urls:
            with self.subTest(url=url):
                request = urllib.request.Request(url, headers={"User-Agent": "skill-link-check"})
                try:
                    with urllib.request.urlopen(request, timeout=20) as response:
                        self.assertEqual(response.status, 200)
                except urllib.error.HTTPError as err:
                    self.fail(f"HTTP {err.code}")


def run_script(*args):
    result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def expected_sections():
    """Returns {sample file name: {key: value}} from expected-findings.md."""
    parts = re.split(r"^## ", EXPECTED.read_text(encoding="utf-8"), flags=re.M)[1:]
    found = {}
    for part in parts:
        name = part.splitlines()[0].strip()
        values = {}
        for key, cast in EXPECTED_KEYS.items():
            match = re.search(rf"^- \*\*{re.escape(key)}:\*\* (.+)$", part, re.M)
            values[key] = cast(match.group(1).strip()) if match else None
        values["_text"] = part
        found[name] = values
    return found


class ScriptChecks(unittest.TestCase):
    def test_script_uses_standard_library_only(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [(node.module or "").split(".")[0]]
            for name in names:
                with self.subTest(module=name):
                    self.assertIn(name, STDLIB, "the script may use the standard library only")

    def test_script_is_read_only(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for word in NOT_ALLOWED_IN_SCRIPT:
            with self.subTest(word=word):
                self.assertNotIn(word, text, "the script must only read the CSV and print")
        for mode in re.findall(r"open\([^)]*?,\s*[\"']([a-z+]+)[\"']", text):
            self.assertEqual(mode, "r", "the script must open files for reading only")
        self.assertNotRegex(text, r"open\([^)]*[\"'][wax]\+?[\"']", "no writing files")

    def test_named_columns_give_the_same_answer(self):
        sample = SAMPLES / "invoice-batch-telemetry.csv"
        auto = run_script(sample)
        named = run_script(sample, "--time", "timestamp", "--duration", "durationMs",
                           "--records", "recordsProcessed")
        self.assertEqual(auto["change_point"], named["change_point"])

    def test_growth_only_is_not_called_a_slowdown(self):
        # The first 16 nights of the invoice sample: volume grows, time per record is flat.
        lines = (SAMPLES / "invoice-batch-telemetry.csv").read_text(encoding="utf-8").splitlines()[:17]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "growth.csv"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            out = run_script(path)
        self.assertTrue(out["pattern"].startswith("growth"), out["pattern"])
        self.assertFalse(out["change_point"]["significant"])

    def test_group_option(self):
        out = run_script(SAMPLES / "invoice-batch-telemetry.csv", "--group", "jobDescription")
        self.assertEqual(list(out["groups"]), ["Invoice sales orders - nightly"])


class SampleChecks(unittest.TestCase):
    def test_every_sample_has_expectations(self):
        samples = sorted(p.name for p in SAMPLES.glob("*.csv"))
        self.assertTrue(samples, "no sample CSV files found")
        self.assertEqual(sorted(expected_sections()), samples, "samples and expected-findings.md differ")
        self.assertIn("synthetic", EXPECTED.read_text(encoding="utf-8").lower())

    def test_expectations_are_complete(self):
        for name, values in expected_sections().items():
            with self.subTest(sample=name):
                for key in EXPECTED_KEYS:
                    self.assertIsNotNone(values[key], f"**{key}:** missing")
                self.assertIn(values["Pattern"], PATTERNS)
                self.assertIn("**Must conclude:**", values["_text"])
                self.assertIn("**Must not:**", values["_text"])

    def test_script_matches_expectations(self):
        for name, want in expected_sections().items():
            with self.subTest(sample=name):
                out = run_script(SAMPLES / name)
                cp, trend = out["change_point"], out["trend"]
                flags = cp["flags_before_and_after"]
                self.assertEqual(out["rows"], want["Rows"])
                self.assertEqual(cp["first_day_after"], want["Change point"])
                self.assertTrue(cp["significant"], "the change point should be clear")
                self.assertAlmostEqual(cp["per_record_before"], want["Time per record before"], places=3)
                self.assertAlmostEqual(cp["per_record_after"], want["Time per record after"], places=3)
                self.assertAlmostEqual(cp["change_pct"], want["Change percent"], places=1)
                self.assertAlmostEqual(out["correlation_duration_vs_records"],
                                       want["Correlation duration vs records"], places=3)
                self.assertAlmostEqual(trend["records_change_pct"], want["Records change percent"], places=1)
                self.assertAlmostEqual(trend["share_of_increase_from_volume_pct"],
                                       want["Share from volume percent"], places=0)
                self.assertEqual(flags["before"]["throttled_runs"], want["Throttled runs before"])
                self.assertEqual(flags["after"]["throttled_runs"], want["Throttled runs after"])
                self.assertEqual(out["flags"]["retries_total"], want["Retries total"])
                pattern = want["Pattern"]
                self.assertTrue(out["pattern"].startswith(pattern.split(",")[0]), out["pattern"])
                self.assertEqual("(growth)" in out["pattern"], "with growth" in pattern, out["pattern"])


def report_review_markers():
    markers = []
    for path in sorted(ROOT.rglob("*.md")):
        if ".git" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "REVIEW:" in line and "<!--" in line:
                markers.append(f"  {path.relative_to(ROOT)}:{number}")
    if markers:
        print(f"\n{len(markers)} REVIEW notes still open:")
        print("\n".join(markers))


if __name__ == "__main__":
    argv = [a for a in sys.argv if a != "--online"]
    result = unittest.main(argv=argv, exit=False, verbosity=2).result
    report_review_markers()
    sys.exit(0 if result.wasSuccessful() else 1)
