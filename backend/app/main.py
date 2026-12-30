from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.routers import (
    admin_router,
    ai_router,
    auth_router,
    course_router,
    dict_router,
    discussion_router,
    homework_router,
    overview_router,
    quiz_router,
    recommend_router,
    resource_router,
)
from app.schemas.common import ok

FIELD_LABELS: dict[str, str] = {
    "user_code": "学号/工号",
    "username": "用户名",
    "password": "密码",
    "old_password": "原密码",
    "new_password": "新密码",
    "real_name": "真实姓名",
    "role": "角色",
    "major_id": "所属专业",
    "class_id": "所属班级",
    "title": "标题/职称",
    "department": "所属院系",
    "email": "电子邮箱",
    "phone": "手机号码",
    "course_code": "课程代码",
    "credit": "学分",
    "total_hours": "总学时",
    "status": "状态",
    "week_no": "授课周次",
    "name": "名称",
    "description": "描述内容",
    "deadline_at": "截止时间",
    "max_score": "满分分值",
    "final_score": "评分",
    "stem": "题干内容",
    "question_type": "题目类型",
    "start_at": "开始时间",
    "end_at": "截止时间",
    "duration_minutes": "答题时长",
    "max_attempts": "最大作答次数",
    "content": "正文内容",
    "topic": "课程主题",
    "objectives": "教学目标",
    "total_weeks": "授课周数",
    "syllabus_md": "教学大纲内容",
    "chapters": "章节列表",
    "submission_ids": "待评阅提交列表",
    "homework_id": "作业编号",
    "question": "提问内容",
    "content_md": "笔记内容",
    "source_type": "笔记来源类型",
    "question_id": "题目编号",
    "student_answer_json": "学生作答",
    "items": "题目列表",
    "chapter_id": "所属章节",
    "knowledge_point_id": "关联知识点",
}


def _format_validation_error(err: dict) -> str:
    raw_msg = str(err.get("msg", ""))
    err_type = str(err.get("type", ""))
    loc_parts = [str(x) for x in err.get("loc", []) if x not in ("body", "__root__")]
    field_key = loc_parts[-1] if loc_parts else ""
    label = FIELD_LABELS.get(field_key, field_key or "参数")

    if raw_msg.startswith("Value error, "):
        return raw_msg[len("Value error, ") :].strip()
    if "value is not a valid email address" in raw_msg or err_type == "value_error":
        if field_key == "email":
            return "请输入有效的电子邮箱格式"
        return raw_msg.replace("Value error, ", "").strip() or f"{label}格式不正确"
    if err_type == "missing":
        return f"请填写{label}"
    if err_type == "string_too_short":
        min_len = err.get("ctx", {}).get("min_length")
        return f"{label}长度不能少于 {min_len} 个字符" if min_len else f"{label}长度过短"
    if err_type == "string_too_long":
        max_len = err.get("ctx", {}).get("max_length")
        return f"{label}长度不能超过 {max_len} 个字符" if max_len else f"{label}长度过长"
    if err_type == "string_pattern_mismatch":
        return f"{label}格式不符合要求，请检查后重新输入"
    if err_type in ("int_parsing", "int_type", "float_parsing"):
        return f"{label}必须为有效的数字"
    if err_type == "literal_error":
        return f"{label}选项不合法，请重新选择"
    return f"{label}格式不正确，请检查输入"


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "Content-Range",
            "Accept-Ranges",
            "Content-Length",
        ],
    )

    @app.exception_handler(AppException)
    async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "data": exc.data},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        msg = _format_validation_error(errors[0]) if errors else "参数校验失败，请检查输入"
        return JSONResponse(
            status_code=400,
            content={"code": ErrorCode.PARAM_INVALID, "message": msg, "data": None},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        status_to_code = {
            400: ErrorCode.PARAM_INVALID,
            401: ErrorCode.UNAUTHORIZED,
            403: ErrorCode.FORBIDDEN,
            404: ErrorCode.NOT_FOUND,
            409: ErrorCode.ENROLLMENT_DUPLICATE,
            503: ErrorCode.AI_SERVICE_UNAVAILABLE,
        }
        code = status_to_code.get(exc.status_code, exc.status_code * 100)
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": code, "message": str(exc.detail), "data": None},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"code": 50000, "message": f"服务器内部错误: {type(exc).__name__}", "data": None},
        )

    @app.get(f"{settings.API_V1_PREFIX}/health", tags=["系统健康"])
    def health_check():
        return ok(
            {
                "status": "ok",
                "service": "online-course-mgmt-backend",
                "version": settings.APP_VERSION,
            }
        )

    prefix = settings.API_V1_PREFIX
    app.include_router(dict_router.router, prefix=prefix)
    app.include_router(auth_router.router, prefix=prefix)
    app.include_router(overview_router.router, prefix=prefix)
    app.include_router(admin_router.router, prefix=prefix)
    app.include_router(course_router.router, prefix=prefix)
    app.include_router(resource_router.router, prefix=prefix)
    app.include_router(recommend_router.router, prefix=prefix)
    app.include_router(homework_router.router, prefix=prefix)
    app.include_router(quiz_router.router, prefix=prefix)
    app.include_router(discussion_router.router, prefix=prefix)
    app.include_router(ai_router.router, prefix=prefix)

    return app


app = create_app()
