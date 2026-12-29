#!/usr/bin/env python3
"""
《在线课程管理系统设计与实现》一键建库与初始化脚本

使用方法:
    D:\\anaconda\\python.exe D:\\course\\sql\\init_db.py

说明:
    1. 自动从 D:\\course\\backend\\.env 读取 MySQL 连接配置
       (MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE)。
    2. 依次执行 01_schema.sql、02_views_procs_triggers.sql、03_seed_data.sql。
    3. 未传 --skip-seed 时，按 backend/.env 中的 UPLOAD_DIR 幂等生成 10 份演示资源占位文件
       （PDF/PPTX/MP4/MP3）及 uploads/.gitkeep，确保首次预览/下载不报 404。
    4. 核验并输出数据库对象数量（26 张表、4 个视图、3 个存储过程、3 个核心触发器 + 2 个镜像触发器）。
    5. 如从旧版 22 表库升级，请附加 `--reset` 参数先清空重建数据库。
"""

from __future__ import annotations

import argparse
import io
import os
import re
import struct
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

PLACEHOLDER_PASSWORDS = {
    "",
    "YOUR_MYSQL_PASSWORD_HERE",
    "your_mysql_password",
    "your_password_here",
    "CHANGE_ME",
    "changeme",
    "<your_mysql_password>",
}

SQL_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SQL_DIR.parent
DEFAULT_ENV_PATH = PROJECT_ROOT / "backend" / ".env"

SQL_FILES = [
    ("01_schema.sql", "建库与 26 张表（含专业/班级/学生/教师分表）及核心索引"),
    ("02_views_procs_triggers.sql", "4 个视图、3 个存储过程与 5 个触发器（3核心+2镜像）"),
    ("03_seed_data.sql", "幂等演示种子数据（含 12 专业 / 27 班级 / 纯数字学工号演示账号）"),
]

# 与 03_seed_data.sql 中 10 份演示资源 file_path 严格一一对应
DEMO_UPLOAD_RESOURCES: List[Tuple[str, str, str]] = [
    ("courses/1/CS101_syllabus.pdf", "pdf", "CS101 Data Structures and Algorithms - Course Syllabus"),
    ("courses/1/CS101_ch1_linked_list.pdf", "pdf", "CS101 Chapter 1 - Sequential Lists and Linked Lists"),
    ("courses/1/CS101_ch1_stack_queue.mp4", "mp4", "CS101 Chapter 1 - Stack and Circular Queue Video"),
    ("courses/1/CS101_ch2_binary_tree.pptx", "pptx", "CS101 Chapter 2 - Binary Tree Traversal Slides"),
    ("courses/2/CS201_ch1_sql_join.pdf", "pdf", "CS201 Chapter 1 - SQL Joins and Views Handout"),
    ("courses/2/CS201_ch2_mvcc.mp3", "mp3", "CS201 Chapter 2 - Transaction Isolation and MVCC Audio"),
    ("courses/2/CS201_ch3_btree_index.pptx", "pptx", "CS201 Chapter 3 - InnoDB B+Tree Index Optimization"),
    ("courses/3/SE202_ch1_uml_guide.pdf", "pdf", "SE202 Chapter 1 - UML Modeling Specification Guide"),
    ("courses/5/DS201_ch1_pandas_handbook.pdf", "pdf", "DS201 Chapter 1 - Pandas Data Cleaning Handbook"),
    ("courses/6/AI301_ch2_rag_architecture.pdf", "pdf", "AI301 Chapter 2 - RAG Vector Retrieval Architecture"),
]


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_minimal_pdf(title: str) -> bytes:
    """生成含完整 %PDF-1.4 对象与 xref/trailer 偏移表的合法最小可渲染 PDF。"""
    safe_title = _pdf_escape(title)
    subtitle = _pdf_escape("Online Course Management System - Demo Teaching Resource Placeholder")
    note = _pdf_escape("You can replace this demo file by uploading a new resource in Teacher Workspace.")
    stream_text = (
        "BT\n"
        "/F1 18 Tf\n"
        "56 760 Td\n"
        f"({safe_title}) Tj\n"
        "/F1 12 Tf\n"
        "0 -32 Td\n"
        f"({subtitle}) Tj\n"
        "/F1 10 Tf\n"
        "0 -24 Td\n"
        f"({note}) Tj\n"
        "ET\n"
    ).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n"
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\n"
            b"endobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_text)} >>\nstream\n".encode("ascii")
            + stream_text
            + b"endstream\nendobj\n"
        ),
    ]

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)


