# AYES2026 FormPilot 项目长期记忆

## 团队与分工
- 用户 **林昊哲** 是 8 人 AYES2026（厦门一中学生会，2026.7）团队里**唯一会开发的成员**；其他成员无技术背景。开发 + 白皮书撰写重担在林昊哲 + AI 助手。
- 比赛定位：**白皮书（技术白皮书）为主交付物，Demo 为辅**，证明"能跑"即可。

## FormPilot 产品定位（对齐官方白皮书）
- 赛道：**赛道一 AI+智慧校园与教育科技**，对应"校园志愿服务与社团管理助手"（学生会表单智能填写）。
- **对外命名（已定）**：双名「图文强 FormPilot」——中文品牌「图文强」+ Skill 名「FormPilot」；白皮书/路演/PPT 统一用双名，技术章节可简写 FormPilot。代码/MCP 服务/模板库/管理端仍叫 FormPilot（文/码不必完全一致，但文档对外须统一双名）。
- 交付物：技术白皮书(主) · Demo(辅，加分) · 产品市场分析 · 路演PPT。
- Checkpoint：CP1 Day3 22:00（痛点/工具链/MVP 限字数填空）；CP2 Day4 18:00（架构图 + UI 草图）。
- 工具链（白皮书推荐）：TRAE 代码开发（已用）· HiAgent 低代码演示壳 · 火山引擎 API（可选，local-first 可不用）。

## 技术决策（已定）
- 架构：MCP Server（FastMCP, stdio）+ 模板库(schema JSON) + 适配器(excel✅/word✅/pdf待做) + 校验器 + RAG-lite 检索。
- RAG：**本期 RAG-lite（BM25 关键词，无向量、无 embedding）**；白皮书明确写升级路径 = **Vector DB + RAG（语义检索）**，呼应白皮书 SmartEdu 补丁二(P6)。评审视角自洽。
- **local-first（数据不出本机）是差异化卖点**：避开白皮书点名的 SmartEdu 隐私合规硬伤 + token 财务坑。
- 唯一工程债：当前 headless MCP，需 UI 壳（HiAgent 或简单 Web）应付"全篇无 UI"坑与 CP2 草图。

## 白皮书商业章节决策（2026-07-27 团队异议后定）
- 团队对白皮书 3.4「收费」有异议：原稿写"学生买断20元+社会订阅88元/年+未来中小企业订阅"，既与学生版/企业版划分尴尬（企业版难写），也自相矛盾——违背商业价值要求 doc「local-first 零边际成本→免费部署、避开订阅烧token坑」。
- **已决议：弱化收费、只写效益**（用户拍板）。重写后 3.4 = 聚焦"为何能持续运转"：边际成本≈0、校内免费部署、开源生态、量化减负；商业化仅以"高级模板按次/跨校部署一次性"非订阅方式补充。同步删"未来按季度订阅收费""分层运营"等句，3.1.2「使用成本」行改为"本地运行、零边际费用"。
- 全稿已无 20元/88元/买断/订阅 残留（grep 验证）。改动仅本地，未推送（待用户确认后 push）。

## 当前代码状态
- 仓库：`/c/Users/admin/WorkBuddy/AYES/formpilot`（Gitee: mc_lhz/ayes2026，PAT 推送用 `oauth2:<token>@gitee.com/...`，勿写进 remote）。
- 已完成：flat utils/ 重构、ExcelAdapter 重写、WordAdapter(python-docx)、5 个 MCP 工具、11+ 模板、3 测试脚本全绿。
- 待做：PDF 适配器(reportlab)、online/wenjuan 适配器、Day4 智能特性(suggest_template RAG-lite 等)、Day5 SKILL.md、UI 壳。
- 依赖 venv：`C:/Users/admin/.workbuddy/binaries/python/envs/default`（openpyxl/python-docx/reportlab 已/待装；docx/reportlab 须模块级 import 防 stdio 卡死）。
