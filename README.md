# FormPilot · 校园表单自动填充 MCP 技能

AYES2026 赛道一项目。把"学生会手动填表"变成一句话：在 TRAE / Cursor / Claude 里说
"帮我填一张体育部赛程积分表…"，技能自动套模板、校验、导出文件。

## 架构

```
宿主 Agent（调自身 LLM 理解+映射）
   → 调 MCP 工具 list_templates / get_template / fill_form / create_custom_table / append_rows
   → Schema 校验 → 适配器导出（带标题/表头样式/冻结/自动列宽/筛选；日期与数字按真实类型写入）
```
无服务器、无数据库、无账号体系（零迁移）。LLM 由宿主 Agent 调用；本服务只做
Schema 校验 + 适配器导出。`utils/llm.py`（规划中）仅兜底，MVP 不含。

## 安装（TRAE / Cursor 通用）

在 MCP 配置中加入（仅安装片段不同，代码通用）：

```json
{
  "mcpServers": {
    "formpilot": {
      "command": "C:/Users/admin/.workbuddy/binaries/python/envs/default/Scripts/python.exe",
      "args": ["C:/Users/admin/WorkBuddy/AYES/formpilot/server.py"]
    }
  }
}
```

路径按实际 venv / 项目位置调整。

## 用法

1. 问 Agent："列出可用表单模板" → 调 `list_templates`。
2. 问 Agent："按 tiyu_saicheng 模板填表，class_name=高一(3)班 wins=5 draws=2 losses=1"
   → 调 `fill_form` → 生成 `samples/outputs/*.xlsx`。

## 目录

```
server.py              MCP 入口（FastMCP）
utils/                schema.py（加载模板）/ validator.py（校验）/ adapters.py（导出适配器）/ templates/（*.json 模板）
tests/                冒烟测试
```

## 开发

- **新增部门表格**：在 `utils/templates/` 加一个 JSON（参考 `tiyu_saicheng.json`）。
- **新增适配器**：继承 `utils/adapters.py` 的 `Adapter`，实现 `export()`，在 `utils/adapters.py` 末尾 `register()`。
- **依赖**：venv 内 `pip install mcp openpyxl`。
- **禁忌**：不纳入 RAT / USB 窃密蠕虫 / 泄露凭证脚本（`gpt.py` / `dw/index.py`）。
