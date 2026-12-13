"""Generate a synthetic agent evidence file for CI artifacts."""

from __future__ import annotations

import json
import os
from pathlib import Path

from defect_attribution.domain.agent import run_agent_report
from defect_attribution.domain.facts import build_facts
from defect_attribution.domain.store import PlanStore
from tests.fixture_model import build_output

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    case = json.loads((ROOT / "examples" / "defect-attribution-case.json").read_text("utf-8"))
    facts = build_facts(case)
    station_id = facts["stations"][0]["station_id"]
    steps = [
        {"action": "tool", "tool": "defect_overview", "args": {}, "reason": "先读总览"},
        {
            "action": "tool",
            "tool": "station_detail",
            "args": {"station_id": station_id},
            "reason": "核对首个工位缺陷与 SPC 证据",
        },
        {"action": "final", "output": build_output(facts), "reason": "给出原因假设与复核顺序"},
    ]

    def decide(state: dict, trace: list[dict]) -> dict:
        return steps[len(trace)]

    os.environ.setdefault("DEFECT_ATTRIBUTION_DB", "build/agent-evidence.sqlite3")
    os.environ.setdefault("DEFECT_ATTRIBUTION_AGENT_EVIDENCE", "build/agent-evidence.json")
    store = PlanStore(ROOT / "build" / "agent-evidence.sqlite3")
    record = run_agent_report(case, decide=decide, store=store)
    print(record["report_id"], record["plan_sha256"], record["final_sha256"])


if __name__ == "__main__":
    main()




