# 在线课程管理系统（Online Course Management System）

面向管理员、任课教师与学生的三端一体化在线课程管理与 AI 导学平台（当前已完成 **增量 1 / V1.1** 与 **增量 2 / V2.0 教学业务全闭环**，涵盖作业布置/双模式提交/按班级导出 ZIP/评分发布、题库/手动与规则组卷/限时在线测验/主客观判分/错题自动沉淀、ECharts 成绩统计与 CSV/XLSX 导出、在线主题讨论与楼中楼回复）。

---

## 一、环境要求

- **Python**：3.11 / 3.12（本机推荐 `D:\anaconda\python.exe`）
- **Node.js**：18+（含 npm）
- **MySQL**：8.0+（`InnoDB` / `utf8mb4` / `utf8mb4_0900_ai_ci`）

---

## 二、快速启动步骤

### 1. 安装后端依赖并配置 `.env`

```powershell
cd D:\course\backend
D:\anaconda\python.exe -m pip install -r requirements.txt
# 首次拉取代码时复制模板：
# Copy-Item .env.example .env
```

打开 `backend/.env`，填写本机 MySQL 8.0 密码：
```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=你的MySQL密码
MYSQL_DATABASE=online_course_mgmt
```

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

1. **后端接口与业务逻辑单元测试（`pytest`）**：
   ```powershell
   cd D:\course\backend
   D:\anaconda\python.exe -m pytest -v
   ```
2. **前端 TypeScript 类型检查与生产构建**：
   ```powershell
   cd D:\course\frontend
   npm run build
   ```
3. **浏览器端到端（E2E）自动化测试（`Playwright`）**：
   ```powershell
   # V1.1 核心平台、双角色注册与多标签防串号回归
   D:\anaconda\python.exe D:\course\tests_e2e\test_v1_e2e.py
   # V2.0 作业、题库测验、ECharts 成绩统计与主题讨论全闭环
   D:\anaconda\python.exe D:\course\tests_e2e\test_v2_e2e.py
   ```