def build_minimal_pptx(title: str) -> bytes:
    """使用标准库 zipfile 生成合法最小 OOXML PPTX 占位演示课件。"""
    escaped_title = (
        title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slides/slide1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )
    presentation_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst>'
        '<p:sldSz cx="9144000" cy="6858000" type="screen4x3"/>'
        '<p:notesSz cx="6858000" cy="9144000"/>'
        "</p:presentation>"
    )
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
        'Target="slides/slide1.xml"/>'
        "</Relationships>"
    )
    slide1_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/>"
        "<p:sp>"
        '<p:nvSpPr><p:cNvPr id="2" name="Title"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        "<p:spPr/>"
        f"<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>{escaped_title}</a:t></a:r></a:p></p:txBody>"
        "</p:sp>"
        "</p:spTree></p:cSld></p:sld>"
    )

    mem = io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slides/slide1.xml", slide1_xml)
    return mem.getvalue()


def _mp4_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + box_type + payload


def build_minimal_mp4() -> bytes:
    """生成合法最小 ISOBMFF MP4 媒体占位容器（支持 HTTP Range 206 流式分段返回）。"""
    ftyp = _mp4_box(b"ftyp", b"isom" + struct.pack(">I", 512) + b"isomiso2mp41")
    # mvhd version 0 (100 bytes payload)
    mvhd_payload = (
        struct.pack(">I", 0)  # version + flags
        + struct.pack(">IIII", 0, 0, 1000, 1000)  # creation, mod, timescale, duration (1s)
        + struct.pack(">I", 0x00010000)  # rate 1.0
        + struct.pack(">H", 0x0100)  # volume 1.0
        + b"\x00" * 10  # reserved
        + struct.pack(">9I", 0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000)  # unity matrix
        + b"\x00" * 24  # pre_defined
        + struct.pack(">I", 2)  # next_track_ID
    )
    mvhd = _mp4_box(b"mvhd", mvhd_payload)
    moov = _mp4_box(b"moov", mvhd)
    mdat = _mp4_box(b"mdat", b"\x00" * 4096)
    return ftyp + moov + mdat


def build_minimal_mp3() -> bytes:
    """生成约 1 秒合法静音 MPEG-1 Layer III (128kbps, 44.1kHz) MP3 文件（支持 Range 206）。"""
    # MPEG-1 Layer III, 128 kbps, 44100 Hz, no padding -> 417 bytes/frame (~26.12ms)
    frame_header = b"\xff\xfb\x90\x00"
    frame = frame_header + (b"\x00" * 413)
    return frame * 40


def resolve_upload_dir(env_path: Path, env_cfg: Dict[str, str]) -> Path:
    """解析 UPLOAD_DIR（相对路径基于 backend/.env 所在目录解析）。"""
    raw_dir = os.environ.get("UPLOAD_DIR") or env_cfg.get("UPLOAD_DIR", "./uploads")
    upload_path = Path(raw_dir)
    if not upload_path.is_absolute():
        upload_path = (env_path.parent / upload_path).resolve()
    return upload_path


def ensure_demo_upload_files(upload_dir: Path) -> Tuple[int, int]:
    """
    幂等生成 03_seed_data.sql 对应的 10 份演示占位资源及 uploads/.gitkeep。
    已存在的实体文件保持原样不覆盖，返回 (新建文件数, 已存在跳过数)。
    """
    upload_dir.mkdir(parents=True, exist_ok=True)
    gitkeep = upload_dir / ".gitkeep"
    if not gitkeep.exists():
        gitkeep.write_text("", encoding="utf-8")

    created = 0
    skipped = 0
    for rel_path, kind, title in DEMO_UPLOAD_RESOURCES:
        target = upload_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            skipped += 1
            continue

        if kind == "pdf":
            data = build_minimal_pdf(title)
        elif kind == "pptx":
            data = build_minimal_pptx(title)
        elif kind == "mp4":
            data = build_minimal_mp4()
        elif kind == "mp3":
            data = build_minimal_mp3()
        else:
            data = f"{title}\n".encode("utf-8")

        target.write_bytes(data)
        created += 1

    return created, skipped


