from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.routers import (
    admin_router,
    auth_router,
    course_router,
    overview_router,
    recommend_router,
    resource_router,
)
from app.schemas.common import ok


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
        if errors:
            first = errors[0]
            loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
            msg = f"参数校验失败: {loc} - {first.get('msg', '')}".strip(" -")
        else:
            msg = "参数校验失败"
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
    app.include_router(auth_router.router, prefix=prefix)
    app.include_router(overview_router.router, prefix=prefix)
    app.include_router(admin_router.router, prefix=prefix)
    app.include_router(course_router.router, prefix=prefix)
    app.include_router(resource_router.router, prefix=prefix)
    app.include_router(recommend_router.router, prefix=prefix)

    return app


app = create_app()
