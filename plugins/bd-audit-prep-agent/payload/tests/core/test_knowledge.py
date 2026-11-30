"""The knowledge base the judgment steps read before they work (knowledge/). These tests pin the
promises made to reviewers: every area has its file, every judgment skill reads it, the register says
when it was last reviewed, and nothing is marked Current without an official source."""
import re
from datetime import date

from audit_suite.core.paths import MODULE_FOLDERS, REPO_ROOT

K = REPO_ROOT / "knowledge"
REGISTER = K / "REGISTER.md"
JUDGMENT_SKILLS = {
    "01_Risk_Assessment": ".claude/skills/risk-assessment-memo-generator/SKILL.md",
    "02_Fraud_Brainstorming": ".claude/skills/fraud-risk-brainstorming-documenter/SKILL.md",
    "03_PBC_Requests": ".claude/skills/pbc-list-tracker-client-chase-agent/SKILL.md",
    "04_Confirmations": ".claude/skills/confirmation-management-agent/SKILL.md",
    "05_Leases": ".claude/skills/lease-contract-abstraction/SKILL.md",
    "06_Revenue_Contracts": ".claude/agents/revenue-contract-reviewer.md",
    "07_JE_Testing": ".claude/skills/je-testing-screener/SKILL.md",
}


def test_every_area_has_a_knowledge_file_listed_in_the_register():
    reg = REGISTER.read_text(encoding="utf-8")
    for folder in MODULE_FOLDERS.values():
        assert (K / f"{folder}.md").is_file(), folder
        assert f"knowledge/{folder}.md" in reg, folder


def test_every_judgment_skill_reads_its_knowledge_file_first():
    for area, skill in JUDGMENT_SKILLS.items():
        text = (REPO_ROOT / skill).read_text(encoding="utf-8")
        assert f"knowledge/{area}.md" in text and "knowledge/REGISTER.md" in text, skill


def test_register_states_its_review_dates():
    reg = REGISTER.read_text(encoding="utf-8")
    last = re.search(r"Last full review: \*\*(\d{4}-\d{2}-\d{2})\*\*", reg)
    nxt = re.search(r"Next review due: \*\*(\d{4}-\d{2}-\d{2})\*\*", reg)
    assert last and nxt
    assert date.fromisoformat(nxt.group(1)) > date.fromisoformat(last.group(1))


def test_nothing_is_current_without_an_official_source_link():
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 7 and cells[3].startswith("Current"):
            assert "](http" in cells[-1], line


def test_the_update_command_proposes_but_never_edits_audit_logic():
    text = (REPO_ROOT / ".claude/commands/update-knowledge.md").read_text(encoding="utf-8")
    assert "Must not edit" in text and "src/" in text and "knowledge/firm/" in text
    assert "pull request" in text


def test_every_supported_jurisdiction_is_checked_and_skills_ask_which_applies():
    import yaml
    src = yaml.safe_load((K / "sources.yaml").read_text(encoding="utf-8"))
    assert {"CA", "GB", "US"} <= {s.get("country") for s in src["national"]}
    for skill in JUDGMENT_SKILLS.values():
        assert "Engagement_Settings.xlsx" in (REPO_ROOT / skill).read_text(encoding="utf-8"), skill
