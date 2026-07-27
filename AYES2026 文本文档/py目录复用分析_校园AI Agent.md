# D:/Desktop/py 目录深度分析（选题：校园 AI Agent 自动填表 → 校内教务办公系统）

> 扫描方式：只读列举 + 关键文件内容查看（未移动/未修改/未删除任何文件）
> 分析时间：2026-07-23｜选题定位：白皮书**赛道一（AI+智慧校园与教育科技）**
> 结论：本目录是你完整的编程作品集，**与选题高度相关**，但良莠不齐——既有可直接复用的干净架构，也有**必须避开的高危代码**。

---

## 一、与选题的匹配度（先给结论）

你的选题 = 解决「学生会天天手动填表」→ 做成校内网教务办公系统。本目录里**恰好有这个方向的现成积累**：

| 需要的能力 | 目录里对应的现成资产 | 复用评级 |
|---|---|---|
| Web 后端 + 数据库 + 登录 | **`L5-学生版/`**（Flask + MongoDB + blueprint + session） | ★★★ 直接用 |
| 模块化 Web 架构 / 打包 | **`NewProject/RemoteConnecter/`**（Flask 多蓝图 + PyInstaller） | ★★ 学架构 |
| 表单/答题卡识别（OCR） | **`NewProject/Scanner/omr.py`**（OMR 引擎，OpenCV） | ★★★ 直接用 |
| 学校教务系统数据模型参考 | **`NewProject/XMYZAutoChooseClass.py`**（对接 xmyz.xmedu.cn） | ★★ 仅作参考 |
| AI 视觉/人脸等特性示例 | **`AI小镇/`**（百度视觉 API、facematch 等 demo） | ★ 参考 |
| 语音输出（可选） | **`IndexTTS2/`**（TTS 引擎） | ★ 可选 |
| LLM 调用层 | `GPT.py` / `gpt.py` / `dw/index.py` 等 | ✋ 必须重写 |
| 校园客户端/服务端拓扑 | `控制器/2.0校园版/` | ⛔ 高危，禁用 |
| 办公/表单自动化 | `OfficeClickToRun3.2.py` | ⛔ 高危，禁用 |

---

## 二、强烈推荐复用的干净资产

### 1. `L5-学生版/` —— Flask + MongoDB + 蓝图 + 会话认证 ★★★
- 横跨几十个子项目，统一架构：`app.py`（Flask 应用 + 注册蓝图）、`db/config.py`（**MongoDB** `pymongo`）、`handler/users.py`（注册/登录/校验 CRUD）、`handler/recommend|home|diary|collection|personal.py`、`utils/facematch.py` `utils/data.py` `utils/get_music_data.py`。
- **这就是你要的「校内教务办公系统」后端底座**：用户体系、会话、模块化 handler 一应俱全。
- **必须修的隐患**：`users.py` 中**密码明文存储**（`user_data={'password': password}` 直接入库）。上线前改用 `werkzeug.security` 哈希 + 加盐；并补充**角色字段（student / admin）**做权限控制。

### 2. `NewProject/Scanner/omr.py` —— 答题卡 OMR 引擎 ★★★
- 单文件、注释清晰、仅依赖 `opencv-python`/`numpy`；模板差分法读取答题卡（35×4 气泡），返回 `{题号: [选项]}`。
- 直接可用于「办公自动化」场景：批量读取打印表单/答题卡、自动汇总。是目录里**质量最高的自研代码**之一。

### 3. `NewProject/RemoteConnecter/` —— 模块化蓝图架构（学其形，弃其能） ★★
- `RemoteConnecter.py` 用 `main_bp / file_bp / screen_bp / update_bp / bilimusic_bp` 多蓝图拆分，并用 `resourcePath()` 适配 PyInstaller 打包——**架构组织值得借鉴**。
- ⚠️ 但其 `screen_bp`（截图/推流/远程控制）、`main_bp`（终端）属于**远程控制能力**，与 `控制器` 同类，**不要继承这些模块**。

### 4. `NewProject/XMYZAutoChooseClass.py` —— 学校教务系统参考（仅参考，勿部署） ★★
- 对接 **`xmyz.xmedu.cn`**（即厦门一中教务系统）：Spring Security 登录（`j_username/j_password` + SHA1 + `jcaptcha` 验证码），查询学期/选修课端点。
- **价值**：让你看清学校真实数据模型与接口形态，写白皮书「甲方（校方）视角」时有据可依。
- ⚠️ **切勿在项目中拿它去自动登录/操作学校真实系统**——涉及账号密码与对方 ToS/隐私，合规风险高。你的交付物应是**新建**一套系统，而非爬取/劫持现有系统。

### 5. `AI小镇/` —— AI 特性 demo 合集（参考） ★
- `dw/index.py` 百度视觉 API 动物识别；`tools/faceu.py` 人脸；`分数计算器`、`homework` 等。是多个独立 AI 小程序（非 Agent 框架）。
- 可作为「视觉/人脸」特性的实现参考，Agent 核心仍需用官方 LLM API 自建。

### 6. `IndexTTS2/` —— TTS 语音（可选） ★
- 完整 TTS 引擎（体积大、依赖多）。若 Agent 需要**语音播报/对话**，可挂载；否则先不做，避免拖累 MVP。

---