def load_env_file(env_path: Path) -> Dict[str, str]:
    """解析 .env 文件中的键值对，不依赖额外第三方库。"""
    values: Dict[str, str] = {}
    if not env_path.exists():
        return values

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def split_sql_statements(sql_text: str) -> List[str]:
    """
    解析包含 MySQL 客户端 DELIMITER 指令的 SQL 脚本为逐条可执行语句。
    正确处理单行注释(-- / #)、块注释(/* ... */)、单双引号与反引号字符串以及自定义分隔符。
    """
    statements: List[str] = []
    delimiter = ";"
    buf: List[str] = []

    in_single = False
    in_double = False
    in_backtick = False
    in_block_comment = False

    lines = sql_text.splitlines(keepends=True)
    for line in lines:
        stripped = line.strip()
        # 仅当不在字符串/块注释中时识别 DELIMITER 指令
        if (
            not in_single
            and not in_double
            and not in_backtick
            and not in_block_comment
            and stripped.upper().startswith("DELIMITER ")
        ):
            parts = stripped.split(None, 1)
            if len(parts) == 2 and parts[1].strip():
                delimiter = parts[1].strip()
            continue

        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            nxt = line[i + 1] if i + 1 < n else ""

            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                else:
                    i += 1
                continue

            if in_single:
                buf.append(ch)
                if ch == "\\" and i + 1 < n:
                    buf.append(nxt)
                    i += 2
                    continue
                if ch == "'":
                    if nxt == "'":
                        buf.append(nxt)
                        i += 2
                        continue
                    in_single = False
                i += 1
                continue

            if in_double:
                buf.append(ch)
                if ch == "\\" and i + 1 < n:
                    buf.append(nxt)
                    i += 2
                    continue
                if ch == '"':
                    if nxt == '"':
                        buf.append(nxt)
                        i += 2
                        continue
                    in_double = False
                i += 1
                continue

            if in_backtick:
                buf.append(ch)
                if ch == "`":
                    in_backtick = False
                i += 1
                continue

            # 单行注释: -- (后接空白或行尾) 或 #
            if ch == "-" and nxt == "-" and (i + 2 >= n or line[i + 2] in (" ", "\t", "\r", "\n")):
                break
            if ch == "#":
                break

            # 块注释开始（保留 /*! ... */ 条件注释内容交给服务端执行，普通注释跳过）
            if ch == "/" and nxt == "*" and (i + 2 >= n or line[i + 2] != "!"):
                in_block_comment = True
                i += 2
                continue

            # 分隔符匹配
            if line.startswith(delimiter, i):
                stmt = "".join(buf).strip()
                if stmt:
                    statements.append(stmt)
                buf.clear()
                i += len(delimiter)
                continue

            if ch == "'":
                in_single = True
            elif ch == '"':
                in_double = True
            elif ch == "`":
                in_backtick = True

            buf.append(ch)
            i += 1

    trailing = "".join(buf).strip()
    if trailing:
        statements.append(trailing)
    return statements


def replace_database_name(sql_text: str, db_name: str) -> str:
    """如果 .env 自定义了 MYSQL_DATABASE，则将脚本中的默认库名替换为目标库名。"""
    if db_name == "online_course_mgmt":
        return sql_text
    if not re.fullmatch(r"[A-Za-z0-9_]+", db_name):
        raise ValueError(f"非法的 MYSQL_DATABASE 名称: {db_name!r}")
    return sql_text.replace("`online_course_mgmt`", f"`{db_name}`")


