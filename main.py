import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.middleware.cors import CORSMiddleware

from app.api.lifespan import lifespan
from app.api.routers.auth_router import auth_router
from app.api.routers.health_router import health_router
from app.api.routers.query_router import query_router
from app.core.context import request_id_ctx_var

app = FastAPI(lifespan=lifespan)
app.include_router(query_router)
app.include_router(health_router)
app.include_router(auth_router)


# 配置 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=[               # 允许的源（域名列表）
        "http://localhost:3000",   # 前端开发服务器
        "http://localhost:5176",   # Vue 前端开发服务器
        "http://localhost:8080",
    ],
    allow_credentials=True,       # 允许携带 Cookie
    # allow_methods=["*"],          # 允许的 HTTP 方法
    # allow_headers=["*"],          # 允许的请求头
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,                  # 预检请求缓存 10 分钟
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = uuid.uuid4()
    request_id_ctx_var.set(request_id)
    response = await call_next(request)
    response.headers["X-Request-Id"] = str(request_id)
    return response


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    # 1. 请求前的处理：记录开始时间
    start_time = time.time()

    # 2. 将请求传递给下一个中间件或路由函数
    response = await call_next(request)

    # 3. 响应后的处理：计算处理时间并添加响应头
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


