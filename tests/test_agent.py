"""Stage C tests: read-only tools, tool-or-final plan, replay and pages."""

from __future__ import annotations

import json

import pytest

from defect_attribution.domain.agent import confirm_agent, run_agent_report
from defect_attribution.domain.engine import TamperError
from defect_attribution.domain.facts import build_facts
from defect_attribution.domain.plan import PlanError
from defect_attribution.domain.store import PlanStore
from defect_attribution.domain.tools import ToolArgumentError, ToolNotFoundError, ToolRegistry
from tests.fixture_model import build_output


def test_seven_tools_and_argument_errors(case: dict, facts: dict) -> None:
    registry = ToolRegistry(facts, case["sources"])
    assert len(registry.describe()) == 7
    overview = registry.call("defect_overview", {})["observation"]
    assert overview["plant"]["name"] == facts["plant"]["name"]
    assert overview["totals"]["rate"] == facts["totals"]["rate"]
    station = facts["stations"][0]
    detail = registry.call("station_detail", {"station_id": station["station_id"]})["observation"]
    assert detail["name"] == station["name"] and detail["process"]
    chart = registry.call(
        "chart_detail", {"chart_id": facts["charts"][0]["chart_id"]}
    )["observation"]
    assert chart["points"] and chart["ucl"] > chart["lcl"]
    defect = registry.call(
        "defect_detail", {"defect_id": facts["defects"][0]["defect_id"]}
    )["observation"]
    assert defect["lot_id"] and defect["qty"] >= 1
    item = registry.call("hypothesis_detail", {"item_id": facts["item_ids"][0]})["observation"]
    assert item["mechanism_code"] in {"MW", "MF", "MM", "MH", "MP"}
    part = registry.call(
        "composition_detail", {"part_key": facts["composition"][0]["part_key"]}
    )["observation"]
    assert part["score_text"]
    source = registry.call("source_lookup", {"source_id": "S1"})["observation"]
    assert source["version"]
    with pytest.raises(ToolNotFoundError):
        registry.call("missing", {})
    with pytest.raises(ToolArgumentError):
        registry.call("hypothesis_detail", {"item_id": "NOPE"})
    with pytest.raises(ToolArgumentError):
        registry.call("defect_overview", {"x": 1})


def test_plan_requires_two_distinct_tools(case: dict, tmp_path) -> None:
    facts = build_facts(case)
    store = PlanStore(tmp_path / "plans.sqlite3")
    steps = iter(
        [
            {"action": "tool", "tool": "defect_overview", "args": {}, "reason": "总览"},
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    with pytest.raises(PlanError):
        run_agent_report(case, decide=lambda state, trace: next(steps), store=store)


def test_agent_run_and_confirm_replay(case: dict, tmp_path) -> None:
    facts = build_facts(case)
    store = PlanStore(tmp_path / "plans.sqlite3")
    station_id = facts["stations"][0]["station_id"]
    steps = iter(
        [
            {"action": "tool", "tool": "defect_overview", "args": {}, "reason": "总览"},
            {
                "action": "tool",
                "tool": "station_detail",
                "args": {"station_id": station_id},
                "reason": "工位",
            },
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    record = run_agent_report(case, decide=lambda state, trace: next(steps), store=store)
    assert record["status"] == "model_validated"
    assert record["agent_plan"]["summary"]["tools"] == ["defect_overview", "station_detail"]
    assert len(record["plan_sha256"]) == 64
    assert len(record["final_sha256"]) == 64
    assert confirm_agent(record["report_id"], store)["status"] == "confirmed"


def test_confirm_rejects_tampered_observation(case: dict, tmp_path) -> None:
    facts = build_facts(case)
    store = PlanStore(tmp_path / "plans.sqlite3")
    station_id = facts["stations"][0]["station_id"]
    steps = iter(
        [
            {"action": "tool", "tool": "defect_overview", "args": {}, "reason": "总览"},
            {
                "action": "tool",
                "tool": "station_detail",
                "args": {"station_id": station_id},
                "reason": "工位",
            },
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    record = run_agent_report(case, decide=lambda state, trace: next(steps), store=store)
    plan = record["marks"]["agent_plan"]
    plan["trace"][1]["observation"]["name"] = "被篡改的工位"
    store.save({**record, "marks": {**record["marks"], "agent_plan": plan}})
    with pytest.raises(TamperError):
        confirm_agent(record["report_id"], store)


def test_agent_http_and_pages(client, case: dict, facts: dict, served) -> None:
    station_id = facts["stations"][0]["station_id"]
    served.queue[:] = [
        json.dumps(
            {"action": "tool", "tool": "defect_overview", "args": {}, "reason": "总览"},
            ensure_ascii=False,
        ),
        json.dumps(
            {
                "action": "tool",
                "tool": "station_detail",
                "args": {"station_id": station_id},
                "reason": "工位",
            },
            ensure_ascii=False,
        ),
        json.dumps(
            {"action": "final", "output": build_output(facts), "reason": "结论"},
            ensure_ascii=False,
        ),
    ]
    response = client.post("/agent/reports", json=case)
    assert response.status_code == 200
    body = response.json()
    assert body["steps"] == 3
    assert body["tools"] == ["defect_overview", "station_detail"]
    for path in ("/", "/workbench", "/intake", "/reports-page", "/agent", "/settings", "/about"):
        assert client.get(path).status_code == 200
    assert client.get(body["page"]).status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_agent_endpoint_maps_plan_error(client, case: dict, facts: dict, served) -> None:
    served.queue[:] = [
        json.dumps(
            {
                "action": "final",
                "output": build_output(facts),
                "reason": "跳步",
            },
            ensure_ascii=False,
        )
    ]
    response = client.post("/agent/reports", json=case)
    assert response.status_code == 422
    assert "final before any successful tool call" in response.json()["detail"]


def test_settings_api_masks_key(client, monkeypatch) -> None:
    for name in (
        "LLM_BASE_URL",
        "LLM_MODEL",
        "LLM_API_KEY",
        "DEFECT_ATTRIBUTION_MODEL_BASE_URL",
        "DEFECT_ATTRIBUTION_MODEL_API_KEY",
        "DEFECT_ATTRIBUTION_MODEL_NAME",
        "DEFECT_ATTRIBUTION_MODEL_TIMEOUT",
    ):
        monkeypatch.setenv(name, "")
    saved = client.post(
        "/settings/api",
        json={
            "base_url": "http://127.0.0.1:9/v1",
            "model": "synthetic-model",
            "api_key": "sk-synthetic-1234",
        },
    )
    assert saved.status_code == 200
    view = saved.json()
    assert view["key_masked"].endswith("1234")
    assert view["source"] == "database"
    assert client.get("/settings/api").json()["has_key"] is True
    cleared = client.delete("/settings/key").json()
    assert cleared["has_key"] is False
