# 在线课程管理系统（Online Course Management System）

基于 **Vue 3 + TypeScript + FastAPI + MySQL 8.0 + ChromaDB + DeepSeek API** 构建的管理员、教师、学生三端一体化在线课程管理与 AI 导学平台。系统采用「深蓝液态玻璃左侧栏 + 浅色冰川液态玻璃主工作区」现代界面设计，完整覆盖教务管控、课程学习、作业测验、成绩分析、主题讨论与课程级 RAG 智能导学全流程。

---

## 一、核心功能特性

### 1. 教务管控与基础学习平台
- **账号认证与安全**：基于学号（6 位纯数字）/ 工号（8 位纯数字）的唯一登录凭证，支持角色权限控制（RBAC）、单账号单会话互斥及同浏览器多标签页 `sessionStorage` 隔离。
- **师生注册与专业班级字典**：支持教师与学生双角色自助注册，内置「学科大类 → 专业类 → 具体专业 → 班级」多级联动选择与友好表单校验。
- **课程授权与选课审批**：支持多教师协同授课授权、按教学班级批量导入选课权限，以及学生自主选课申请与任课教师审批闭环。
- **多形态教学资源学习**：按章节树组织教学课件与资料，支持 PDF/Office 文档（≤ 20MB）与音视频（≤ 300MB）在线查阅/分段播放及学习进度断点记录。
- **个性化课程推荐**：结合学生专业培养方向与课程关联度生成课程推荐列表与推荐理由。

### 2. 教学业务全闭环
- **作业管理与评阅**：支持在线文本 + 附件双模式提交、截止前重交覆盖、跨课程待提交作业倒计时总览与按班级批量打包导出 ZIP。
- **题库建设与在线测验**：支持单选、多选、判断、简答四类题型，提供手动选题与按知识点/难度规则自动抽题；限时测验内置真实截止时间戳倒计时、退出/刷新草稿恢复、剩余 3 分钟弹窗预警及归零自动交卷。
- **错题管理与成绩统计**：测验错题自动沉淀并支持按知识点/题型/难度多维筛选；集成 ECharts 成绩分布统计与 CSV/XLSX 成绩导出。
- **主题讨论与待办提醒**：支持多级嵌套回复展开，并对教师待评阅作业、待审批选课及学生新发布作业提供实时红点/红框提醒。

### 3. AI 智能教学与导学扩展
- **课程资料自动知识化（ChromaDB）**：上传 `.pdf` / `.docx` / `.pptx` / `.txt` / `.md` 等课件自动切块向量化入库，支持扫描件 PDF 识别提醒、章节变更自动重索引与手动重建索引。
- **教师智能备课与 AI 题库解析**：基于 DeepSeek SSE 流式生成课程教学大纲与章节知识点结构，支持表单微调与一键事务入库；支持上传试卷文档或粘贴题目文本自动解析为四类题型草稿，审阅后批量入库。
- **教师智能作业预评**：支持逐份队列批量 AI 预评（PII 隐私脱敏、长文本头尾截断提示、建议分与扣分明细），强制经教师人工复核后方可发布成绩，异常时自动降级人工批改。
- **学生 AI 导学与课程笔记**：按课程严格隔离的 RAG 知识库流式问答（附可点击课件出处）、章节重点总结、结构化 Markdown 笔记编辑/导出与打印。
- **薄弱知识点诊断与靶向练习**：聚合测验错题与作业薄弱点，一键直达对应补习章节资源并提供四类题型在线靶向自测与 AI 错因解析。

### 4. 界面与交互体验
- **双色调液态玻璃风格**：深蓝极光液态玻璃侧边栏（含弹性滑动玻璃选中胶囊与底部用户信息卡）搭配浅色冰川液态玻璃主画布、磨砂卡片与浮层弹窗。
- **克制的微交互动效**：全卡片悬停触发边缘流光、光标聚光微倾斜、KPI 数字滚动唤醒与 `prefers-reduced-motion` 无障碍降级支持。

---

## 二、技术栈

| 分层 | 技术选型 |
| :--- | :--- |
| **前端** | Vue 3、TypeScript、Vite 6、Pinia、Vue Router、Element Plus、ECharts |
| **后端** | Python 3.10+、FastAPI、SQLAlchemy、Pydantic、Uvicorn、PyMySQL |
| **关系数据库** | MySQL 8.0+（`InnoDB` / `utf8mb4`，含 26 张核心表、4 个视图、3 个存储过程、5 个触发器） |
| **AI 与向量检索** | DeepSeek API（OpenAI 兼容 SSE 流式协议）、ChromaDB（嵌入式本地持久化向量库） |
| **自动化测试** | pytest（后端接口与业务单元测试）、Playwright（浏览器端到端回归测试） |

---

## 三、项目目录结构

