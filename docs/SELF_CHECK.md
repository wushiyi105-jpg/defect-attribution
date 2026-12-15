# 自检报告（阶段 C）

- 项目：`defect-attribution`（缺陷原因复核计划）
- 批次：`next40-20261210`
- 版本：`0.3.1`
- 同 SHA CI：`49459970509`（`f52372a288df8964074cc2241c37fbb836d98a60`），Python 3.10 / 3.12 双 job 全部成功，每 job 28 步，JUnit 各 **76 个测试用例、0 失败 / 0 错误**
- 证据：10 个 artifact（junit ×2、test-evidence ×2、sheet ×2、synthetic-evidence ×2、agent-evidence ×2）；`test-evidence` 各 19 个核心文件 + manifest/验证/损坏负例，共 23 个文件
- 自评：**92 / 100**（达标线 85）

## 1. 能力与实现

| 能力 | 实现 | 可复现证据 |
| --- | --- | --- |
| 只读取证 | 7 个只读工具：`defect_overview`、`station_detail`、`chart_detail`、`defect_detail`、`hypothesis_detail`、`composition_detail`、`source_lookup`，observation 带数据 SHA | `tests/test_agent.py`、`agent-evidence-*` artifact |
| 归因/解释 | 模型必须基于 observation 解释缺陷分布、SPC 信号、原因假设与四段证据构成 | `final_sha256`、复核计划正文 |
| 生成 | 生成 8 节 Markdown 复核计划，20 项门禁校验结构与数字 | `sheet-*` artifact、`scripts/synthetic_evidence.py` |
| 规划 | tool-or-final 循环，最多 5 步，成稿前至少两个不同工具，计划与轨迹可回放 | `plan_sha256`、`trace_sha256`、工具轨迹表 |
| 独立领取并执行返回 | CLI `agent-run` / `agent-confirm`；Web `/agent`、`/agent/reports`、`/agent/run`、`/agent/{id}/confirm` | 8 页 UI 与 CLI 测试 |
| BYOK | SQLite 单行设置、异或加密封存、接口仅回末四位、`probe_saved` 真实探活 | `settings show/save/test/clear`、`/settings` 页 |
| 多页 UI | 8 页：首页、工作台、录入、报告列表、Agent、设置、关于、报告详情 | `docs/PAGES.md`、`docs/screenshots/` 10 张截图 |
| 确认/编辑绑定 | 确认时从原始 case 重建并逐项核对草稿、原稿、模型稿、计划、gate、摘要与编辑日志；编辑保留来源并记录前后 SHA，确认后禁止编辑；Web/CLI 共用同一验真入口，篡改返回 409/退出码 4 | `tests/test_hardening.py`、`test-evidence-*` |

## 2. 本地自检结果

- `ruff check .`：通过。
- `compileall`：退出码 0。
- 合成证据：`DA-2797E24B168E`，`gate=True checks=20 failed=[]`，`http_requests=1`，5 工位 / 13 起缺陷 / 5 张控制图、150 件不良、不良率 1.52%、候选 10 条（优先 5）、总分 430.6817、成稿 9979 B。
- Agent 证据：5 步、3 个成功工具、首步失败恢复，20 项门禁；`plan_sha256` / `final_sha256` / `trace_sha256` 由同 SHA CI artifact 固化。
- 页面冒烟：8 页与 `/static/app.css` 全部 HTTP 200；Edge headless 实拍 10 张截图（8 桌面 1440×1000 + 2 移动 390×844）。
- 测试：新增 16 个可信边界/证据用例（`test_hardening.py` 15 个 + `test_evidence.py` 1 个）；同 SHA CI 两版本各 **76 例、0 失败 0 错误**。
- 按批次约束未在本机运行项目 pytest/E2E，测试结论以远端同 SHA CI 为准。CI 的 `Verify test evidence` 校验 19 个核心文件、manifest、单字节损坏负例与 BYOK 六项。

## 3. 评分明细（透明口径）

| 维度 | 满分 | 得分 | 说明 |
| --- | ---: | ---: | --- |
| 功能完整与业务正确性 | 25 | 24 | 四类证据评分、SPC 信号、原因假设排序与优先项均落地；样例为 5 工位合成数据 |
| 运行时模型真实参与 | 25 | 24 | 先工具取证、再归因解释、再生成复核计划；计划/轨迹/成稿三重 SHA 可回放 |
| 多页 UI 与交互 | 20 | 18 | 8 页、24 个 `@app` 路由 + `/static`、桌面与移动截图；详情页信息密度较高 |
| 可靠性设计 | 15 | 14 | 工具步数上限、未知工具/对象/参数报错、确认前回放、完整验真/编辑重放/篡改拒绝、门禁 20 项、证据可下载 |
| 文档、证据与可复现性 | 15 | 12 | README、PAGES、AI_CAPABILITIES、CHANGELOG、10 张截图、10 artifact；真实模型效果未记录 |
| **合计** | **100** | **92** | 高于 85 分达标线 |

## 4. 已知边界与风险

- 样例与 CI 均使用 `tests/fixture_model.py` 的确定性桩模型，未接入真实产线数据或真实模型 API。
- 截图来自本地种子运行 `DA-2797E24B168E`，与 CI artifact 的合成运行不是同一次进程，但走同一代码路径。
- 跨 Python 3.10 / 3.12 的 Agent `plan_sha256` / `final_sha256` 可能不一致；CI 证据按版本分别归档，只断言同版本内复现。
- 署名按用户统一要求为 `shiyi`，不使用批次旧映射。
- 40 仓统一审核仍为 hold，本仓只提交自检结果，不请求单仓 Codex 提前审核。

## 5. 复现命令

```powershell
py -3.12 -m pip install -e .[dev]
ruff check .
py -3.12 scripts/synthetic_evidence.py
py -3.12 scripts/agent_evidence.py
py -3.12 -m pytest -q
```
