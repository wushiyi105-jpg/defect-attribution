"""Deterministic stand-in for the runtime model, shared by tests and smoke scripts."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from defect_attribution.domain import spec


def pick_ids(facts: dict[str, Any]) -> list[str]:
    ids: list[str] = list(facts["blocking_ids"])
    for item in facts["items"]:
        if len(ids) >= spec.SELECT_MIN:
            break
        if item["item_id"] not in ids:
            ids.append(item["item_id"])
    return ids[: spec.SELECT_MAX]


def _hypothesis(item: dict[str, Any]) -> str:
    return (
        f"{item['station_id']} {item['mechanism_label']}假设得分{item['score_text']}，"
        f"占候选总分{item['share_text']}，{item['signal_text']}，"
        f"与缺陷台账和工序变更时间吻合，列为"
        f"{'优先复核' if item['blocking'] else '跟进'}项。"
    )


def _verification(item: dict[str, Any]) -> str:
    return (
        f"复核{item['station_id']}首件{item['defect_qty']}件并调取1份换刀与点检记录，"
        f"比对{item['mechanism_hint']}"
    )


def _note(item: dict[str, Any]) -> str:
    return (
        f"{item['item_id']} 只是基于现有证据的假设，边界以缺陷台账、控制图与维护记录为准，"
        "须向工艺工程师和质检班长分别核实。"
    )


def _explanation(facts: dict[str, Any], part: dict[str, Any]) -> str:
    owners = [
        item["station_id"] for item in facts["items"] if item["parts"][part["part_key"]] > 0
    ]
    stations = "、".join(dict.fromkeys(owners)) or "本类无工位"
    return (
        f"{part['label']}合计{part['score_text']}，占候选总分{part['share_text']}，"
        f"涉及{stations}；复核时先核对该类原始记录，再决定是否扩大样本。"
    )


def _summary(facts: dict[str, Any]) -> str:
    anchors = facts["anchors"]
    head = (
        f"本轮复核覆盖{anchors['defects_text']}、{anchors['qty_text']}，"
        f"{anchors['rate_text']}，{anchors['stations_text']}；"
        f"{anchors['spc_text']}，程序整理{anchors['items_text']}，"
        f"其中{anchors['blocking_text']}，分布为{anchors['distribution_text']}。"
    )
    body = (
        "复核结论以程序算出的缺陷分布、控制图信号、严重度与上下文四类证据为准，"
        "模型只负责取舍复核顺序与复核方法；优先项按得分从高到低排列，"
        "关键缺陷工位的首位假设不因总分低而跳过，跟进项在优先项完成后按序处理。"
    )
    tail = "全部结论均为待验证假设，不构成责任认定、放行或索赔依据。"
    text = head + body
    while len(text) < spec.LIMITS["summary"][0] + 10:
        text += tail
    return text


def build_output(facts: dict[str, Any]) -> dict[str, Any]:
    by_id = {item["item_id"]: item for item in facts["items"]}
    findings = [
        {
            "item_id": item_id,
            "mechanism_code": by_id[item_id]["mechanism_code"],
            "hypothesis": _hypothesis(by_id[item_id]),
            "value_text": by_id[item_id]["value_text"],
            "verification": _verification(by_id[item_id]),
            "evidence": by_id[item_id]["evidence"],
            "note": _note(by_id[item_id]),
        }
        for item_id in pick_ids(facts)
    ]
    composition = [
        {
            "part_key": part["part_key"],
            "label": part["label"],
            "explanation": _explanation(facts, part),
            "score_text": part["score_text"],
        }
        for part in facts["composition"]
    ]
    checks = [
        "优先复核项已全部纳入清单，顺序按得分从高到低排列。",
        "每条复核方法都写明工位、样本量与核对记录，便于质检逐条执行。",
    ]
    risks = [
        "控制图只覆盖统计窗口内的抽样点，窗口外异常可能未被捕捉。",
        "维护与换料记录存在滞后登记，时间吻合只能作为线索而非结论。",
    ]
    return {
        "summary": _summary(facts),
        "findings": findings,
        "composition": composition,
        "checks": checks,
        "risks": risks,
    }


def envelope(output: dict[str, Any] | str) -> dict[str, Any]:
    content = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
    return {
        "id": "chatcmpl-synthetic",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
    }


class _Handler(BaseHTTPRequestHandler):
    output: dict[str, Any] = {}
    content: str = ""
    queue: list[str] = []
    calls: list[dict[str, Any]] = []
    exchanges: list[dict[str, Any]] = []

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        if type(self).queue:
            content = type(self).queue.pop(0)
        elif type(self).content:
            content = type(self).content
        else:
            content = json.dumps(type(self).output, ensure_ascii=False)
        response = envelope(content)
        type(self).calls.append(body)
        type(self).exchanges.append(
            {
                "path": self.path,
                "authorization": self.headers.get("Authorization", ""),
                "request": body,
                "response": response,
            }
        )
        payload = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class StubModel:
    """Local OpenAI-compatible endpoint returning one canned review plan."""

    def __init__(self, output: dict[str, Any]) -> None:
        self.output = output
        self.content = ""
        self.queue: list[str] = []
        self.calls: list[dict[str, Any]] = []
        self.exchanges: list[dict[str, Any]] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> StubModel:
        handler = type(
            "Handler",
            (_Handler,),
            {
                "output": self.output,
                "content": self.content,
                "queue": self.queue,
                "calls": self.calls,
                "exchanges": self.exchanges,
            },
        )
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/v1"
