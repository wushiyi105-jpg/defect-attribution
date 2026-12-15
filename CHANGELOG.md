# Changelog

## 0.3.1 - 2026-12-15

- DA-R1：持久化完整原始 case、草稿、原稿/模型稿、计划、gate、摘要与阶段；确认前从原始 case 重建并重渲染 Markdown；Web/CLI/Agent 确认共用完整验真，confirmed 幂等；编辑保留计划/原稿/模型元信息，记录 before/after 与前后 SHA。
- DA-R2：运行时逐字段解析有效配置，外部非空环境优先于 SQLite，不写入全局环境；clear 只清 SQLite，空 Key 不发送 Authorization；业务、Web、CLI、probe 共用 `resolve_config()`。
- DA-R3：新增同 SHA CI 证据归档测试，生成完整 case、base/Agent 计划、HTTP 交换、失败恢复、编辑前后/日志/确认与 manifest 原始字节复核。
- 测试增至可信边界与证据归档；CI 增加 `Verify test evidence` 与 test-evidence artifact。

## 0.3.0 - 2026-12-13

- 阶段 C：7 个只读工具、tool-or-final 计划（最多 5 步）、Agent 运行与确认重放落地。
- 模型先取证再归因：依据工位、缺陷、控制图、假设与来源 observation 生成缺陷原因复核计划。
- CLI 增至 10 主命令 + `settings` 4 子命令；Web 增至 24 个 `@app` 路由与 8 个页面。
- 新增 BYOK 设置页、Agent 执行页、工作台、报告列表与边界页；新增 10 张桌面/移动截图。
- CI 增至 26 步，新增 Agent evidence 与 artifact；新增 `docs/PAGES.md`、`docs/SELF_CHECK.md`。

## 0.2.0 - 2026-12-11

- 阶段 B：SPC 信号、缺陷加权、四类证据评分与原因假设排序落地。
- 接入运行时模型真实调用（OpenAI 兼容），模型输出经 20 项门禁后写入正式计划。
- CLI 8 命令、Web 11 端点、SQLite 持久化、确认锁定与改稿升版、Markdown 导出。
- 19 步双版本 CI（3.10 / 3.12）与合成 HTTP 证据脚本。

## 0.1.0 - 2026-12-10

- 阶段 A 原创骨架、输入样例、契约测试与基础 CI。
