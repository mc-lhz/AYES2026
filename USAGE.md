# FormPilot 使用说明（面向组员 / 评委）

> 一句话：**FormPilot 是一个"校园表单自动填充技能"——你在 AI 工具（TRAE / Cursor / Claude）里说一句人话，它就自动套模板、校验、导出成各部门要的 Excel / Word / PDF 等文件。零部署、零迁移。**



---

## 一、它到底做什么（本质）

学生会每天手动填各种表（报名表、赛程积分表、考勤表、值班表…），重复、易错、各部门格式还不一样。

FormPilot 把这件事变成三步走：

```
你用自然语言提需求
  → 宿主 AI（自带 LLM）把需求映射成结构化字段
  → 调 FormPilot 的 fill_form 工具（另有 get_template 供调用前确认字段）
  → FormPilot 套"模板 Schema"做校验，交给对应"适配器"导出文件
```

**关键点**：

- 它**不自己理解语言**——理解语言是宿主 AI 干的事（TRAE / Cursor 背后的大模型）。
- 它**只做两件事**：① 按模板校验字段（类型 / 必填 / 最小值 / 计算字段）；② 把校验过的数据导出成文件。
- 加一张新部门的表 = 在 `utils/templates/` 加一个 JSON 文件，**不改任何代码**。

---

## 二、核心概念

| 概念               | 是什么                                               | 举例                                 |
| ---------------- | ------------------------------------------------- | ---------------------------------- |
| **模板（Template）** | 一个 JSON 文件，定义一张表的字段、类型、校验、目标格式                    | `tiyu_saicheng.json` = 体育部赛程积分表    |
| **字段（Field）**    | 表里的每一列：键 / 标签 / 类型 / 是否必填 / 默认值 / 最小值 / 计算        | `points = wins*3 + draws*1` 是自动算的积 |
| **适配器（Adapter）** | 决定导出成什么格式：Excel / Word / PDF / 在线表 / 问卷星          | 体育部表用 `excel` 适配器 → `.xlsx`        |
| **MCP Server**   | 把 `list_templates` / `get_template` / `fill_form` / `create_custom_table` / `append_rows` 五个工具暴露给宿主 AI 的程序 | `server.py`                        |

---

## 三、怎么用（给最终用户的 3 步）

### 第 0 步：安装（只做一次，评委演示同理）

在宿主 AI 工具的 MCP 配置里加一段（TRAE / Cursor 配置入口不同，片段一致）：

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

### 第 1 步：问"有哪些表"

> 你：「列出可用表单模板」
>
> AI 调 `list_templates` → 返回：
>
> ```
> 体育部赛程积分表 (tiyu_saicheng, excel)
> 文艺部活动报名表 (wenyi_baoming, excel)
> 考勤表 (kaoqin, excel)
> ```

### 第 2 步：说"帮我填"

> 你：「按 tiyu_saicheng 填表，班级=高一(3)班，胜5 平2 负1」
>
> AI 调 `fill_form('tiyu_saicheng', {class_name, wins, draws, losses})`  
> → FormPilot 校验（自动算出 points=17）→ 导出  
> → 返回：`已生成文件：…/samples/outputs/体育部_赛程积分表.xlsx`

**批量生成整张表（多行）**：`fields` 也能传 `list[dict]`，每个元素一行。例如考勤表一次录 30 人：

> 你：「按 kaoqin 填考勤表，[张三 高一(1)班 迟到2 请假1, 李四 高一(1)班 早退1, 王五 高一(2)班 迟到1 请假2]」
>
> AI 调 `fill_form('kaoqin', [ {...}, {...}, {...} ])` → 一次导出 3 行（甚至 30 行）的 `考勤表.xlsx`

**全程你只动了嘴，没开 Excel、没手敲。**

### 第 3 步：预设模板没有怎么办？——自定义表格接口

当表单结构特殊、预设里没有对应字段，或需要临时加列/改列时，直接让模型用 JSON 定义表格：

> 你：「做个社团招新明细表，列有 社团/姓名/年级/会费，再帮我写两行：模联 张三 10 年级；街舞 李四 11 年级 会费50」
>
> AI 调 `create_custom_table({自定义列定义}, [两行数据])`
> → 返回：`已生成文件：…/samples/outputs/招新_模联.xlsx`

**三种用法**：

