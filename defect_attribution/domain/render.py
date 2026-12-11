"""Markdown rendering for the defect cause review plan."""
from __future__ import annotations

from typing import Any

from defect_attribution.domain import spec


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def render_markdown(facts: dict[str, Any], output: dict[str, Any], meta: dict[str, Any]) -> str:
    plant = facts["plant"]
    policy = facts["policy"]
    anchors = facts["anchors"]
    counts = facts["counts"]
    totals = facts["totals"]
    items = facts["items"]
    findings = output["findings"]
    by_id = {item["item_id"]: item for item in items}
    stations = [station for station in facts["stations"] if station.get("defects")]

    lines: list[str] = []
    lines.append(f"# {spec.ARTIFACT_KIND} · {plant['name']}")
    lines.append("")
    lines.append(
        f"- 计划编号：`{meta['report_id']}`　版本：v{meta['version']}　状态：{meta['status']}"
    )
    lines.append(
        f"- 产线：{plant['line']}　产品：{plant['product']}　统计窗口：{policy['window']}　"
        f"口径：{policy['version']}"
    )
    lines.append(
        f"- 门禁：{meta['gate_checks']} 项 / 未通过 {len(meta['gate_failed'])} 项　"
        f"模型请求：{meta['model_requests']} 次"
    )
    lines.append("")

    lines.append("## 1. 复核结论")
    lines.append("")
    lines.append(output["summary"])
    lines.append("")
    lines.append(
        f"程序结论：{anchors['verdict']}；SPC 异常 {counts['anomalous']} 张，"
        f"候选假设 {counts['items']} 条（{anchors['distribution_text']}）。"
    )
    lines.append("")

    lines.append("## 2. 工位与缺陷分布")
    lines.append("")
    lines.append(
        "缺陷按轻微 1、严重 3、重大 6 加权；工位加权占比决定缺陷分布证据得分，"
        "出现重大缺陷的工位其首位机制假设强制进入优先复核。"
    )
    lines.append("")
    lines.extend(
        _table(
            ["工位", "工序", "缺陷件数", "受检件数", "不良率", "重大缺陷", "加权缺陷"],
            [
                [
                    f"{station['station_id']} {station['name']}",
                    station["process"],
                    str(station["qty"]),
                    str(station["inspected"]),
                    _pct(station["rate"], 2),
                    str(station["critical"]),
                    _fmt(station["weighted"]),
                ]
                for station in stations
            ],
        )
    )
    lines.append("")
    lines.append(
        f"合计：{anchors['defects_text']}，{anchors['qty_text']}，{anchors['rate_text']}，"
        f"{anchors['stations_text']}。"
    )
    lines.append("")

    lines.append("## 3. SPC 控制图信号")
    lines.append("")
    lines.append(
        "单点超出 UCL/LCL 记为越界；连续 7 点同侧记为连续；6 点单调记为趋势；"
        "均值偏移按 (均值-CL)/((UCL-CL)/3) 计算。"
    )
    lines.append("")
    lines.extend(
        _table(
            ["控制图", "工位", "指标", "CL", "UCL", "LCL", "越界", "最长连续", "趋势", "均值偏移"],
            [
                [
                    chart["chart_id"],
                    chart["station_id"],
                    f"{chart['metric']}（{chart['unit']}）",
                    f"{chart['cl']:.2f}",
                    f"{chart['ucl']:.2f}",
                    f"{chart['lcl']:.2f}",
                    str(chart["beyond"]),
                    str(chart["longest_run"]),
                    str(chart["trend"]),
                    f"{chart['sigma_shift']:.2f}σ",
                ]
                for chart in facts["charts"]
            ],
        )
    )
    lines.append("")

    lines.append("## 4. 原因假设与得分明细")
    lines.append("")
    lines.extend(
        _table(
            ["条目", "工位", "机制", "得分", "占比", "缺陷件数", "重大", "SPC 越界", "级别"],
            [
                [
                    item["item_id"],
                    f"{item['station_id']} {item['station_name']}",
                    item["mechanism_label"],
                    _fmt(item["score"]),
                    item["share_text"],
                    str(item["defect_qty"]),
                    str(item["critical"]),
                    str(item["numbers"]["beyond"]),
                    "优先复核" if item["blocking"] else "跟进",
                ]
                for item in items
            ],
        )
    )
    lines.append("")
    lines.append(
        "证据构成："
        + "；".join(
            f"{part['label']} {part['score_text']}（{part['share_text']}）"
            for part in facts["composition"]
        )
        + "。"
    )
    lines.append("")

    lines.append("## 5. 复核顺序与优先项")
    lines.append("")
    for index, item in enumerate(items, start=1):
        lines.append(
            f"{index}. **{item['item_id']}** {item['station_id']} {item['station_name']} · "
            f"{item['mechanism_label']}（{item['score_text']}，"
            f"{'优先复核' if item['blocking'] else '跟进'}）"
        )
    lines.append("")

    lines.append("## 6. 复核意见（模型）")
    lines.append("")
    for index, finding in enumerate(findings, start=1):
        item = by_id.get(finding["item_id"], {})
        lines.append(
            f"### 6.{index} {finding['item_id']} · {item.get('station_name', '')} · "
            f"{item.get('mechanism_label', '')}"
        )
        lines.append("")
        lines.append(f"- 原因假设：{finding['hypothesis']}")
        lines.append(f"- 口径值：{finding['value_text']}")
        lines.append(f"- 复核方法：{finding['verification']}")
        lines.append(f"- 边界说明：{finding['note']}")
        lines.append(f"- 证据：`{finding['evidence']}`")
        lines.append("")
    lines.append("### 6.0 证据构成解释")
    lines.append("")
    for part in output["composition"]:
        lines.append(f"- **{part['label']}（{part['score_text']}）**：{part['explanation']}")
    lines.append("")

    lines.append("## 7. 风险提示与门禁")
    lines.append("")
    lines.append("自检：")
    for item in output["checks"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("风险：")
    for item in output["risks"]:
        lines.append(f"- {item}")
    lines.append("")
    gate_lines = []
    for check in meta.get("checks", []):
        mark = "通过" if check["ok"] else "未通过"
        gate_lines.append(f"{check['id']} {mark}")
    lines.append("门禁：" + ("、".join(gate_lines) if gate_lines else "未记录") + "。")
    lines.append("")

    lines.append("## 8. 来源与摘要")
    lines.append("")
    lines.append(f"- 输入摘要：`{meta['input_sha256']}`")
    for source in meta["sources"]:
        version = source.get("version", "")
        lines.append(f"- 来源：{source['name']}（{version}）")
    lines.append(
        f"- 统计：缺陷 {counts['defects']} 起 / 不良 {totals['qty']} 件 / "
        f"工位 {counts['stations']} 个 / 控制图 {counts['charts']} 张（异常 "
        f"{counts['anomalous']} 张）"
    )
    lines.append(
        f"- 假设：候选 {counts['items']} 条 / 优先复核 {counts['blocking']} 条 / "
        f"跟进 {counts['watch']} 条 / 总分 {_fmt(totals['score'])}"
    )
    lines.append("")
    lines.append(
        "> 本计划只用于缺陷原因复核与工序改进，不构成责任认定、放行或索赔结论；"
        "样例数据为合成数据。"
    )
    return "\n".join(lines) + "\n"
