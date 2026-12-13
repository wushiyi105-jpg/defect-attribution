# 缺陷归因

制造质量与工序改进。本仓从「质量 / 制造」场景的独立任务出发，不做通用聊天壳。

## 当前阶段

阶段 C：在阶段 B 的 SPC 信号、缺陷加权、原因假设排序与 20 项门禁之上，补齐运行时 Agent
工具取证、可回放计划、独立领取与确认、多页 UI 与 BYOK。模型收到任务后先读取只读工具
observation（工位、缺陷、控制图、假设、构成、来源），再给出原因假设与复核顺序；程序
先算的加权、不良率、信号、得分、排序与门禁一律不得改写。

## 核心模型任务

> 依据SPC与缺陷事实提出工序原因假设和复核顺序

正式产物：缺陷原因复核计划

模型负责取舍、归因说明与复核方法；缺陷加权、不良率、控制图越界/连续/趋势、严重度得分、
上下文得分、假设总分与排序全部由程序先算，模型不得改写。无模型、超时、非法输出、未知
条目或门禁不通过时显式失败并保留输入，不伪造成功。

## 硬事实与来源

SPC 控制图 + 缺陷模式规则。样例为合成数据，只用于门禁与合成 HTTP 验证，
不代表真实产线或实时质量数据；正式使用须标注统计窗口、口径版本、产线与产品。

## 快速开始

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
export DEFECT_ATTRIBUTION_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export DEFECT_ATTRIBUTION_MODEL_API_KEY=synthetic-key
export DEFECT_ATTRIBUTION_MODEL_NAME=synthetic-model
defect_attribution run --input examples/defect-attribution-case.json
defect_attribution agent-run --input examples/defect-attribution-case.json
uvicorn defect_attribution.iface.web:app --reload
```

- CLI 10 命令：`intake`、`run`、`show`、`export`、`revise`、`confirm`、`history`、`doctor`、
  `agent-run`、`agent-confirm`，另有 `settings show/save/test/clear`。
- Agent 工具：`defect_overview`、`station_detail`、`chart_detail`、`defect_detail`、
  `hypothesis_detail`、`composition_detail`、`source_lookup`；单次计划最多 5 步，成稿前
  至少调用两个不同工具，计划、observation 与成稿均可回放校验。
- Web 24 个 `@app` 路由 + `/static`：8 个页面（首页、工作台、录入、报告列表、Agent、
  详情、设置、关于）与报告/Agent/BYOK 接口。页面清单见 `docs/PAGES.md`。
- 结果落 SQLite（默认 `build/defect-attribution.sqlite3`，表 `defect_sheets`），确认后不可改稿。

## 归因口径

- 证据上限：缺陷分布 40、控制图 30、严重度 20、上下文 10，单条假设满分 100。
- 缺陷加权：轻微 1、严重 3、重大 6；工位加权占比决定缺陷分布得分。
- 控制图：单点超出 UCL/LCL 记越界；连续 7 点同侧记连续；6 点单调记趋势；
  信号强度按 `(越界 + 0.5×连续 + 0.5×趋势 + 0.5×min(均值偏移, 2)) / 2` 截断到 1。
- 严重度：`20 × (0.5×是否含重大 + 0.5×严重件数占比)`。
- 上下文：`0.6×近期维护×机制权重 + 0.3×近期换料×机制权重 + 0.3×班次集中`，上限 1。
- 机制映射：尺寸超差→刀具/夹具/参数；裂纹→材料/刀具/参数；毛刺→刀具/参数；
  划伤→周转/夹具；装配干涉→夹具/材料；同一工位最多保留 2 条机制假设。
- 优先复核：总分 ≥65 或「关键缺陷工位的首位假设」；其余为跟进项；候选下限 5 分。
- 复核顺序：优先项在前、得分降序、工位顺序、机制顺序。

## 输入样例

`examples/defect-attribution-case.json` 为合成样例：5 个工位（`ST-10` 至 `ST-50`）、
13 起缺陷、5 张控制图。缺陷 150 件 / 受检 9900 件，不良率 1.52%，加权缺陷 405；
控制图异常 4 张；候选假设 10 条（优先复核 5 条、跟进 5 条），总分 430.68。
样例刻意做成「得分不高但含关键缺陷被强制优先」的去毛刺工位（`MW-03`，35.83 分）
与「控制图正常、只能靠换料线索」的装配工位，让程序必须先按证据排序再谈结论。

## 目录

```text
defect_attribution/
  domain/       SPC 信号、假设评分、门禁、渲染、SQLite 与编排
  iface/        Typer CLI / FastAPI Web
  templates/    首页与复核计划页
examples/       合成输入
scripts/        合成 HTTP 证据脚本
docs/           商用标准、AI 能力边界、构建状态
tests/          契约、事实、模型、门禁与流程测试
```

## 开发边界

- Python 3.10+；依赖用途与运行/开发区分见 `pyproject.toml`。
- 不在仓库内提交真实 Key；`.env.example` 仅列变量名。
- 合成 OpenAI 兼容 HTTP 端点跑通真实模型路径；真实模型效果另行记录。
- 商用标准全文见 `docs/PRODUCT_STANDARD.md`，能力边界见 `docs/AI_CAPABILITIES.md`。

## 作者

Lucian Vale · GitHub @wushiyi105-jpg · LoretaKlohs@outlook.com
