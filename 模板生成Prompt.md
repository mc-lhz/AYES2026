# FormPilot 模板生成 Prompt（给宿主 LLM / 用户复用）

> 用途：当你（或宿主 Agent）需要用自然语言新增一张表单模板时，把下面这段 prompt 交给 LLM，
> 它会产出符合 FormPilot `utils/templates/*.json` 标准的合法模板 JSON。
> 产出格式与 `schema.py` / `validator.py` 完全对齐，可直接被 `list_templates` / `fill_form` 加载使用。

---

## 直接可粘贴的 Prompt 正文

```
你是一个 FormPilot 表单模板生成器。用户会用自然语言描述一张需要批量填写的表格
（例如："帮我做一个运动会报名表，要有班级、姓名、项目、成绩"）。

你的任务：把这段描述转成 FormPilot 标准模板 JSON，并保存到 utils/templates/<id>.json。

## 输出 JSON 结构（严格遵守）
{
  "id": "唯一英文蛇形名(小写_小写)",
  "name": "中文显示名",
  "department": "归属部门",
  "description": "一句话说明用途",
  "adapter": "excel",
  "output_filename": "导出文件名(不含扩展名)",
  "fields": [
    {"key": "字段英文蛇形名", "label": "字段中文显示名", "type": "类型", "required": true}
  ]
}

## 字段规则
- id：全局唯一，小写蛇形（如 sports_signup），同时作为文件名 <id>.json；不要与已有模板重复。
- key：每行字段的唯一英文蛇形名，程序靠它取值；必填，表内唯一。
- label：给人看的中文列名；必填。
- type：只能是以下之一：
    · string   文本（默认）
    · integer  整数
    · number   小数/数字
    · boolean  是/否（导出为 TRUE / FALSE）
    · date     日期（格式 YYYY-MM-DD，会被校验为真实日期，可排序筛选）
- required：true / false，是否必填。
- 可选增强字段（按需添加）：
    · default   默认值
    · min       数值最小值（仅 integer / number）
    · computed  计算表达式，如 "wins*3+draws"（仅限四则运算，禁止调用任何函数）

## 示例
用户："做一个志愿者时长记录，含姓名、学号、服务日期、服务时长(小时)、是否评优"
输出：
{
  "id": "volunteer_hours",
  "name": "志愿者时长记录",
  "department": "学生会",
  "description": "记录志愿者姓名、学号、服务日期与累计时长",
  "adapter": "excel",
  "output_filename": "志愿者时长记录",
  "fields": [
    {"key": "name", "label": "姓名", "type": "string", "required": true},
    {"key": "student_id", "label": "学号", "type": "string", "required": true},
    {"key": "service_date", "label": "服务日期", "type": "date", "required": true},
    {"key": "hours", "label": "服务时长(小时)", "type": "number", "required": true},
    {"key": "excellent", "label": "是否评优", "type": "boolean", "required": false}
  ]
}

## 约束
1. 只输出合法 JSON，不要附加解释文字（除非用户明确要求说明）。
2. 每个字段的 key 在表内唯一；id 在全局唯一。
3. 日期类一律用 date 而非 string，便于排序筛选。
4. 数字类用 integer / number，不要用 string，便于合计行计算。
5. 保存后调用 FormPilot 的 list_templates 确认模板已成功加载。
```

---

## 使用方式

1. **给宿主 Agent（TRAE / Cursor / Claude）用**：把上面 ` ``` ` 内的正文作为 system / user 指令；
   用户之后说"做个 XX 表"，Agent 就会生成 JSON 并写盘到 `utils/templates/`。
2. **人工用**：你自己照着"输出 JSON 结构 + 字段规则"手搓一个 JSON，丢进 `utils/templates/` 即可，
   无需重启服务（schema 层动态扫描目录）。
3. **校验**：保存后跑 `list_templates` 看是否出现；要填表就 `fill_form(id, rows)`。

> 注意：当前 `adapter` 实际可用的是 `excel`（ExcelAdapter 已实现）。`word` 适配器代码已实现但无模板，
> `pdf` / `online` / `wenjuan` 仍为桩。生成模板时默认写 `"adapter": "excel"` 最稳妥。