1. **纯自定义**（不依赖任何预设）：`table_json` 里给出 `name` + `fields` 即可。
2. **基于预设修改**：加 `base_template_id` 指定预设，`table_json` 只写要改/追加的字段，其余沿用预设：
   > `create_custom_table({'fields': [追加列…]}, rows, base_template_id='tiyu_saicheng')`
3. **数据格式**：`fields` 单行 `dict` 或多行 `list[dict]`，与 `fill_form` 完全一致。

`table_json` 的字段定义（`fields` 元素）支持：`key` / `label` / `type`（`string`/`text`/`integer`/`number`/`boolean`/`date`）/ `required` / `default` / `min` / `computed`（如 `"wins*3+draws"`，仅允许字段算术）。`adapter` 默认 `excel`，`output_filename` 支持 `{{key}}` 占位符。

---

## 四、怎么用（给开发者的 3 步）

### 1) 本地直接跑（不依赖宿主，便于调试）

```bash
# 冒烟测试：加载→校验→导出→读回
python tests/test_core.py
# 直接调工具函数看效果
python -c "import sys; sys.path.insert(0,'.'); import server; print(server.fill_form('tiyu_saicheng', {'class_name':'高一(3)班','wins':5,'draws':2,'losses':1}))"
# 多行（批量生成整张表）：传 list[dict]
python -c "import sys; sys.path.insert(0,'.'); import server; print(server.fill_form('kaoqin', [{'name':'张三','class_name':'高一(1)班','late':2,'leave_days':1},{'name':'李四','class_name':'高一(1)班','early':1}]))"
```

### 2) 加一张新表（最常见任务，给认领部门的人）

在 `utils/templates/` 新建一个 JSON，照抄下面结构：

```json
{
  "id": "xinbu_qingjia",
  "name": "新闻部请假表",
  "department": "新闻部",
  "adapter": "excel",
  "format": "xlsx",
  "description": "部门成员请假登记",
  "fields": [
    {"key": "name",    "label": "姓名", "type": "string",  "required": true},
    {"key": "days",    "label": "天数", "type": "integer", "required": true, "min": 1},
    {"key": "reason",  "label": "事由", "type": "string",  "required": false},
    {"key": "total",   "label": "合计", "type": "integer", "required": false, "computed": "days"}
  ],
  "output_filename": "新闻部_请假_{{name}}.xlsx"
}
```

**注意**：`output_filename` 里的 `{{字段}}` 必须对应 `fields` 里存在的 key，否则会被自动清除。

### 3) 加一个适配器（给认领格式的人）

继承 `utils/adapters.py` 的 `Adapter`，实现 `export()`，然后在 `utils/adapters.py` 末尾 `register("名字", 你的类)`。参照文件里的 `ExcelAdapter` 即可。

- 当前已注册：`excel`（✅ 完成）、`word`（✅ 完成，python-docx：单条=审批单/回执，多条=表格式名单）
- 待实现 stub：`pdf` / `online` / `wenjuan`

---

## 五、已验证（本次实测输出）

- `test_core.py` → **PASS**（含多行用例 `test_multiline`、自定义表 `test_custom_table`、基于预设修改 `test_custom_table_from_base`）
- `list_templates()` → 返回 3 个模板（新增 `kaoqin` 考勤表）
- `fill_form` 单行 `dict` **与** 多行 `list[dict]` 均验证通过
- `fill_form('tiyu_saicheng', ...)` 单条 → `points` 正确算出 17
- `fill_form('kaoqin', 多行)` → 生成 `考勤表.xlsx`（共 N 行数据）
- `create_custom_table` 纯自定义 → 生成 `招新_模联.xlsx`
- `create_custom_table(..., base_template_id='tiyu_saicheng')` → 在预设上追加列成功
- `samples/outputs/` 已含：`体育部_赛程积分表.xlsx` + `文艺部_报名_赵六.xlsx` + `考勤表.xlsx`

---

## 六、它不做（MVP 范围之外，避免误解）

- ❌ 不自己调用 LLM API（语言理解交给宿主 AI）。
- ❌ 没有服务器 / 数据库 / 账号体系（内网后端暂缓）。
- ❌ 不含 OMR / OCR（图像识别留待后续，v1 仅表格）。
- ❌ 不直接调问卷星 API 建问卷（MVP 阶段只生成可导入模板，API 收费）。

---

## 七、依赖与禁忌

- 依赖（已装）：`mcp` + `openpyxl`（venv 内）。
- **绝不纳入**：RAT 类远程控制、USB 窃密蠕虫、泄露凭证脚本（`gpt.py` / `dw/index.py` 等）。