def verify_database_objects(cursor, db_name: str) -> Tuple[List[str], List[str], List[str], List[str]]:
    """查询 information_schema 核验表、视图、存储过程与触发器清单。"""
    cursor.execute(
        """
        SELECT TABLE_NAME
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
        """,
        (db_name,),
    )
    tables = [row[0] for row in cursor.fetchall()]

    cursor.execute(
        """
        SELECT TABLE_NAME
        FROM information_schema.VIEWS
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME
        """,
        (db_name,),
    )
    views = [row[0] for row in cursor.fetchall()]

    cursor.execute(
        """
        SELECT ROUTINE_NAME
        FROM information_schema.ROUTINES
        WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'PROCEDURE'
        ORDER BY ROUTINE_NAME
        """,
        (db_name,),
    )
    procs = [row[0] for row in cursor.fetchall()]

    cursor.execute(
        """
        SELECT TRIGGER_NAME
        FROM information_schema.TRIGGERS
        WHERE TRIGGER_SCHEMA = %s
        ORDER BY TRIGGER_NAME
        """,
        (db_name,),
    )
    triggers = [row[0] for row in cursor.fetchall()]

    return tables, views, procs, triggers


def main() -> int:
    parser = argparse.ArgumentParser(description="初始化在线课程管理系统 MySQL 8.0 数据库")
    parser.add_argument(
        "--env-file",
        type=Path,
        default=DEFAULT_ENV_PATH,
        help=f".env 配置文件路径（默认: {DEFAULT_ENV_PATH}）",
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="仅建库建表与视图/存储过程/触发器，跳过 03_seed_data.sql 演示种子数据",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="先 DROP DATABASE 再重建（从旧版 22 表升级至 26 表时必须使用一次）",
    )
    parser.add_argument(
        "--allow-empty-password",
        action="store_true",
        help="允许使用空密码连接本机 MySQL（默认空密码/占位符会中止并提示）",
    )
    args = parser.parse_args()

    env_path: Path = args.env_file
    if not env_path.exists():
        print(f"[错误] 未找到环境配置文件: {env_path}")
        print("请先参考 backend/.env.example 创建 backend/.env 并填写 MySQL 账号密码。")
        return 1

    env_cfg = load_env_file(env_path)
    host = os.environ.get("MYSQL_HOST") or env_cfg.get("MYSQL_HOST", "127.0.0.1")
    port_str = os.environ.get("MYSQL_PORT") or env_cfg.get("MYSQL_PORT", "3306")
    user = os.environ.get("MYSQL_USER") or env_cfg.get("MYSQL_USER", "root")
    password = (
        os.environ["MYSQL_PASSWORD"]
        if "MYSQL_PASSWORD" in os.environ
        else env_cfg.get("MYSQL_PASSWORD", "")
    )
    database = os.environ.get("MYSQL_DATABASE") or env_cfg.get("MYSQL_DATABASE", "online_course_mgmt")

    try:
        port = int(port_str)
    except ValueError:
        print(f"[错误] MYSQL_PORT 配置无效: {port_str!r}")
        return 1

    if password in PLACEHOLDER_PASSWORDS and not (password == "" and args.allow_empty_password):
        print("=" * 72)
        print("[提示] 检测到 MySQL 密码尚未配置（仍为占位符或为空）！")
        print(f"请打开配置文件: {env_path}")
        print("将 MYSQL_PASSWORD=YOUR_MYSQL_PASSWORD_HERE 修改为您本机 MySQL 8.0 的真实密码后重试。")
        print("如本机 MySQL 确实未设置密码，可附加 --allow-empty-password 参数运行。")
        print("=" * 72)
        return 2

    try:
        import pymysql
    except ImportError:
        print("[错误] 缺少 MySQL 驱动依赖 `pymysql`。")
        print("请先安装依赖: D:\\anaconda\\python.exe -m pip install pymysql")
        return 1

    print(f"[信息] 正在连接 MySQL: {user}@{host}:{port} (目标数据库: {database}) ...")
    try:
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset="utf8mb4",
            autocommit=True,
        )
    except Exception as exc:
        print(f"[错误] 无法连接 MySQL 数据库: {exc}")
        print("请检查 MySQL 8.0 服务是否已启动，以及 backend/.env 中的主机、端口、用户名与密码是否正确。")
        return 1

    try:
        with conn.cursor() as cursor:
            if args.reset:
                if not re.fullmatch(r"[A-Za-z0-9_]+", database):
                    raise ValueError(f"非法的 MYSQL_DATABASE 名称: {database!r}")
                print(f"[重置] 正在删除旧库 `{database}` 并准备全新重建 ...")
                cursor.execute(f"DROP DATABASE IF EXISTS `{database}`")

            for filename, desc in SQL_FILES:
                if args.skip_seed and filename == "03_seed_data.sql":
                    print(f"[跳过] {filename}（已指定 --skip-seed）")
                    continue
                sql_path = SQL_DIR / filename
                if not sql_path.exists():
                    print(f"[错误] 缺少 SQL 文件: {sql_path}")
                    return 1
                raw_sql = sql_path.read_text(encoding="utf-8")
                sql_text = replace_database_name(raw_sql, database)
                statements = split_sql_statements(sql_text)
                print(f"[执行] {filename} ({desc}) — 共 {len(statements)} 条 SQL 语句 ...")
                for idx, stmt in enumerate(statements, start=1):
                    try:
                        cursor.execute(stmt)
                    except Exception as exc:
                        preview = " ".join(stmt.split())[:160]
                        print(f"[失败] {filename} 第 {idx} 条语句执行异常: {exc}")
                        print(f"       语句摘要: {preview}")
                        return 1

            tables, views, procs, triggers = verify_database_objects(cursor, database)

            cursor.execute(f"SELECT COUNT(*) FROM `{database}`.`users`")
            user_count = cursor.fetchone()[0]
            cursor.execute(f"SELECT COUNT(*) FROM `{database}`.`majors`")
            major_count = cursor.fetchone()[0]
            cursor.execute(f"SELECT COUNT(*) FROM `{database}`.`classes`")
            class_count = cursor.fetchone()[0]
            cursor.execute(f"SELECT COUNT(*) FROM `{database}`.`courses`")
            course_count = cursor.fetchone()[0]
    finally:
        conn.close()

    core_triggers = {
        "trg_quiz_answers_after_insert",
        "trg_ai_grading_after_update",
        "trg_discussion_replies_after_insert",
    }
    matched_core = sorted(core_triggers.intersection(triggers))
    mirror_triggers = sorted(set(triggers) - core_triggers)

    demo_summary = "已跳过（--skip-seed）"
    if not args.skip_seed:
        upload_dir = resolve_upload_dir(env_path, env_cfg)
        created_cnt, skipped_cnt = ensure_demo_upload_files(upload_dir)
        demo_summary = (
            f"共 {len(DEMO_UPLOAD_RESOURCES)} 份就绪"
            f"（新建 {created_cnt} / 已存在跳过 {skipped_cnt}，目录: {upload_dir}）"
        )

    print("\n" + "=" * 72)
    print(f"数据库 `{database}` 初始化与核验结果")
    print("=" * 72)
    print(f"  数据表 (BASE TABLE): {len(tables):2d} / 26  {'[OK]' if len(tables) == 26 else '[异常]'}")
    print(f"  业务视图 (VIEW)    : {len(views):2d} / 4   {'[OK]' if len(views) == 4 else '[异常]'}")
    print(f"  存储过程 (PROC)    : {len(procs):2d} / 3   {'[OK]' if len(procs) == 3 else '[异常]'}")
    print(
        f"  触发器 (TRIGGER)   : {len(matched_core):2d} 核心 + {len(mirror_triggers)} 配套镜像"
        f"（共 {len(triggers)} 个） {'[OK]' if len(matched_core) == 3 else '[异常]'}"
    )
    print(f"  种子数据核验       : 专业 {major_count} 个，班级 {class_count} 个，用户 {user_count} 人，课程 {course_count} 门")
    print(f"  演示资源占位文件   : {demo_summary}")
    print("-" * 72)
    print("  视图清单    :", ", ".join(views))
    print("  存储过程清单:", ", ".join(procs))
    print("  触发器清单  :", ", ".join(triggers))
    print("=" * 72)

    ok = (
        len(tables) == 26
        and len(views) == 4
        and len(procs) == 3
        and len(matched_core) == 3
    )
    if not ok:
        print("[警告] 数据库对象数量与预期（26表/4视图/3存储过程/3核心触发器）不完全一致，如由旧版升级请加 --reset 参数重试。")
        return 1

    print("[成功] 数据库初始化与全量对象核验全部通过！")
    return 0


if __name__ == "__main__":
    sys.exit(main())
