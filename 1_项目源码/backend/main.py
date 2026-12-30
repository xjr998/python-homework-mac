import asyncio
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4
from urllib.parse import urlparse
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from backend.config import APP_ID, DB_PATH, DISCLAIMER, MAX_UPLOAD, OUTPUTS, ROOT
from backend.event_bus import EventBus
from backend.orchestrator import Orchestrator
from backend.store import Store


def create_app(db_path=DB_PATH, outputs=OUTPUTS):
    store = Store(db_path)
    bus = EventBus(store)
    orchestrator = Orchestrator(bus, store, Path(outputs))
    tasks = set()

    @asynccontextmanager
    async def lifespan(app):
        yield
        for task in tuple(tasks):
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="Q17 简历工作台", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    app.state.store, app.state.bus = store, bus

    @app.middleware("http")
    async def local_boundary(request, call_next):
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "只允许本地页面同源访问"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["Cache-Control"] = "no-store"
        return response

    def require_run(run_id):
        try:
            if str(UUID(run_id)) != run_id:
                raise ValueError()
        except ValueError:
            raise HTTPException(400, "无效run_id")
        run = store.get(run_id)
        if run is None:
            raise HTTPException(404, "任务不存在")
        return run

    @app.get("/")
    async def home():
        return FileResponse(ROOT / "frontend" / "index.html")

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "app": APP_ID, "instance": getattr(app.state, "instance", ""), "disclaimer": DISCLAIMER}

    @app.post("/api/stop")
    async def stop(token: str = Form(...)):
        expected = getattr(app.state, "stop_token", "")
        if not expected or not secrets.compare_digest(token, expected):
            raise HTTPException(403, "停止口令无效")
        app.state.server.should_exit = True
        return {"status": "stopping"}

    @app.post("/api/runs")
    async def reserve():
        run_id = str(uuid4())
        store.create(run_id)
        return {"run_id": run_id}

    @app.get("/api/events")
    async def events(request: Request, run_id: str, after: int = 0):
        require_run(run_id)
        try:
            cursor = max(0, int(request.headers.get("last-event-id", after)))
        except ValueError:
            raise HTTPException(400, "事件游标无效")

        async def gen():
            nonlocal cursor
            with bus.subscribe(run_id) as queue:  # 同步方法，不加await。
                yield "event: connected\ndata: " + json.dumps({"run_id": run_id}) + "\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    for event in store.events(run_id, cursor):
                        cursor = event["seq"]
                        yield f"id: {cursor}\ndata: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                    if store.get(run_id)["status"] in {"completed", "needs_input", "failed", "interrupted"}:
                        break
                    try:
                        await asyncio.wait_for(queue.get(), timeout=12)
                    except asyncio.TimeoutError:
                        yield ": heartbeat\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.post("/api/generate", status_code=202)
    async def generate(run_id: str = Form(...), jd: str = Form(...), online: bool = Form(False), resume: UploadFile = File(...)):
        run = require_run(run_id)
        if run["status"] != "waiting":
            raise HTTPException(409, "该任务已提交，请新建任务")
        if not bus.connected(run_id):
            raise HTTPException(409, "请先连接/api/events并收到connected事件，再提交任务")
        if not (20 <= len(jd.strip()) <= 15000):
            raise HTTPException(400, "JD需为20至15000字符")
        if Path(resume.filename or "").suffix.lower() not in {".pdf", ".docx"}:
            raise HTTPException(400, "只支持PDF/DOCX简历")
        data = await resume.read(MAX_UPLOAD + 1)
        await resume.close()
        if not data or len(data) > MAX_UPLOAD:
            raise HTTPException(413, "简历为空或超过8MB")
        if len(tasks) >= 4:
            raise HTTPException(429, "已有多个任务处理中，请稍后提交")
        if not store.claim(run_id):
            raise HTTPException(409, "任务重复提交")
        task = asyncio.create_task(orchestrator.run(run_id, data, resume.filename or "resume.docx", jd, online))
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return {"run_id": run_id, "status": "running"}

    @app.get("/api/runs/{run_id}")
    async def run_detail(run_id: str):
        return require_run(run_id)

    @app.get("/api/files/{run_id}/{filename}")
    async def download(run_id: str, filename: str):
        run = require_run(run_id)
        if not run.get("result") or filename not in run["result"].get("files", []):
            raise HTTPException(404, "产物不存在或任务尚未完成")
        path = Path(outputs) / run_id / filename
        if not path.is_file() or path.resolve().parent != (Path(outputs) / run_id).resolve():
            raise HTTPException(404, "产物不存在")
        return FileResponse(path, filename=filename)

    app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")
    return app


app = create_app()
