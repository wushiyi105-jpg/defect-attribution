"""Runtime model client for the defect cause review plan."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from defect_attribution.domain import spec

SYSTEM_PROMPT = """你是制造质量工程师的归因助手：程序已按缺陷分布、控制图信号、严重度和
上下文四类证据，把每个工位上可能成立的原因假设打分排序，并标出必须优先复核的条目。
你的核心任务是：从候选假设中挑出这一轮真正要复核的几条，写清原因假设与复核方法，
并给出一句可执行的复核结论。

硬规则：
1. findings 写 4-6 条，item_id 必须取自输入 candidate_ids，不得自创、合并或改名；
   必须覆盖全部 blocking_ids。顺序即复核顺序：优先复核项在前、跟进项在后，第一条必须是
   输入 top_blocking 指定的得分最高的优先项。
2. mechanism_code 与 value_text 必须照抄该条目在输入里的值，不得改写得分、占比或信号。
3. hypothesis 写 25-110 字，说明该工位哪个机制可能导致哪类缺陷，必须原样包含该条目的
   score_text、share_text 与 signal_text 三个锚点，不得引入新数字，也不得直接判定责任、
   写"一定是设备"或"已排除其他原因"这类结论。
4. verification 写 12-140 字，给质量或工艺工程师可执行的复核方法：须包含复核、抽检、
   换刀、校准、比对、隔离、复测、点检、停线、调取、追溯、复现中的至少一个动作词，
   带要核对的数字（样本量、小时数或批次），并点名该工位。
5. evidence 必须照抄该条目的 evidence，不得改写原文。
6. note 写 22-110 字，说明假设边界与向谁核实，并带上该条目 item_id。
7. composition 必须与输入 composition 一一对应：part_key、label、score_text 照抄，
   顺序一致；explanation 写 40-120 字，说明该类证据主要来自哪些工位、复核时先看什么。
8. summary 写 180-480 字，必须原样包含：缺陷起数、不良件数、不良率、涉及工位数、
   SPC 异常图数、候选条数与优先条数（含优先/跟进的分布）。你只做取舍与解释，
   不改得分、不改排序，不判责任，不承诺放行或保证不再发生。
