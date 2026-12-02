"""모든 HTTP 요청에 거는 미들웨어.

1. 보안: 등록된 PC만 /api를 쓸 수 있고, 쓰기 요청은 같은 출처의 JSON만 받는다.
2. 실시간 반영: 쓰기 요청이 성공하면 관련 화면에 WebSocket으로 바뀐 것을 알린다.
"""

import asyncio
from datetime import datetime
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.simulation import is_request_in_simulation
from app.timeutil import stamp, utc_now

WRITE_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')
OPEN_PATHS = ('/api/me', '/api/health')  # 등록하지 않은 PC도 볼 수 있는 주소

# 바뀐 대상(주소의 두 번째·세 번째 부분)으로 프로젝트 키와 이슈 id를 찾는 쿼리
ISSUE_PROJECT = 'JOIN issues i ON i.id = x.issue_id JOIN projects p ON p.id = i.project_id'
SCOPE_QUERIES = {
    'issues': 'SELECT p.key, i.id FROM issues i JOIN projects p ON p.id = i.project_id WHERE i.id = :id',
    'comments': f'SELECT p.key, i.id FROM comments x {ISSUE_PROJECT} WHERE x.id = :id',
    'checklist': f'SELECT p.key, i.id FROM checklist_items x {ISSUE_PROJECT} WHERE x.id = :id',
    'attachments': f'SELECT p.key, i.id FROM attachments x {ISSUE_PROJECT} WHERE x.id = :id',
    'statuses': 'SELECT p.key, NULL FROM statuses x JOIN projects p ON p.id = x.project_id WHERE x.id = :id',
    'labels': 'SELECT p.key, NULL FROM labels x JOIN projects p ON p.id = x.project_id WHERE x.id = :id',
}


def change_scope(engine, path: str):
    """쓰기 주소가 건드리는 (프로젝트 키, 이슈 id). 알 수 없으면 (None, None)."""
    parts = path.strip('/').split('/')
    if len(parts) < 3:
        return None, None
    kind, identifier = parts[1:3]
    if kind == 'projects':
        return identifier, None
    if not identifier.isdigit() or kind not in SCOPE_QUERIES:
        return None, None
    with engine.connect() as conn:
        row = conn.execute(text(SCOPE_QUERIES[kind]), {'id': int(identifier)}).first()
        return tuple(row) if row else (None, None)


async def notify_since(engine, realtime, started: datetime, simulation: bool = False) -> None:
    """started 이후 만들어진 알림을 받는 사람에게만 알린다."""

    def created():
        with engine.connect() as conn:
            return conn.execute(
                text('SELECT id, user_id FROM notifications WHERE created_at >= :started'),
                {'started': stamp(started)},
            ).all()

    for notification_id, user_id in await asyncio.to_thread(created):
        await realtime.broadcast(
            {'type': 'notification.created', 'id': notification_id},
            user_id=user_id,
            simulation=simulation,
        )


def issue_event_type(method: str, path: str) -> str:
    if path.endswith('/comments') and method == 'POST':
        return 'comment.created'
    if path.endswith('/move'):
        return 'issue.moved'
    if path.startswith('/api/issues/') and method == 'DELETE':
        return 'issue.deleted'
    if path.endswith('/issues') and method == 'POST':
        return 'issue.created'
    return 'issue.updated'


def is_project_path(path: str) -> bool:
    """프로젝트 목록·정보 자체가 바뀌는 주소(/api/projects, /api/projects/KEY)."""
    return path == '/api/projects' or (
        path.startswith('/api/projects/') and len(path.strip('/').split('/')) == 3
    )


async def broadcast_change(
    realtime, actor, method: str, path: str, project, target, simulation
) -> None:
    def send(message, **scope):
        return realtime.broadcast(message, simulation=simulation, **scope)

    if path.startswith('/api/me/'):
        if actor:
            await send({'type': 'settings.changed'}, user_id=actor['id'])
    elif path.startswith('/api/notifications/'):
        if actor:
            await send({'type': 'notification.created'}, user_id=actor['id'])
    elif path.startswith('/api/events'):
        await send({'type': 'event.changed'})
    else:
        if project or target:
            event = issue_event_type(method, path)
            await send({'type': event, 'id': target}, project=project, issue_id=target)
            # 내 업무·캘린더처럼 여러 프로젝트를 모아 보는 화면
            await send({'type': 'aggregate.changed'})
        else:
            await send({'type': 'project.changed'})
        if is_project_path(path):
            await send({'type': 'project.changed'})


def reject_request(request: Request, registry):
    """보안 규칙에 어긋나면 거절 응답, 아니면 None."""
    ip = request.client.host if request.client else ''
    path = request.url.path
    if path.startswith('/api/') and path not in OPEN_PATHS and not registry.lookup(ip):
        return JSONResponse({'detail': '등록되지 않은 PC입니다.', 'ip': ip}, status_code=403)
    if request.method in WRITE_METHODS:
        origin = request.headers.get('origin')
        parsed = urlsplit(origin or '')
        if (
            not origin
            or parsed.scheme != request.url.scheme
            or parsed.netloc != request.headers.get('host')
        ):
            return JSONResponse({'detail': '허용되지 않은 요청 출처입니다.'}, status_code=403)
        if request.headers.get('content-type', '').split(';')[0].strip() != 'application/json':
            return JSONResponse({'detail': 'JSON 요청만 허용합니다.'}, status_code=415)
    return None


def install_middleware(app: FastAPI, engine, registry, realtime, simulation) -> None:
    @app.middleware('http')
    async def security_and_realtime(request: Request, call_next):
        rejected = reject_request(request, registry)
        if rejected:
            return rejected

        # 시뮬레이션 모드면 이 요청은 연습용 DB를 쓴다(deps.engine)
        in_simulation = is_request_in_simulation(request)
        request.state.simulation = in_simulation
        path = request.url.path
        writing = request.method in WRITE_METHODS and path.startswith('/api/')
        # 시뮬레이션 들어가기·나가기 자체는 다른 화면에 알릴 변경이 아니다
        if not writing or path.startswith('/api/simulation/'):
            return await call_next(request)

        # 지우기 전에 대상을 찾아 둔다(삭제 뒤에는 어느 프로젝트였는지 알 수 없다)
        target_engine = simulation.ensure() if in_simulation else engine
        started = utc_now()
        project, target = await asyncio.to_thread(change_scope, target_engine, path)
        response = await call_next(request)
        if response.status_code < 400:
            if in_simulation:
                actor = simulation.actor()
            else:
                actor = registry.lookup(request.client.host if request.client else '')
            await broadcast_change(
                realtime, actor, request.method, path, project, target, in_simulation
            )
            await notify_since(target_engine, realtime, started, in_simulation)
        return response
