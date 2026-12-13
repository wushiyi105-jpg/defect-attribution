"""Deterministic SPC signals, defect concentration and cause hypotheses."""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from defect_attribution.domain import spec


class FactsError(ValueError):
    """Raised when defect facts cannot be turned into a review plan."""


def _num(value: Any, field: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FactsError(f"{field} must be a number")
    number = float(value)
    if minimum is not None and number < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return number


def _int(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FactsError(f"{field} must be an integer")
    if value < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return value


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FactsError(f"{field} must be a non-empty string")
    return value.strip()


def _obj(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise FactsError(f"{field} must be an object")
    return value


def _pick(source: dict[str, Any], key: str, field: str) -> Any:
    if key not in source:
        raise FactsError(f"missing field: {field}.{key}")
    return source[key]


def _list(value: Any, field: str, *, minimum: int = 1) -> list[Any]:
    if not isinstance(value, list) or len(value) < minimum:
        raise FactsError(f"{field} must list at least {minimum} entries")
    return value


def _day(value: Any, field: str) -> date:
    text = _text(value, field)
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise FactsError(f"{field} must be an ISO date") from exc


def _pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _signals(points: list[float], cl: float, ucl: float, lcl: float) -> dict[str, Any]:
    beyond_points = [value for value in points if value > ucl or value < lcl]
    longest_run = 0
    run = 0
    side = 0
    for value in points:
        current = 1 if value > cl else (-1 if value < cl else 0)
        if current != 0 and current == side:
            run += 1
        else:
            side = current
            run = 1 if current != 0 else 0
        longest_run = max(longest_run, run)
    up = 1
    down = 1
    streak = 1
    for index in range(1, len(points)):
        step = points[index] - points[index - 1]
        if step > 0:
            up += 1
            down = 1
        elif step < 0:
            down += 1
            up = 1
        else:
            up = 1
            down = 1
        streak = max(up, down)
    sigma = (ucl - cl) / 3.0
    mean = sum(points) / len(points)
    sigma_shift = abs(mean - cl) / sigma if sigma > 0 else 0.0
    run_flag = longest_run >= spec.RUN_LENGTH
    trend_flag = streak >= spec.TREND_LENGTH
    return {
        "beyond": len(beyond_points),
        "longest_run": longest_run,
        "run_flag": run_flag,
        "trend": streak,
        "trend_flag": trend_flag,
        "mean": mean,
        "sigma": sigma,
        "sigma_shift": sigma_shift,
        "anomalous": bool(beyond_points) or run_flag or trend_flag,
        "support": min(
            1.0,
            (len(beyond_points) + 0.5 * run_flag + 0.5 * trend_flag + 0.5 * min(sigma_shift, 2.0))
            / 2.0,
        ),
    }


def _station(raw: Any, index: int) -> dict[str, Any]:
    station = _obj(raw, f"stations[{index}]")
    return {
        "station_id": _text(_pick(station, "station_id", "station"), "station_id"),
        "name": _text(_pick(station, "name", "station"), "station.name"),
        "process": _text(_pick(station, "process", "station"), "station.process"),
    }


def _defect(raw: Any, index: int, stations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    defect = _obj(raw, f"defects[{index}]")
    station_id = _text(_pick(defect, "station_id", "defect"), "defect.station_id")
    if station_id not in stations:
        raise FactsError(f"unknown station_id: {station_id}")
    shift = _text(_pick(defect, "shift", "defect"), "defect.shift")
    if shift not in spec.SHIFTS:
        raise FactsError(f"defect.shift must be one of {spec.SHIFTS}")
    defect_type = _text(_pick(defect, "type", "defect"), "defect.type")
    if defect_type not in spec.DEFECT_TYPES:
        raise FactsError(f"defect.type must be one of {spec.DEFECT_TYPES}")
    severity = _text(_pick(defect, "severity", "defect"), "defect.severity")
    if severity not in spec.SEVERITY_WEIGHT:
        raise FactsError(f"defect.severity must be one of {tuple(spec.SEVERITY_WEIGHT)}")
    inspected = _int(_pick(defect, "inspected", "defect"), "defect.inspected", minimum=1)
    qty = _int(_pick(defect, "qty", "defect"), "defect.qty", minimum=1)
    if qty > inspected:
        raise FactsError("defect.qty must not exceed inspected")
    return {
        "defect_id": _text(_pick(defect, "defect_id", "defect"), "defect.defect_id"),
        "lot_id": _text(_pick(defect, "lot_id", "defect"), "defect.lot_id"),
        "station_id": station_id,
        "shift": shift,
        "type": defect_type,
        "severity": severity,
        "qty": qty,
        "inspected": inspected,
        "at": _day(_pick(defect, "at", "defect"), "defect.at"),
        "weighted": qty * spec.SEVERITY_WEIGHT[severity],
    }


def _chart(raw: Any, index: int, stations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    chart = _obj(raw, f"charts[{index}]")
    station_id = _text(_pick(chart, "station_id", "chart"), "chart.station_id")
    if station_id not in stations:
        raise FactsError(f"unknown chart station_id: {station_id}")
    cl = _num(_pick(chart, "cl", "chart"), "chart.cl")
    ucl = _num(_pick(chart, "ucl", "chart"), "chart.ucl")
    lcl = _num(_pick(chart, "lcl", "chart"), "chart.lcl")
    if not ucl > cl > lcl:
        raise FactsError("chart limits must satisfy ucl > cl > lcl")
    raw_points = _list(_pick(chart, "points", "chart"), "chart.points", minimum=12)
    points = [_num(value, "chart.points[]") for value in raw_points]
    signals = _signals(points, cl, ucl, lcl)
    return {
        "chart_id": _text(_pick(chart, "chart_id", "chart"), "chart.chart_id"),
        "station_id": station_id,
        "metric": _text(_pick(chart, "metric", "chart"), "chart.metric"),
        "unit": _text(_pick(chart, "unit", "chart"), "chart.unit"),
        "cl": cl,
        "ucl": ucl,
        "lcl": lcl,
        "points": points,
        **signals,
    }


def _events(raw: Any, field: str, stations: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    if raw is None:
        return []
    entries = _list(raw, field, minimum=0) if raw else []
    events: list[dict[str, Any]] = []
    for index, item in enumerate(entries):
        event = _obj(item, f"{field}[{index}]")
        station_id = _text(_pick(event, "station_id", field), f"{field}.station_id")
        if station_id not in stations:
            raise FactsError(f"unknown {field} station_id: {station_id}")
        events.append(
            {
                "station_id": station_id,
                "label": _text(_pick(event, "label", field), f"{field}.label"),
                "at": _day(_pick(event, "at", field), f"{field}.at"),
            }
        )
    return events


def _recent(events: list[dict[str, Any]], defects: list[dict[str, Any]], station_id: str) -> bool:
    days = [item["at"] for item in defects if item["station_id"] == station_id]
    for event in events:
        if event["station_id"] != station_id:
            continue
        for day in days:
            delta = (day - event["at"]).days
            if 0 <= delta <= spec.RECENT_DAYS:
                return True
    return False


def _station_line(station: dict[str, Any]) -> str:
    return (
        f"{station['station_id']} {station['name']}：缺陷 {station['qty']} 件，"
        f"受检 {station['inspected']} 件，不良率 {_pct(station['rate'], 2)}，"
        f"重大 {station['critical']} 起，{station['chart_id'] or '无控制图'} "
        f"越界 {station['beyond']} 点"
    )


def build_facts(case: dict[str, Any]) -> dict[str, Any]:
    facts = _obj(_pick(case, "facts", "facts"), "facts")
    plant = _obj(_pick(facts, "plant", "facts"), "plant")
    policy = _obj(_pick(facts, "policy", "facts"), "policy")
    as_of = _text(_pick(facts, "as_of", "facts"), "facts.as_of")
    synthetic = bool(facts.get("synthetic", False))
    plant_name = _text(_pick(plant, "name", "plant"), "plant.name")
    line = _text(_pick(plant, "line", "plant"), "plant.line")
    product = _text(_pick(plant, "product", "plant"), "plant.product")
    policy_version = _text(_pick(policy, "version", "policy"), "policy.version")
    window = _text(_pick(policy, "window", "policy"), "policy.window")

    raw_stations = _list(_pick(facts, "stations", "facts"), "facts.stations", minimum=3)
    stations: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for index, item in enumerate(raw_stations):
        station = _station(item, index)
        if station["station_id"] in stations:
            raise FactsError(f"duplicate station_id: {station['station_id']}")
        stations[station["station_id"]] = {**station, "defects": [], "charts": []}
        order.append(station["station_id"])

    raw_defects = _list(_pick(facts, "defects", "facts"), "facts.defects", minimum=3)
    defects: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(raw_defects):
        defect = _defect(item, index, stations)
        if defect["defect_id"] in seen:
            raise FactsError(f"duplicate defect_id: {defect['defect_id']}")
        seen.add(defect["defect_id"])
        defects.append(defect)
        stations[defect["station_id"]]["defects"].append(defect)

    raw_charts = _list(_pick(facts, "charts", "facts"), "facts.charts", minimum=2)
    charts: list[dict[str, Any]] = []
    for index, item in enumerate(raw_charts):
        chart = _chart(item, index, stations)
        charts.append(chart)
        stations[chart["station_id"]]["charts"].append(chart)

    context = _obj(facts.get("context", {}), "facts.context")
    maintenance = _events(context.get("maintenance"), "context.maintenance", stations)
    material_changes = _events(
        context.get("material_changes"), "context.material_changes", stations
    )

    total_qty = sum(item["qty"] for item in defects)
    total_inspected = sum(item["inspected"] for item in defects)
    total_weighted = sum(item["weighted"] for item in defects)
    defect_rate = total_qty / total_inspected

    for station_id in order:
        station = stations[station_id]
        items = station["defects"]
        station["qty"] = sum(item["qty"] for item in items)
        station["inspected"] = sum(item["inspected"] for item in items)
        station["weighted"] = sum(item["weighted"] for item in items)
        station["rate"] = station["qty"] / station["inspected"] if station["inspected"] else 0.0
        station["critical"] = sum(1 for item in items if item["severity"] == "critical")
        station["types"] = sorted({item["type"] for item in items}, key=spec.DEFECT_TYPES.index)
        station["shifts"] = {shift: 0 for shift in spec.SHIFTS}
        for item in items:
            station["shifts"][item["shift"]] += item["qty"]
        station["maintenance"] = _recent(maintenance, items, station_id)
        station["material"] = _recent(material_changes, items, station_id)
        top_shift = max(station["shifts"].values()) if station["shifts"] else 0
        station["shift_concentration"] = (
            station["qty"] >= 20 and top_shift / station["qty"] >= 0.6
        )
        station["charts"] = sorted(station["charts"], key=lambda chart: chart["chart_id"])
        station["beyond"] = sum(chart["beyond"] for chart in station["charts"])
        station["support"] = max(
            (chart["support"] for chart in station["charts"]), default=0.0
        )
        station["chart_id"] = station["charts"][0]["chart_id"] if station["charts"] else ""

    candidates: list[dict[str, Any]] = []
    for station_id in order:
        station = stations[station_id]
        mechanisms = sorted(
            {
                mechanism
                for defect_type in station["types"]
                for mechanism in spec.TYPE_MECHANISMS[defect_type]
            },
            key=spec.MECHANISMS.index,
        )
        local: list[dict[str, Any]] = []
        for mechanism in mechanisms:
            related = [
                item
                for item in station["defects"]
                if mechanism in spec.TYPE_MECHANISMS[item["type"]]
            ]
            mech_qty = sum(item["qty"] for item in related)
            mech_weighted = sum(item["weighted"] for item in related)
            mech_critical = sum(1 for item in related if item["severity"] == "critical")
            mech_major = sum(item["qty"] for item in related if item["severity"] == "major")
            defect_part = spec.PART_MAX[spec.PART_DEFECT] * mech_weighted / total_weighted
            severity_part = spec.PART_MAX[spec.PART_SEVERITY] * (
                0.5 * (1.0 if mech_critical else 0.0)
                + 0.5 * (mech_major / mech_qty if mech_qty else 0.0)
            )
            spc_part = (
                spec.PART_MAX[spec.PART_SPC]
                * station["support"]
                * spec.MECH_SPC_WEIGHT[mechanism]
            )
            context_score = min(
                1.0,
                0.6 * station["maintenance"] * spec.MECH_MAINT_WEIGHT[mechanism]
                + 0.3 * station["material"] * spec.MECH_MATERIAL_WEIGHT[mechanism]
                + 0.3 * station["shift_concentration"],
            )
            context_part = spec.PART_MAX[spec.PART_CONTEXT] * context_score
            score = defect_part + spc_part + severity_part + context_part
            if score < spec.CANDIDATE_MIN_SCORE:
                continue
            local.append(
                {
                    "station_id": station_id,
                    "station_name": station["name"],
                    "process": station["process"],
                    "mechanism": mechanism,
                    "mechanism_label": spec.MECH_LABELS[mechanism],
                    "mechanism_hint": spec.MECH_HINTS[mechanism],
                    "score": score,
                    "critical": mech_critical,
                    "defect_qty": mech_qty,
                    "defect_weighted": mech_weighted,
                    "parts": {
                        spec.PART_DEFECT: defect_part,
                        spec.PART_SPC: spc_part,
                        spec.PART_SEVERITY: severity_part,
                        spec.PART_CONTEXT: context_part,
                    },
                }
            )
        local.sort(key=lambda item: (-item["score"], spec.MECHANISMS.index(item["mechanism"])))
        for rank, candidate in enumerate(local[: spec.MAX_MECH_PER_STATION]):
            candidate["station_rank"] = rank
            candidates.append(candidate)

    if not candidates:
        raise FactsError("no cause hypothesis passes the evidence threshold")

    total_score = sum(item["score"] for item in candidates) or 1.0
    for candidate in candidates:
        candidate["blocking"] = candidate["score"] >= spec.BLOCK_SCORE or (
            candidate["critical"] > 0 and candidate["station_rank"] == 0
        )

    candidates.sort(
        key=lambda item: (
            0 if item["blocking"] else 1,
            -item["score"],
            order.index(item["station_id"]),
            spec.MECHANISMS.index(item["mechanism"]),
        )
    )
    counters = {mechanism: 0 for mechanism in spec.MECHANISMS}
    items: list[dict[str, Any]] = []
    for candidate in candidates:
        station = stations[candidate["station_id"]]
        counters[candidate["mechanism"]] += 1
        item_id = f"{candidate['mechanism']}-{counters[candidate['mechanism']]:02d}"
        score = candidate["score"]
        score_text = f"{_fmt(score)}/100 分"
        share_text = _pct(score / total_score)
        signal_text = f"SPC 越界 {station['beyond']} 点"
        metric_text = (
            f"缺陷 {candidate['defect_qty']} 件 / 重大 {candidate['critical']} 起 / "
            f"越界 {station['beyond']} 点"
        )
        value_text = (
            f"假设 {score_text}，{candidate['station_id']} 缺陷 "
            f"{candidate['defect_qty']} 件，{signal_text}"
        )
        if not spec.LIMITS["value_text"][0] <= len(value_text) <= spec.LIMITS["value_text"][1]:
            raise FactsError(
                f"{item_id} value_text length {len(value_text)} out of limits"
            )
        evidence = _station_line(station)
        if not spec.LIMITS["evidence"][0] <= len(evidence) <= spec.LIMITS["evidence"][1]:
            raise FactsError(f"{item_id} evidence length {len(evidence)} out of limits")
        items.append(
            {
                "item_id": item_id,
                "station_id": candidate["station_id"],
                "station_name": candidate["station_name"],
                "process": candidate["process"],
                "mechanism": candidate["mechanism"],
                "mechanism_label": candidate["mechanism_label"],
                "mechanism_hint": candidate["mechanism_hint"],
                "mechanism_code": candidate["mechanism"],
                "blocking": candidate["blocking"],
                "score": score,
                "score_text": score_text,
                "share": score / total_score,
                "share_text": share_text,
                "signal_text": signal_text,
                "metric_text": metric_text,
                "value_text": value_text,
                "value_anchor": value_text,
                "evidence": evidence,
                "anchors": [score_text, share_text, signal_text],
                "parts": candidate["parts"],
                "defect_qty": candidate["defect_qty"],
                "critical": candidate["critical"],
                "numbers": {
                    "score": score,
                    "share": score / total_score,
                    "defect_qty": float(candidate["defect_qty"]),
                    "critical": float(candidate["critical"]),
                    "beyond": float(station["beyond"]),
                    "station_qty": float(station["qty"]),
                },
            }
        )

    blocking_ids = [item["item_id"] for item in items if item["blocking"]]
    blocking = len(blocking_ids)

    parts: list[dict[str, Any]] = []
    for part_key in spec.PART_ORDER:
        amount = sum(item["parts"][part_key] for item in items)
        parts.append(
            {
                "part_key": part_key,
                "label": spec.PART_LABELS[part_key],
                "amount": amount,
                "score_text": f"{_fmt(amount)} 分",
                "share": amount / total_score,
                "share_text": _pct(amount / total_score),
                "formula": f"四维证据上限 {spec.PART_MAX[part_key]:.0f} 分",
            }
        )
    part_sum = sum(part["amount"] for part in parts)
    if abs(part_sum - sum(item["score"] for item in items)) > 0.01:
        raise FactsError("composition parts do not add up to the hypothesis total")

    station_count = sum(1 for station_id in order if stations[station_id]["defects"])
    anomalous = [chart for chart in charts if chart["anomalous"]]
    distribution = f"{blocking} 条优先、{len(items) - blocking} 条跟进"
    verdict = (
        f"优先复核 {blocking} 条假设（含关键缺陷工位首位假设），"
        f"其余 {len(items) - blocking} 条列入跟进"
    )

    trace_parts = [
        f"{plant_name} {line} 产品 {product} 缺陷复核 {policy_version} 窗口 {window} "
        f"{as_of} 工位 {station_count} 个 缺陷 {len(defects)} 起",
        f"缺陷加权 轻微 1 严重 3 重大 6 合计 {_fmt(total_weighted)} 不良率 {_pct(defect_rate, 2)}",
    ]
    for station_id in order:
        station = stations[station_id]
        if not station["defects"]:
            continue
        trace_parts.append(_station_line(station))
        for defect in station["defects"]:
            trace_parts.append(
                f"{defect['defect_id']} {defect['lot_id']} {defect['station_id']} "
                f"{defect['shift']} 班 {spec.TYPE_LABELS[defect['type']]} "
                f"{spec.SEVERITY_LABELS[defect['severity']]} {defect['qty']} 件"
            )
    for chart in charts:
        trace_parts.append(
            f"{chart['chart_id']} {chart['station_id']} {chart['metric']} CL {chart['cl']} "
            f"UCL {chart['ucl']} LCL {chart['lcl']} 越界 {chart['beyond']} 点 "
            f"连续 {chart['longest_run']} 点 趋势 {chart['trend']} 点 "
            f"均值偏移 {_fmt(chart['sigma_shift'])} 倍标准差"
        )
    for rule in spec.RULES:
        trace_parts.append(f"{rule['code']} {rule['text']}")
    trace_text = "\n".join(trace_parts)

    counts = {
        "stations": station_count,
        "defects": len(defects),
        "charts": len(charts),
        "anomalous": len(anomalous),
        "candidates": len(items),
        "items": len(items),
        "blocking": blocking,
        "watch": len(items) - blocking,
        "parts": len(parts),
        "rules": len(spec.RULES),
        "critical": sum(1 for item in defects if item["severity"] == "critical"),
    }

    anchors = {
        "defects_text": f"缺陷 {len(defects)} 起",
        "qty_text": f"不良 {total_qty} 件",
        "rate_text": f"不良率 {_pct(defect_rate, 2)}",
        "stations_text": f"涉及 {station_count} 个工位",
        "spc_text": f"SPC 异常 {len(anomalous)} 张",
        "items_text": f"候选 {len(items)} 条",
        "blocking_text": f"优先复核 {blocking} 条",
        "distribution_text": distribution,
        "policy_version": policy_version,
        "window": window,
        "verdict": verdict,
    }

    busy = {
        "as_of": as_of,
        "synthetic": synthetic,
        "plant": {"name": plant_name, "line": line, "product": product},
        "policy": {"version": policy_version, "window": window},
        "stations": [
            {
                key: value
                for key, value in stations[station_id].items()
                if key not in {"defects", "charts"}
            }
            for station_id in order
        ],
        "charts": [
            {
                key: chart[key]
                for key in (
                    "chart_id",
                    "station_id",
                    "metric",
                    "unit",
                    "cl",
                    "ucl",
                    "lcl",
                    "beyond",
                    "longest_run",
                    "run_flag",
                    "trend",
                    "trend_flag",
                    "sigma_shift",
                    "anomalous",
                    "support",
                    "points",
                )
            }
            for chart in charts
        ],
        "items": items,
        "defects": [
            {
                "defect_id": item["defect_id"],
                "lot_id": item["lot_id"],
                "station_id": item["station_id"],
                "shift": item["shift"],
                "type": item["type"],
                "severity": item["severity"],
                "qty": item["qty"],
                "inspected": item["inspected"],
                "at": item["at"].isoformat(),
                "weighted": item["weighted"],
            }
            for item in defects
        ],
        "item_ids": [item["item_id"] for item in items],
        "blocking_ids": blocking_ids,
        "composition": parts,
        "totals": {
            "defects": len(defects),
            "qty": total_qty,
            "inspected": total_inspected,
            "rate": defect_rate,
            "weighted": total_weighted,
            "score": sum(item["score"] for item in items),
            "candidates": len(items),
            "blocking": blocking,
            "critical": counts["critical"],
        },
        "anchors": anchors,
        "counts": counts,
        "verdict": verdict,
        "trace_text": trace_text,
    }

    numbers: set[float] = set()
    _collect_numbers(busy, numbers)
    busy["allowed_numbers"] = sorted(numbers)
    return busy


def _collect_numbers(value: Any, out: set[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(round(float(value), 4))
        return
    if isinstance(value, str):
        for token in re.findall(r"\d+(?:\.\d+)?", value):
            out.add(round(float(token), 4))
        return
    if isinstance(value, dict):
        for item in value.values():
            _collect_numbers(item, out)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _collect_numbers(item, out)


__all__ = ["FactsError", "build_facts"]