9. checks 写 2-4 条 15-80 字，risks 写 2-3 条 20-100 字，不得出现责任判定或放行承诺。"""


class ModelConfigError(RuntimeError):
    """Raised when runtime model configuration is missing."""


class ModelTimeout(RuntimeError):
    """Raised when the model call times out."""


class ModelHTTPError(RuntimeError):
    """Raised when the model endpoint returns a non-2xx response."""


class ModelOutputError(RuntimeError):
    """Raised when the model output cannot be parsed as the expected envelope."""


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    api_key: str
    model: str
    timeout: float = 60.0

    @classmethod
    def from_env(cls) -> ModelConfig:
        base_url = os.environ.get("DEFECT_ATTRIBUTION_MODEL_BASE_URL", "").strip()
        api_key = os.environ.get("DEFECT_ATTRIBUTION_MODEL_API_KEY", "").strip()
        model = os.environ.get("DEFECT_ATTRIBUTION_MODEL_NAME", "").strip()
        if not base_url or not api_key or not model:
            raise ModelConfigError(
                "DEFECT_ATTRIBUTION_MODEL_BASE_URL / DEFECT_ATTRIBUTION_MODEL_API_KEY / "
                "DEFECT_ATTRIBUTION_MODEL_NAME must be set"
            )
        timeout = float(os.environ.get("DEFECT_ATTRIBUTION_MODEL_TIMEOUT", "60") or 60)
        return cls(base_url=base_url, api_key=api_key, model=model, timeout=timeout)


def resolve_config() -> ModelConfig:
    """Resolve the effective per-field configuration on every call."""
    from defect_attribution.domain.ai_settings import effective_config

    return effective_config()


class HttpTransport:
    """Single-shot JSON POST to an OpenAI-compatible chat endpoint."""

    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self.requests_made = 0

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = self.config.api_key.strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def post(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        payload = json.dumps(
            {"model": self.config.model, "messages": messages, "temperature": 0.2},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=payload,
            headers=self._headers(),
            method="POST",
        )
        self.requests_made += 1
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout) as response:
                body = response.read().decode("utf-8")
        except TimeoutError as exc:
            raise ModelTimeout("model call timed out") from exc
        except urllib.error.HTTPError as exc:
            raise ModelHTTPError(f"model endpoint returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ModelHTTPError(f"model endpoint unreachable: {exc.reason}") from exc
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise ModelOutputError("model response is not JSON") from exc


def build_messages(facts: dict[str, Any]) -> list[dict[str, str]]:
    top_blocking = next(
        item for item in facts["items"] if item["item_id"] == facts["blocking_ids"][0]
    )
    payload = {
        "as_of": facts["as_of"],
        "plant": facts["plant"],
        "policy": facts["policy"],
        "totals": facts["totals"],
        "counts": facts["counts"],
        "verdict": facts["verdict"],
        "stations": [
            {
                "station_id": station["station_id"],
                "name": station["name"],
                "process": station["process"],
                "qty": station["qty"],
                "inspected": station["inspected"],
                "rate": station["rate"],
                "critical": station["critical"],
                "beyond": station["beyond"],
            }
            for station in facts["stations"]
            if station.get("defects") or station.get("qty")
        ],
        "items": [
            {
                "item_id": item["item_id"],
                "station_id": item["station_id"],
                "station_name": item["station_name"],
                "mechanism_code": item["mechanism_code"],
                "mechanism_label": item["mechanism_label"],
                "blocking": item["blocking"],
                "score_text": item["score_text"],
                "share_text": item["share_text"],
                "signal_text": item["signal_text"],
                "metric_text": item["metric_text"],
                "value_text": item["value_text"],
                "evidence": item["evidence"],
            }
            for item in facts["items"]
        ],
        "candidate_ids": list(facts["item_ids"]),
        "blocking_ids": list(facts["blocking_ids"]),
        "top_blocking": top_blocking["item_id"],
        "composition": [
            {
                "part_key": part["part_key"],
                "label": part["label"],
                "score_text": part["score_text"],
                "share_text": part["share_text"],
                "formula": part["formula"],
            }
            for part in facts["composition"]
        ],
        "anchors": facts["anchors"],
        "output_schema": {
            "summary": "string",
            "findings": [
                {
                    "item_id": "string",
                    "mechanism_code": "string",
                    "hypothesis": "string",
                    "value_text": "string",
                    "verification": "string",
                    "evidence": "string",
                    "note": "string",
                }
            ],
            "composition": [
                {
                    "part_key": "string",
                    "label": "string",
                    "explanation": "string",
                    "score_text": "string",
                }
            ],
            "checks": ["string"],
            "risks": ["string"],
        },
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "下面是程序算出的缺陷分布、控制图信号、原因假设得分、优先复核条目与证据构成，"
                "请只输出 JSON 对象，不要输出其他文字：\n"
                + json.dumps(payload, ensure_ascii=False, indent=2)
            ),
        },
    ]


def parse_envelope(payload: dict[str, Any]) -> str:
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelOutputError("response misses choices[0].message.content") from exc
    if not isinstance(content, str) or not content.strip():
        raise ModelOutputError("model content is empty")
    return content.strip()


def parse_output(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1])
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError("model content is not a JSON object") from exc
    if not isinstance(data, dict):
        raise ModelOutputError("model output must be a JSON object")
    missing = [key for key in spec.OUTPUT_KEYS if key not in data]
    if missing:
        raise ModelOutputError(f"model output misses keys: {missing}")
    for key in ("findings", "composition", "checks", "risks"):
        if not isinstance(data[key], list):
            raise ModelOutputError(f"{key} must be an array")
    if not isinstance(data["summary"], str):
        raise ModelOutputError("summary must be a string")
    return data


def generate(config: ModelConfig, facts: dict[str, Any]) -> tuple[dict[str, Any], int]:
    transport = HttpTransport(config)
    raw = transport.post(build_messages(facts))
    output = parse_output(parse_envelope(raw))
    return output, transport.requests_made


def probe_model() -> dict[str, Any]:
    """Send one minimal request to verify the effective runtime configuration."""
    config = resolve_config()
    transport = HttpTransport(config)
    envelope = transport.post(
        [{"role": "user", "content": '只回复 {"status":"ok"}，不要输出其他文字。'}]
    )
    content = parse_envelope(envelope)
    return {"status": "ok", "detail": content[:80], "requests": transport.requests_made}