```text
.
├── backend/                # FastAPI 后端服务与业务逻辑
│   ├── app/                # 路由、模型、服务、RAG 检索与安全模块
│   ├── tests/              # pytest 单元测试
│   ├── .env.example        # 环境变量模板
│   └── requirements.txt    # Python 依赖清单
├── frontend/               # Vue 3 + TypeScript 前端工程
│   ├── src/                # 页面视图、布局、组件、API 封装与液态玻璃样式系统
│   └── package.json        # 前端依赖与构建脚本
├── sql/                    # 数据库建表、视图/存储过程/触发器、种子数据与初始化脚本
│   ├── 01_schema.sql
│   ├── 02_views_procs_triggers.sql
│   ├── 03_seed_data.sql
│   └── init_db.py
└── tests_e2e/              # Playwright 三增量端到端自动化测试脚本
```

---

## 四、环境要求

- **Python**：3.10 / 3.11 / 3.12（建议使用虚拟环境 `venv` 或 Conda）
- **Node.js**：20 LTS 及以上
- **MySQL**：8.0 及以上（字符集 `utf8mb4`，排序规则 `utf8mb4_0900_ai_ci`）

---

## 五、快速启动

### 1. 克隆仓库并配置后端环境

```bash
git clone https://github.com/baojiange828/online-course-managment.git
cd online-course-managment/backend

# 创建并激活虚拟环境（示例）
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

编辑 `backend/.env`，填写你的 MySQL 数据库密码与 DeepSeek API Key（**请勿将含真实密钥的 `.env` 提交至版本库**）：

```env
# MySQL 8.0 数据库配置
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=online_course_mgmt

# AI 大模型配置（DeepSeek OpenAI 兼容协议）
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
LLM_API_KEY=your_deepseek_api_key

# 向量化模式（默认 local_onnx，本地嵌入式 ChromaDB 检索，无需额外 Embedding 密钥）
EMBEDDING_PROVIDER=local_onnx
# 如需切换云端 OpenAI 兼容 Embedding 服务，改为 cloud 并配置以下三项后重建索引：
# EMBEDDING_BASE_URL=https://api.example.com/v1
# EMBEDDING_MODEL=BAAI/bge-m3
# EMBEDDING_API_KEY=your_embedding_api_key
```

### 2. 初始化数据库

在项目根目录执行一键初始化脚本（自动建库、建表、创建视图/存储过程/触发器并导入基础字典与初始数据）：

```bash
python sql/init_db.py
```

### 3. 启动后端服务

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

后端默认监听 `http://127.0.0.1:8000`，Swagger 接口文档地址为 `http://127.0.0.1:8000/docs`。

### 4. 安装并启动前端服务

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 `http://localhost:5173` 即可使用。

---

## 六、初始管理员账号

系统统一使用 **工号 / 学号** 登录，初始化完成后默认内置以下管理员账号（教师与学生账号可通过登录页「注册账号」自助注册，或由管理员在「用户管理」中创建）：

| 角色 | 登录工号 | 默认密码 | 说明 |
| :--- | :--- | :--- | :--- |
| 管理员 | `10000001` | `Admin@123` | 首次部署上线后建议在右上角菜单中及时修改默认密码 |

---

## 七、测试与构建验证

```bash
# 1. 后端接口与业务逻辑单元测试
cd backend
pytest -v

# 2. 前端类型检查与生产构建
cd frontend
npm run build

# 3. 浏览器端到端（Playwright）回归测试（需先安装 playwright 及 chromium）
python tests_e2e/test_v1_e2e.py
python tests_e2e/test_v2_e2e.py
python tests_e2e/test_v3_e2e.py
```

---

## 八、Linux 生产部署参考（Ubuntu 22.04 + Nginx + systemd）

1. **推荐配置**：`2 核 4GiB` 及以上、`Ubuntu 22.04 LTS`、`Node.js 20 LTS`、`MySQL 8.0`（建议仅监听 `127.0.0.1:3306`，安全组仅开放 `80` / `443` / `22`）。
2. **后端守护进程**：建议使用 `systemd` 以单进程模式启动 `uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1`，保障单账号会话互斥状态与本地持久化 ChromaDB 文件锁一致性。
3. **Nginx 反向代理关键项**：
   - 前端静态托管 `frontend/dist`，`location /` 配置 `try_files $uri $uri/ /index.html;` 以支持 Vue Router History 模式；
   - 设置 `client_max_body_size 320M;` 适配 300MB 教学视频上传；
   - `/api/` 转发至 `http://127.0.0.1:8000` 并开启 `proxy_http_version 1.1;`、`proxy_set_header Connection "";`、`proxy_buffering off;`、`proxy_cache off;`、`proxy_read_timeout 300s;` / `proxy_send_timeout 300s;`，确保 SSE 流式输出、大文件上传与音视频分段播放畅通。
