"""Deterministic evidence tests: SPC signals, hypothesis ranking and composition."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from defect_attribution.domain import spec
from defect_attribution.domain.facts import FactsError, build_facts


def _by_id(facts: dict[str, Any], item_id: str) -> dict[str, Any]:
    return next(item for item in facts["items"] if item["item_id"] == item_id)


def test_spc_signals_are_counted_per_chart(facts: dict[str, Any]) -> None:
    charts = {chart["chart_id"]: chart for chart in facts["charts"]}
    assert charts["SPC-20-OD"]["beyond"] == 3
    assert charts["SPC-20-OD"]["longest_run"] == 12
    assert charts["SPC-20-OD"]["support"] == pytest.approx(1.0)
    assert charts["SPC-30-FL"]["beyond"] == 2
    assert charts["SPC-40-BR"]["beyond"] == 0
    assert charts["SPC-40-BR"]["run_flag"] is True
    assert charts["SPC-50-TQ"]["anomalous"] is False
    assert facts["counts"]["anomalous"] == 4


def test_defect_totals_and_rate(facts: dict[str, Any]) -> None:
    assert facts["totals"]["defects"] == 13
    assert facts["totals"]["qty"] == 150
    assert facts["totals"]["inspected"] == 9900
    assert facts["totals"]["rate"] == pytest.approx(150 / 9900)
    assert facts["totals"]["weighted"] == pytest.approx(405.0)
    assert facts["anchors"]["rate_text"] == "不良率 1.52%"
    assert facts["anchors"]["qty_text"] == "不良 150 件"


def test_hypotheses_are_ranked_blocking_first(facts: dict[str, Any]) -> None:
    assert facts["counts"]["items"] == 10
    assert facts["counts"]["blocking"] == 5
    assert facts["counts"]["watch"] == 5
    assert facts["blocking_ids"] == ["MW-01", "MW-02", "MP-01", "MP-02", "MW-03"]
    assert facts["item_ids"][:5] == facts["blocking_ids"]
    blocking = [item for item in facts["items"] if item["blocking"]]
    watch = [item for item in facts["items"] if not item["blocking"]]
    assert [item["score"] for item in blocking] == sorted(
        (item["score"] for item in blocking), reverse=True
    )
    assert [item["score"] for item in watch] == sorted(
        (item["score"] for item in watch), reverse=True
    )
    assert blocking[0]["station_id"] == "ST-20"
    assert blocking[0]["mechanism_code"] == spec.MECH_TOOL
    assert blocking[0]["score"] == pytest.approx(69.45, abs=0.01)
    assert blocking[0]["share_text"] == "16.1%"


def test_only_two_hypotheses_per_station_are_kept(facts: dict[str, Any]) -> None:
    counts: dict[str, int] = {}
    for item in facts["items"]:
        counts[item["station_id"]] = counts.get(item["station_id"], 0) + 1
    assert max(counts.values()) <= spec.MAX_MECH_PER_STATION
    assert set(counts) == {"ST-10", "ST-20", "ST-30", "ST-40", "ST-50"}


def test_critical_station_forces_its_top_hypothesis(facts: dict[str, Any]) -> None:
    forced = _by_id(facts, "MW-03")
    assert forced["station_id"] == "ST-40"
    assert forced["blocking"] is True
    assert forced["score"] < spec.BLOCK_SCORE
    assert forced["critical"] >= 1


def test_composition_parts_add_up_to_total_score(facts: dict[str, Any]) -> None:
    parts = facts["composition"]
    assert [part["part_key"] for part in parts] == list(spec.PART_ORDER)
    assert sum(part["amount"] for part in parts) == pytest.approx(
        facts["totals"]["score"], abs=0.01
    )
    assert parts[0]["score_text"] == "77.33 分"
    assert parts[1]["score_text"] == "179.75 分"
    assert parts[2]["score_text"] == "136.00 分"
    assert parts[3]["score_text"] == "37.60 分"
    assert parts[1]["label"] == "控制图证据"
    assert facts["totals"]["score"] == pytest.approx(430.68, abs=0.01)


def test_each_hypothesis_carries_traceable_evidence(facts: dict[str, Any]) -> None:
    for item in facts["items"]:
        assert item["evidence"] in facts["trace_text"]
        assert 10 <= len(item["evidence"]) <= 100
        assert len(item["anchors"]) == 3
        assert item["value_text"].startswith("假设 ")
        assert 8 <= len(item["value_text"]) <= 80
        assert item["mechanism_code"] == item["mechanism"]


def test_unknown_station_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["defects"][0]["station_id"] = "ST-99"
    with pytest.raises(FactsError, match="unknown station_id"):
        build_facts(broken)


def test_duplicate_defect_id_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["defects"][1]["defect_id"] = broken["facts"]["defects"][0]["defect_id"]
    with pytest.raises(FactsError, match="duplicate defect_id"):
        build_facts(broken)


def test_quantity_above_inspected_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    item = broken["facts"]["defects"][0]
    item["qty"] = item["inspected"] + 1
    with pytest.raises(FactsError, match="must not exceed inspected"):
        build_facts(broken)


def test_chart_limits_must_be_ordered(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["charts"][0]["ucl"] = broken["facts"]["charts"][0]["cl"] - 1
    with pytest.raises(FactsError, match="ucl > cl > lcl"):
        build_facts(broken)


def test_fewer_than_three_stations_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["stations"] = broken["facts"]["stations"][:2]
    with pytest.raises(FactsError, match="at least 3 entries"):
        build_facts(broken)
