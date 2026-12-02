"""서버 진입점. `python -m app.main`으로 실행한다(TRACKER_DATA_DIR에 데이터 폴더 지정)."""

import asyncio
import logging
import shutil
import threading
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import load_config
from app.db import create_db_engine
from app.identity import IdentityRegistry
from app.middleware import install_middleware
from app.realtime import RealtimeManager
from app.routers import (
    attachments,
    checklist,
    comments,
    events,
    issues,
    labels,
    my_work,
    notifications,
    projects,
    search,
    settings,
    simulation,
    statuses,
    trash,
    users,
)
from app.simulation import Simulation, is_request_in_simulation
from app.services.backup import ensure_daily_backup
from app.tasks import start_background_tasks

VERSION = '0.1.0'
SERVER_PC = '127.0.0.1'
FRONTEND_DIST = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'

log = logging.getLogger('tracker')

ROUTERS = [
    projects,
    statuses,
    issues,
    checklist,
    comments,
    users,
    attachments,
    labels,
    search,
    events,
    notifications,
    settings,
    my_work,
    trash,
    simulation,
]


def create_app(config=None) -> FastAPI:
    config = config or load_config()
    engine = create_db_engine(config.database)
    registry = IdentityRegistry(config.data_dir / 'users.toml', engine)
    sandbox = Simulation(config)  # 시뮬레이션 모드용 연습 공간
    realtime = RealtimeManager(registry, engine, VERSION, sandbox)
    # 첨부 파일과 백업이 같은 파일을 동시에 건드리지 않게 하는 잠금
    file_lock = threading.RLock()

    @asynccontextmanager
    async def lifespan(app):
        registry.reload()
        try:
            await asyncio.to_thread(ensure_daily_backup, config, file_lock)
        except Exception:
            log.exception('시작 시 일일 백업 실패')
        tasks = start_background_tasks(engine, config, registry, realtime, file_lock)
        yield
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        engine.dispose()
        sandbox.dispose()

    app = FastAPI(title='업무 관리 도구', lifespan=lifespan)
    app.state.file_lock = file_lock
    app.state.config = config
    app.state.engine = engine
    app.state.registry = registry
    app.state.realtime = realtime
    app.state.simulation = sandbox

    for module in ROUTERS:
        app.include_router(module.router)
    install_middleware(app, engine, registry, realtime, sandbox)

    @app.websocket('/ws')
    async def websocket(ws: WebSocket):
        await realtime.serve(ws)

    @app.get('/api/health')
    def health():
        return {'status': 'ok', 'version': VERSION}

    @app.get('/api/me')
    def me(request: Request):
        ip = request.client.host if request.client else ''
        user = registry.lookup(ip)
        if not user:
            return JSONResponse({'registered': False, 'ip': ip}, status_code=403)
        result = {'registered': True, 'user': user, 'version': VERSION, 'ip': ip}
        if is_request_in_simulation(request):
            # 시뮬레이션 안에서는 예시 팀원으로 보인다. 실제 접속자는 pc_user
            result.update(simulation=True, user=sandbox.actor(), pc_user=user)
            return result
        # 디스크 여유와 팀원 설정 오류는 서버 PC에서만 알린다
        if ip == SERVER_PC:
            try:
                free = shutil.disk_usage(config.data_dir).free
                if free < config.disk_warning_bytes:
                    result['disk_warning'] = {
                        'free_bytes': free,
                        'threshold_bytes': config.disk_warning_bytes,
                    }
            except OSError:
                log.exception('여유 공간을 확인하지 못했습니다')
            if registry.error:
                result['configuration_error'] = registry.error
        return result

    mount_frontend(app)
    return app


def mount_frontend(app: FastAPI) -> None:
    """빌드한 화면(frontend/dist)을 내보낸다. 화면 주소는 모두 index.html로 보낸다."""
    if (FRONTEND_DIST / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=FRONTEND_DIST / 'assets'), name='assets')

    @app.get('/{path:path}', include_in_schema=False)
    def frontend(path: str):
        if path.startswith('api/') or not (FRONTEND_DIST / 'index.html').is_file():
            return JSONResponse(
                {'detail': '찾을 수 없습니다. 프론트엔드를 빌드했는지 확인하세요.'}, status_code=404
            )
        return FileResponse(FRONTEND_DIST / 'index.html')


if __name__ == '__main__':
    config = load_config()
    uvicorn.run(
        create_app(config), host=config.host, port=config.port, workers=1, proxy_headers=False
    )
