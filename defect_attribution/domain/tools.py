"""Read-only evidence tools for defect-attribution."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

TOOL_VERSION = "1.0"
TOOL_STEP_LIMIT = 5


class ToolError(ValueError):
    """Unknown tool, bad arguments or unavailable object."""


class ToolNotFoundError(ToolError):
    """The requested tool is not registered."""


class ToolArgumentError(ToolError):
    """Arguments do not match the tool contract."""


def _sha(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolArgumentError(f"argument {key} must be a non-empty string")
    return value.strip()


def _only(args: dict[str, Any], keys: tuple[str, ...]) -> None:
    extra = [key for key in args if key not in keys]
    if extra:
        raise ToolArgumentError(f"unexpected arguments: {sorted(extra)}")


class ToolRegistry:
    """Deterministic read-only view over the recomputed defect evidence."""

    def __init__(self, facts: dict[str, Any], source_refs: list[dict[str, Any]]) -> None:
        self.facts = facts
        self.source_refs = source_refs
        self._stations = {row["station_id"]: row for row in facts["stations"]}
        self._charts = {row["chart_id"]: row for row in facts["charts"]}
        self._defects = {row["defect_id"]: row for row in facts["defects"]}
        self._items = {row["item_id"]: row for row in facts["items"]}
        self._parts = {row["part_key"]: row for row in facts["composition"]}
        self._tools: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {
            "defect_overview": (
                "总览：工厂产线、政策窗口、缺陷起数、不良率、SPC 异常图、候选与优先条目",
                self._overview,
            ),
            "station_detail": (
                "按工位编号读取缺陷件数、受检数、不良率、重大起数、类型、班次与控制图摘要",
                self._station,
            ),
            "chart_detail": (
                "按控制图编号读取 CL/UCL/LCL、越界点、连续/趋势信号与原始点",
                self._chart,
            ),
            "defect_detail": (
                "按缺陷编号读取批次、工位、班次、类型、严重度、数量与日期",
                self._defect,
            ),
            "hypothesis_detail": (
                "按假设条目编号读取机制、得分、占比、锚点、证据原文与四段构成",
                self._item,
            ),
            "composition_detail": ("按构成键读取四类证据得分、占比与算式", self._part),
            "source_lookup": ("按 S 序号读取来源名称与版本", self._source),
        }

    def describe(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "description": desc} for name, (desc, _) in sorted(self._tools.items())
        ]

    def call(self, name: Any, args: Any) -> dict[str, Any]:
        if not isinstance(name, str) or name not in self._tools:
            raise ToolNotFoundError(f"unknown tool: {name!r}")
        if not isinstance(args, dict):
            raise ToolArgumentError("arguments must be an object")
        _, handler = self._tools[name]
        observation = handler(args)
        return {
            "tool": name,
            "args": args,
            "observation": observation,
            "observation_sha256": _sha(observation),
        }

    def _overview(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        facts = self.facts
        return {
            "as_of": facts["as_of"],
            "plant": dict(facts["plant"]),
            "policy": dict(facts["policy"]),
            "counts": dict(facts["counts"]),
            "totals": dict(facts["totals"]),
            "verdict": facts["verdict"],
            "anchors": dict(facts["anchors"]),
            "item_ids": list(facts["item_ids"]),
            "blocking_ids": list(facts["blocking_ids"]),
        }

    def _row(
        self, mapping: dict[str, dict[str, Any]], args: dict[str, Any], key: str
    ) -> dict[str, Any]:
        value = _str(args, key)
        _only(args, (key,))
        row = mapping.get(value)
        if row is None:
            raise ToolArgumentError(f"unknown {key}: {value}")
        return dict(row)

    def _station(self, args: dict[str, Any]) -> dict[str, Any]:
        row = self._row(self._stations, args, "station_id")
        row["defect_ids"] = [
            item["defect_id"]
            for item in self._defects.values()
            if item["station_id"] == row["station_id"]
        ]
        row["chart_ids"] = [
            chart["chart_id"]
            for chart in self._charts.values()
            if chart["station_id"] == row["station_id"]
        ]
        return row

    def _chart(self, args: dict[str, Any]) -> dict[str, Any]:
        return self._row(self._charts, args, "chart_id")

    def _defect(self, args: dict[str, Any]) -> dict[str, Any]:
        return self._row(self._defects, args, "defect_id")

    def _item(self, args: dict[str, Any]) -> dict[str, Any]:
        return self._row(self._items, args, "item_id")

    def _part(self, args: dict[str, Any]) -> dict[str, Any]:
        return self._row(self._parts, args, "part_key")

    def _source(self, args: dict[str, Any]) -> dict[str, Any]:
        source_id = _str(args, "source_id")
        _only(args, ("source_id",))
        if not source_id.startswith("S") or not source_id[1:].isdigit():
            raise ToolArgumentError("source_id must look like S1")
        position = int(source_id[1:]) - 1
        if position < 0 or position >= len(self.source_refs):
            raise ToolArgumentError(f"unknown source: {source_id}")
        return {"source_id": source_id, **self.source_refs[position]}


__all__ = [
    "TOOL_STEP_LIMIT",
    "TOOL_VERSION",
    "ToolArgumentError",
    "ToolError",
    "ToolNotFoundError",
    "ToolRegistry",
]
