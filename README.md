# 在线课程管理系统（Online Course Management System）

面向管理员、任课教师与学生的三端一体化在线课程管理与 AI 导学平台，**V3.1 全量完成并已通过云服务器生产部署验证（三增量全闭环，全部 26 页业务路由就绪）**：

- **V1.0 / V1.1 核心平台与课程推荐**：学工号唯一登录（RBAC）、单账号单会话互斥（`40905`）、同浏览器多标签 `sessionStorage` 隔离、师生双角色注册与三级专业/班级联动字典、多教师/按班级批量授权、任课教师选课审批、多形态教学资源在线查阅播放（文档 ≤ 20MB、音视频 ≤ 300MB）与学习进度断点记录、个性化课程推荐。
- **V2.0 教学业务全闭环**：作业布置与跨课程待提交总览、在线文本+附件双模式提交与截止前重交覆盖、按班级批量导出 ZIP、知识点题库与手动/规则自动组卷、限时在线测验（真实截止时间戳倒计时、退出/刷新双层草稿暂存恢复、剩余 3 分钟弹窗预警与归零自动交卷、主客观判分与错题自动沉淀）、独立错题多维筛选复盘、ECharts 成绩统计与 CSV/XLSX 导出、多级递归主题讨论与未处理项红点/红框实时联动。
- **V3.0 / V3.1 AI 智能教学与导学闭环**：
  - **教学资源自动知识化（ChromaDB）**：支持 `.pdf`/`.docx`/`.pptx`/`.txt`/`.md` 及音视频讲稿切块入库，支持扫描件纯图片 PDF 识别警示、修改章节自动重索引、删除资源/课程自动清理向量及每行手动重建索引；资源表全面适配 1280px/150% DPI 与 1440px 视口零横向溢出；
  - **教师智能备课与 AI 题库导入**：DeepSeek SSE 流式生成课程教学大纲与章节知识点结构，支持前端表单微调、按账号/课程切页自动暂存保留与 `append`/`replace` 事务一键导入（`replace` 模式内置题库外键预检与旧资源磁盘/向量清理）；支持上传 `.docx`/`.pdf`/`.txt`/`.md` 试卷或粘贴原始题目文本，由 AI 自动解析为四类题型草稿并匹配本课章节知识点，教师审阅微调后一键原子批量入库；
  - **教师智能作业预评**：前端逐份队列触发批量 AI 预评并展示顶部实时进度条与「停止剩余预评」控制（PII 隐私自动脱敏、超 8000 字符头尾截断警示、输出建议得分/分项扣分明细/评语），强制经 `submitted → ai_grading → ai_draft → 教师复核 → published` 流程，异常自动降级人工批改且全程输出纯中文友好提示；
  - **学生 AI 导学与课程笔记**：按课程严格隔离的 RAG 知识库流式问答（带可点击课件出处、支持会话新建/删除）、课件/章节重点总结、一键转存结构化 Markdown 笔记（支持实时分栏编辑、`.md` 导出与 A4 打印）；
  - **学生错题诊断与靶向刷题**：聚合测验错题与作业低分薄弱知识点，支持 URL `?kpId=` 状态同步、一键直达推荐补习章节资源、四类题型在线靶向自测核对掌握状态，以及 AI 错因解析与诊断回写。

---

## 一、环境要求

- **Python**：3.10 / 3.11 / 3.12（本机开发推荐 `D:\anaconda\python.exe`，Linux 生产环境支持 Ubuntu 22.04 自带 Python 3.10+）
- **Node.js**：20 LTS+（前端基于 Vite 6 构建）
- **MySQL**：8.0+（`InnoDB` / `utf8mb4` / `utf8mb4_0900_ai_ci`）
- **向量数据库与文档解析依赖**：`chromadb>=0.5.0`（本地嵌入式持久化，无需单独部署向量服务）、`python-pptx>=1.0.0`、`python-docx`、`pypdf`、`httpx`（均包含在 `backend/requirements.txt` 中）

---

## 二、快速启动步骤

### 1. 安装后端依赖并配置 `.env`

```powershell
cd D:\course\backend
D:\anaconda\python.exe -m pip install -r requirements.txt
# 首次拉取代码时复制模板：
# Copy-Item .env.example .env
```

打开 `backend/.env`，填写本机 MySQL 8.0 密码与 DeepSeek API Key（切勿将含真实密钥的 `.env` 提交至版本库）：
```env
# MySQL 8.0 数据库配置
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=你的MySQL密码
MYSQL_DATABASE=online_course_mgmt

# AI 大模型配置（DeepSeek OpenAI 兼容协议）
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
LLM_API_KEY=你的DeepSeek_API_Key

# 向量化模式配置（默认 local_onnx，无外网且无需额外 Embedding 密钥即可检索中文课件）
EMBEDDING_PROVIDER=local_onnx
# 如需切换云端 OpenAI 兼容 Embedding 服务，将 EMBEDDING_PROVIDER 改为 cloud 并配置以下项（切换后需重建课程资源索引）：
# EMBEDDING_BASE_URL=https://api.example.com/v1
# EMBEDDING_MODEL=BAAI/bge-m3
# EMBEDDING_API_KEY=你的Embedding_API_Key

# 可选：ChromaDB 持久化目录（默认 backend/chroma_data）
# CHROMA_PERSIST_DIR=./chroma_data
```