## 三、必须重写 / 禁用的部分

### LLM 调用层（含泄露凭证，必须重写）✋
- `GPT.py`：调用第三方代理 `chatgptai.one`（非官方）。
- 桌面根 `gpt.py`：调用 `chat-shared3.zhile.io` 反向代理，**明文写死 Bearer Token 与会话 Cookie（已泄露）**。
- `AI小镇/dw/index.py`：**硬编码百度 `apiKey`/`secretKey`**。
- `chtGPT.py` / `sgAPI.py` / `翻译破解/*`：其它 LLM/翻译调用尝试。
- **正确做法**：按白皮书用 **火山引擎 API / DeepSeek / HiAgent** 写一个干净的 `llm_client.py`，**密钥放环境变量/配置文件，绝不进代码、绝不进 git**。建议把已暴露的百度 Key、ChatGPT Token **立即作废轮换**。

### ⛔ 高危代码——严禁复用（安全/合规/杀软风险）
1. **`控制器/2.0校园版/`**：客户端 `client.py` 把自身复制到 `C:\Windows\`、写**注册表启动项做持久化**、经 cpolar 隧道连接服务器，并用 `subprocess.Popen(shell=True)` **执行远端下发的命令**——典型 RAT（远程控制）模式。名称虽叫「校园版」，实质是远控木马结构，放进学校项目会触发杀软、被认定恶意，且本身不安全。
2. **`OfficeClickToRun3.2.py`**：名不副实，实为 **USB 摆渡/窃密蠕虫**——索取管理员权限，监听插入的 U 盘，把文件名含「答案/小报」乃至全部文件静默拷贝到隐藏的 `C:\bak`（`attrib +s +h`）。
3. `NewProject/RestoreCracker/`、`PCLCE_Authentic_Verification_Unlocker.py`、`FastRestoreKiller`：密码/恢复破解类，不建议碰。
4. `轰炸机.py` / `pingbomb/`：泛洪/轰炸脚本，风险高。
5. `翻译破解/`：翻译破解脚本（ToS 违规）。
6. （此前已记录）`NB化学油猴脚本.js`：化学实验室 VIP 破解，违反 ToS。

> 这些高危文件建议**就地隔离/删除**，不要混入项目仓库；它们即便对个人学习也建议清理，以免误传或触发安全软件。

---

## 四、推荐的项目技术架构（基于可复用资产）

```
校园 AI Agent 办公系统（赛道一）
├─ 后端：Flask + MongoDB        ← 照搬 L5-学生版 架构
│   ├─ blueprints: auth / form / task / admin
│   ├─ 认证：session + 角色(student/admin)，密码哈希（修掉明文）
│   └─ 数据库：MongoDB（用户/表单模板/任务记录）
├─ AI Agent 层：llm_client.py   ← 用官方火山引擎/DeepSeek/HiAgent 重写
│   ├─ 工具集 tools/：
│   │   ├─ fill_excel（openpyxl）/ fill_docx（python-docx）← 解决“手动填表”
│   │   ├─ omr_scan（复用 omr.py）← 读打印表单/答题卡
│   │   └─ (可选) tts（IndexTTS2）← 语音反馈
│   └─ Agent 逻辑：用户给目标 → 调工具自动完成填表/汇总/提交
├─ 前端：Web/H5（Wireframe 必备，见白皮书）← 参考 L5 的 templates 结构
└─ 部署：内网 Flask 服务（不要做远程控制/持久化那套）
```

**MVP 切法（对应白皮书 Checkpoint）**
- CP1（Day3 22:00）：痛点 = 学生会每周手动填 N 张表；MVP = “给一张表模板+数据，Agent 自动生成填好的 Excel/Word”。
- CP2（Day4 18:00）：架构图（Flask+MongoDB+LLM）+ 三个核心界面草图（登录 / 填表任务页 / 结果页）。
- Day6 Gallery：现场演示 Agent 一键填表 + 可选 OMR 读卡汇总。

---

## 五、合规提醒（对应白皮书 SmartEdu 避坑指南）
- **不碰远控/持久化/窃密代码**（见第三节），它们是项目最大的“技术大坑”与合规红线。
- **不直连学校真实教务系统**爬数据；做独立系统，数据用脱敏样例。
- **密钥不外泄、不进 git**；已泄露的立即轮换。
- **学生隐私**：MongoDB 里的姓名/学号等按白皮书要求做权限与脱敏，避免 SmartEdu 那样的“跨网抓数据”硬伤。
- **MVP 聚焦**：先跑通“自动填表”一个核心功能，别一上来做全端大系统（白皮书明确警告）。

---

## 六、建议的下一步
1. 我可基于 **`L5-学生版` 架构**脚手架出一个最小可运行后端（Flask+MongoDB+登录+角色），并修掉明文密码。
2. 写一个干净的 **`llm_client.py`**（对接火山引擎/DeepSeek），并搭一个“填表 Agent”工具（openpyxl/python-docx）。
3. 把 **`omr.py`** 收编为 `tools/omr_scan.py` 供 Agent 调用。
4. 产出符合评分标准的 **3 个 Wireframe 草图 + 架构图**。

---

*注：本报告为只读分析结论；任何文件移动/删除/重写均需你另行确认。请勿将高危代码或泄露凭证纳入项目。*
