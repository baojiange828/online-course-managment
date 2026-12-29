# 在线课程管理系统（Online Course Management System）

前后端分离 B/S 单后端一体化在线课程管理与 AI 导学平台，基于 **Vue 3 + TypeScript + Element Plus**、**FastAPI + SQLAlchemy 2.x**、**MySQL 8.0** 与 **ChromaDB** 构建，覆盖管理员、任课教师与学生三端全流程教学管理。

---

## 目录结构

```text
D:\course\
├── sql/                        # MySQL 8.0 建库、视图/存储过程/触发器、种子数据与初始化脚本
│   ├── 01_schema.sql           # 建库 online_course_mgmt、22 张 InnoDB 表与 36 项核心索引
│   ├── 02_views_procs_triggers.sql # 4 视图、3 存储过程、3 核心触发器 + 2 配套镜像触发器
│   ├── 03_seed_data.sql        # 幂等演示种子数据（含 bcrypt 真实密码哈希）
│   └── init_db.py              # 一键建库导入与对象核验脚本
├── backend/                    # FastAPI 后端工程（Python 3.11 / SQLAlchemy 2.x）
├── frontend/                   # Vue 3 + TypeScript + Vite 前端工程
├── .gitignore
└── README.md
```

---

## 快速启动指南

### 1. 配置 MySQL 密码（必做）

打开后端环境配置文件 `D:\course\backend\.env`（如不存在请先由 `D:\course\backend\.env.example` 复制创建），将 `MYSQL_PASSWORD` 修改为您本机 MySQL 8.0 的真实密码：

```ini
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=请填写您的MySQL真实密码
MYSQL_DATABASE=online_course_mgmt
```

> 如需启用 V3.0 智能备课/评阅/RAG 导学，可在同一 `.env` 文件中补充 `LLM_API_KEY`（DeepSeek API Key）及 `EMBEDDING_PROVIDER`（支持 `local_onnx` 或 `cloud`）。

### 2. 一键初始化数据库

确保本机 MySQL 8.0 服务已启动，在 PowerShell 中执行：

```powershell
D:\anaconda\python.exe D:\course\sql\init_db.py
```

脚本会自动读取 `D:\course\backend\.env`，依次执行 `01_schema.sql`、`02_views_procs_triggers.sql` 与 `03_seed_data.sql`，同时在 `UPLOAD_DIR`（默认 `D:\course\backend\uploads`）幂等生成 10 份演示资源占位文件（PDF/PPTX/MP4/MP3，避免首次点击预览/下载报 404），并输出核验报告：
- **22 张基础表**（InnoDB / `utf8mb4_0900_ai_ci`）与 **36 项核心索引**
- **4 个业务视图**：`v_pending_homeworks`、`v_student_course_scores`、`v_class_course_score_stats`、`v_student_weak_knowledge_points`
- **3 个存储过程**：`sp_batch_enroll_students`、`sp_calc_course_final_score`、`sp_recalc_quiz_attempt_score`
- **3 个核心触发器 + 2 个配套镜像触发器**：`trg_quiz_answers_after_insert`、`trg_quiz_answers_after_update`、`trg_ai_grading_after_update`、`trg_discussion_replies_after_insert`、`trg_discussion_replies_after_delete`

> 若仅需建结构而不导入演示数据，可附加 `--skip-seed` 参数；所有脚本均支持安全重复执行（幂等）。

### 3. 启动后端服务（FastAPI）

```powershell
cd D:\course\backend
D:\anaconda\python.exe -m pip install -r requirements.txt
D:\anaconda\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- 健康检查：`http://127.0.0.1:8000/api/v1/health`
- Swagger API 文档：`http://127.0.0.1:8000/docs`

### 4. 启动前端服务（Vue 3 + Vite）

```powershell
cd D:\course\frontend
npm install
npm run dev
```

- 前端访问地址：`http://127.0.0.1:5173`（Vite 已配置 `/api` 反向代理至 `http://127.0.0.1:8000`）
- 生产构建命令：`npm run build`

### 5. 运行自动化测试

**后端单元测试（pytest，基于 SQLite 内存库，不污染 MySQL）：**

```powershell
cd D:\course\backend
D:\anaconda\python.exe -m pytest -v
```

**前端类型检查与构建验证：**

```powershell
cd D:\course\frontend
npm run build
```

---

## 演示账号表（`03_seed_data.sql`）

| 角色 | 登录账号 | 密码 | 姓名 | 工号/学号 | 专业 | 班级 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 管理员 | `admin` | `Admin@123` | 系统管理员 | `A0001` | — | — |
| 教师 | `teacher1` | `Teacher@123` | 张明远 | `T1001` | 计算机科学与技术 | — |
| 教师 | `teacher2` | `Teacher@123` | 李静怡 | `T1002` | 软件工程 | — |
| 教师 | `teacher3` | `Teacher@123` | 王志强 | `T1003` | 数据科学 | — |
| 学生 | `student1` | `Student@123` | 陈思远 | `20220101` | 计算机科学与技术 | 计科2201 |
| 学生 | `student2` | `Student@123` | 林雨晴 | `20220102` | 计算机科学与技术 | 计科2201 |
| 学生 | `student3` | `Student@123` | 周浩然 | `20220201` | 计算机科学与技术 | 计科2202 |
| 学生 | `student4` | `Student@123` | 赵欣怡 | `20220202` | 软件工程 | 软工2201 |
| 学生 | `student5` | `Student@123` | 刘宇航 | `20220301` | 软件工程 | 软工2201 |
| 学生 | `student6` | `Student@123` | 孙嘉琪 | `20220401` | 数据科学 | 数科2201 |