> **依赖与向量化说明**：`requirements.txt` 已集成 `chromadb>=0.5.0`、`python-pptx>=1.0.0` 与 `httpx>=0.27.0`。默认 `EMBEDDING_PROVIDER=local_onnx` 模式下，系统使用本地嵌入式 ChromaDB 与确定性中文语义检索（含口语指令停用词剥离与双字词融合打分），仅配置 `LLM_API_KEY` 即可完整运行全部 V3.0 AI 功能。

### 2. 一键初始化数据库（26 表 + 4 视图 + 3 存储过程 + 5 触发器 + 演示数据与占位课件）

- **首次建库**：
  ```powershell
  D:\anaconda\python.exe D:\course\sql\init_db.py
  ```
- **从旧版 22 表升级至新版 26 表（清空重建）**：
  ```powershell
  D:\anaconda\python.exe D:\course\sql\init_db.py --reset
  ```

### 3. 启动后端（端口 8000，Swagger 文档 `http://127.0.0.1:8000/docs`）

```powershell
cd D:\course\backend
D:\anaconda\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. 安装并启动前端（访问 `http://localhost:5173`）

```powershell
cd D:\course\frontend
npm install
npm run dev
```

---

## 三、演示账号一览（统一使用学号 / 工号登录）

> 用户名允许重复（仅作界面展示），全局唯一登录凭证为 **学号（6 位纯数字）** 或 **工号（8 位纯数字）**。
> 前端登录态按标签页使用 `sessionStorage` 隔离，同一浏览器可同时打开多个标签页分别登录管理员、教师、学生账号，互不串号。

| 角色 | 登录学号 / 工号 | 密码 | 姓名 | 专业 / 班级（职称） |
| :--- | :--- | :--- | :--- | :--- |
| 管理员 | `10000001` | `Admin@123` | 系统管理员 | 教务管理 |
| 任课教师 | `20260001` | `Teacher@123` | 张明远 | 计算机科学与技术（教授） |
| 任课教师 | `20260002` | `Teacher@123` | 李静怡 | 软件工程（副教授） |
| 任课教师 | `20260003` | `Teacher@123` | 王志强 | 数据科学与大数据技术（副教授） |
| 学生 | `220101` | `Student@123` | 陈思远 | 计算机科学与技术 / 计科2201 |
| 学生 | `220102` | `Student@123` | 林雨晴 | 计算机科学与技术 / 计科2201 |
| 学生 | `220103` | `Student@123` | 周浩然 | 计算机科学与技术 / 计科2202 |
| 学生 | `220104` | `Student@123` | 赵欣怡 | 软件工程 / 软工2201 |
| 学生 | `220105` | `Student@123` | 刘宇航 | 软件工程 / 软工2201 |
| 学生 | `220106` | `Student@123` | 孙嘉琪 | 数据科学与大数据技术 / 数科2201 |

---

## 四、自动化测试

1. **后端接口与业务逻辑单元测试（`pytest`，共 21 项覆盖 V1 + V2 + V3）**：
   ```powershell
   cd D:\course\backend
   D:\anaconda\python.exe -m pytest -v
   ```
2. **前端 TypeScript 类型检查与生产构建**：
   ```powershell
   cd D:\course\frontend
   npm run build
   ```
3. **浏览器端到端（E2E）三增量全回归测试（`Playwright`）**：
   ```powershell
   # V1.0 / V1.1 核心平台、双角色注册、单会话互斥与多标签防串号回归
   D:\anaconda\python.exe D:\course\tests_e2e\test_v1_e2e.py
   # V2.0 作业、题库测验、ECharts 成绩统计与多级主题讨论全闭环
   D:\anaconda\python.exe D:\course\tests_e2e\test_v2_e2e.py
   # V3.0 / V3.1 资源向量化、智能备课、AI 题库解析、作业预评进度、测验草稿自动交卷与课程隔离 RAG 全闭环
   D:\anaconda\python.exe D:\course\tests_e2e\test_v3_e2e.py
   ```

---

## 五、Linux 云服务器生产部署要点（Ubuntu 22.04 + Nginx + systemd）

1. **推荐配置**：`2 核 4GiB` + `40GiB+ ESSD` + `Ubuntu 22.04 LTS`（Node.js 20 LTS、MySQL 8.0 仅监听 `127.0.0.1:3306`、安全组仅开放 `80` / `443` / `22`）。
2. **后端守护进程（`systemd`）**：使用单工作进程启动 `uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1`，既节省内存，又确保单账号会话互斥状态与本地持久化 ChromaDB 文件锁完全一致。
3. **Nginx 反向代理关键配置**：
   - 前端静态托管 `frontend/dist`，`location /` 配置 `try_files $uri $uri/ /index.html;` 支持 Vue Router History 模式；
   - 设置 `client_max_body_size 320M;` 适配 300MB 教学视频上传；
   - `/api/` 反向代理至 `http://127.0.0.1:8000`，强制配置 `proxy_http_version 1.1;`、`proxy_set_header Connection "";`、`proxy_buffering off;`、`proxy_cache off;` 及 `proxy_read_timeout 300s;` / `proxy_send_timeout 300s;`，保障 DeepSeek SSE 流式输出、大文件上传与音视频 HTTP Range 分段播放畅通无缓冲。
