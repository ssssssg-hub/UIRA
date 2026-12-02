import asyncio
import logging
from urllib.parse import urlsplit

import anyio
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import text

log = logging.getLogger('tracker')


from app.simulation import is_request_in_simulation


class RealtimeManager:
    """WebSocket 연결 관리. 연결마다 보고 있는 프로젝트·이슈와 편집 중인 이슈를 기억해
    필요한 화면에만 변경을 알린다. 시뮬레이션 화면과 실제 화면은 서로 알림을 주고받지 않는다."""

    def __init__(self, registry, engine, version, simulation=None):
        self.registry = registry
        self.engine = engine
        self.version = version
        self.simulation = simulation
        self.connections = {}

    async def send(self, ws, message):
        state = self.connections.get(ws)
        if not state:
            return
        try:
            async with state['lock']:
                await asyncio.wait_for(ws.send_json(message), timeout=3)
        except (RuntimeError, OSError, WebSocketDisconnect, asyncio.TimeoutError):
            # The receive loop performs the final disconnect and presence cleanup.
            try:
                await ws.close()
            except (RuntimeError, OSError):
                pass

    async def broadcast(self, message, user_id=None, project=None, issue_id=None, simulation=False):
        def matches(state):
            if state['simulation'] != simulation:
                return False
            if user_id is not None and state['user']['id'] != user_id:
                return False
            if project is not None or issue_id is not None:
                return (project is not None and state['project'] == project) or (
                    issue_id is not None and state['viewed'] == issue_id
                )
            return True

        await asyncio.gather(
            *(
                self.send(ws, message)
                for ws, state in list(self.connections.items())
                if matches(state)
            )
        )

    async def presence(self, issue_id, simulation=False):
        if not issue_id:
            return
        users = {
            state['user']['id']: state['user']['name']
            for state in self.connections.values()
            if state['editing'] == issue_id and state['simulation'] == simulation
        }
        await self.broadcast(
            {
                'type': 'issue.editing',
                'id': issue_id,
                'editors': [{'id': uid, 'name': name} for uid, name in users.items()],
            },
            issue_id=issue_id,
            simulation=simulation,
        )

    async def reconcile(self):
        for ws, state in list(self.connections.items()):
            current = self.registry.lookup(state['ip'])
            if not current or current['id'] != state['pc_user']['id']:
                try:
                    await ws.close(code=1008)
                except (RuntimeError, OSError):
                    pass
            else:
                state['pc_user'] = current
                if not state['simulation']:
                    state['user'] = current

    async def serve(self, ws: WebSocket):
        ip = ws.client.host if ws.client else ''
        user = self.registry.lookup(ip)
        origin = urlsplit(ws.headers.get('origin', ''))
        expected = 'https' if ws.url.scheme == 'wss' else 'http'
        if not user or origin.scheme != expected or origin.netloc != ws.headers.get('host'):
            await ws.close(code=1008)
            return
        await ws.accept()
        simulation = is_request_in_simulation(ws)
        self.connections[ws] = {
            'pc_user': user,  # 이 PC에 등록된 팀원(접속 허가 확인용)
            'user': self.simulation.actor() if simulation else user,  # 화면에 보이는 사람
            'simulation': simulation,
            'ip': ip,
            'project': None,
            'viewed': None,
            'editing': None,
            'lock': asyncio.Lock(),
        }
        await self.send(ws, {'type': 'hello', 'version': self.version})
        try:
            while True:
                data = await ws.receive_json()
                if not isinstance(data, dict):
                    continue
                current = self.registry.lookup(ip)
                if not current or current['id'] != user['id']:
                    await ws.close(code=1008)
                    break
                if data.get('type') == 'view.project':
                    key = data.get('key')
                    self.connections[ws]['project'] = (
                        key if isinstance(key, str) and len(key) <= 10 else None
                    )
                elif data.get('type') == 'view.issue':
                    issue_id = data.get('id')
                    self.connections[ws]['viewed'] = (
                        issue_id if type(issue_id) is int and issue_id > 0 else None
                    )
                elif data.get('type') == 'issue.editing':
                    state = self.connections[ws]
                    old = state['editing']
                    new = data.get('id') if data.get('active') is True else None
                    if type(new) is not int or new < 1:
                        new = None
                    if new:
                        engine = self.simulation.ensure() if simulation else self.engine
                        with engine.connect() as conn:
                            found = conn.execute(
                                text('SELECT 1 FROM issues WHERE id=:id AND deleted_at IS NULL'),
                                {'id': new},
                            ).first()
                        if not found:
                            new = None
                    state['editing'] = new
                    if old != new:
                        await self.presence(old, simulation)
                    await self.presence(new, simulation)
                elif data.get('type') == 'issue.presence':
                    issue_id = data.get('id')
                    if type(issue_id) is int and issue_id > 0:
                        await self.presence(issue_id, simulation)
        except (WebSocketDisconnect, RuntimeError, ValueError):
            pass
        finally:
            state = self.connections.pop(ws, None)
            if state:
                with anyio.CancelScope(shield=True):
                    await self.presence(state['editing'], state['simulation'])
