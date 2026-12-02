"""라우터가 함께 쓰는 요청·DB 도우미.

쓰기 요청은 `write_connection`으로 `BEGIN IMMEDIATE` 트랜잭션을 연다. 커밋은 각 라우터가 직접 한다.
예외가 나면 커밋 없이 연결이 닫혀 자동으로 되돌려진다.
"""

from contextlib import contextmanager

from fastapi import HTTPException, Request
from sqlalchemy import text

# 보드 순서값. 순서값이 없는 이슈는 번호 순서를 따른다.
RANK_STEP = 1_000_000
RANK_SQL = 'CAST(COALESCE(rank, number * 1000000) AS INTEGER)'

READ_ONLY_PROJECT = '보관된 프로젝트는 읽기 전용입니다.'


# ── 요청 ──


def in_simulation(request: Request) -> bool:
    """시뮬레이션 모드 요청인지(미들웨어가 쿠키를 보고 정한다)."""
    return getattr(request.state, 'simulation', False)


def engine(request: Request):
    if in_simulation(request):
        return request.app.state.simulation.ensure()
    return request.app.state.engine


def uploads_dir(request: Request):
    if in_simulation(request):
        return request.app.state.simulation.uploads
    return request.app.state.config.uploads


def current_user(request: Request) -> dict | None:
    """요청한 PC의 팀원. 보안 미들웨어가 /api 요청에 대해 등록 여부를 이미 확인했다.
    시뮬레이션 안에서는 예시 팀원으로 행동한다."""
    if in_simulation(request):
        return request.app.state.simulation.actor()
    host = request.client.host if request.client else ''
    return request.app.state.registry.lookup(host)


def current_user_id(request: Request) -> int:
    return current_user(request)['id']


@contextmanager
def read_connection(request: Request):
    with engine(request).connect() as conn:
        yield conn


@contextmanager
def write_connection(request: Request):
    """다른 쓰기와 겹치지 않게 처음부터 쓰기 잠금을 잡는다. 커밋은 호출한 쪽에서 한다."""
    with engine(request).connect() as conn:
        conn.exec_driver_sql('BEGIN IMMEDIATE')
        yield conn


# ── 조회 + 검사 ──


def get_project(conn, key: str):
    row = (
        conn.execute(text('SELECT * FROM projects WHERE key = :key'), {'key': key})
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '프로젝트를 찾을 수 없습니다.')
    return row


def require_issue(conn, issue_id: int, write: bool = False) -> None:
    """휴지통에 없는 이슈인지 확인한다. 쓰기라면 보관된 프로젝트도 막는다."""
    row = (
        conn.execute(
            text(
                """
                SELECT i.deleted_at, p.archived
                FROM issues i
                JOIN projects p ON p.id = i.project_id
                WHERE i.id = :id
                """
            ),
            {'id': issue_id},
        )
        .mappings()
        .first()
    )
    if not row or row['deleted_at']:
        raise HTTPException(404, '이슈를 찾을 수 없습니다.')
    if write and row['archived']:
        raise HTTPException(409, READ_ONLY_PROJECT)


def is_active_user(conn, user_id) -> bool:
    found = conn.execute(
        text('SELECT 1 FROM users WHERE id = :id AND is_active = 1'), {'id': user_id}
    ).first()
    return found is not None


def last_rank(conn, status_id: int, exclude_id: int | None = None) -> int:
    """열에서 가장 뒤에 있는 카드의 순서값. 비어 있으면 0."""
    value = conn.execute(
        text(
            f"""
            SELECT MAX({RANK_SQL}) FROM issues
            WHERE status_id = :status AND deleted_at IS NULL AND (:exclude IS NULL OR id != :exclude)
            """
        ),
        {'status': status_id, 'exclude': exclude_id},
    ).scalar()
    return value or 0


def rows(result) -> list[dict]:
    """SQLAlchemy 결과를 JSON으로 내보낼 dict 목록으로 바꾼다."""
    return [dict(row) for row in result.mappings()]
