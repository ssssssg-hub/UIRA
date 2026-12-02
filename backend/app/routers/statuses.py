"""보드 열(상태): 목록·추가·이름 바꾸기·순서 바꾸기·삭제."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import (
    RANK_SQL,
    RANK_STEP,
    READ_ONLY_PROJECT,
    get_project,
    last_rank,
    read_connection,
    rows,
    write_connection,
)
from app.timeutil import utc_now

router = APIRouter(prefix='/api')


class StatusCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(pattern=r'^(todo|in_progress|done)$')


class StatusPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    # 보드에서 열 위치를 한 칸 옮긴다
    move: str | None = Field(default=None, pattern=r'^(left|right)$')


def status_with_project(conn, status_id: int):
    """상태와 그 프로젝트의 보관 여부. 없거나 보관된 프로젝트면 거절한다."""
    row = (
        conn.execute(
            text(
                """
                    SELECT s.*, p.archived
                    FROM statuses s
                    JOIN projects p ON p.id = s.project_id
                    WHERE s.id = :id
                """
            ),
            {'id': status_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '상태를 찾을 수 없습니다.')
    if row['archived']:
        raise HTTPException(409, READ_ONLY_PROJECT)
    return row


@router.get('/projects/{key}/statuses')
def list_statuses(key: str, request: Request):
    with read_connection(request) as conn:
        project = get_project(conn, key)
        return rows(
            conn.execute(
                text(
                    """
                        SELECT id, name, category, position
                        FROM statuses
                        WHERE project_id = :id
                        ORDER BY position
                    """
                ),
                {'id': project['id']},
            )
        )


@router.post('/projects/{key}/statuses', status_code=201)
def create_status(key: str, data: StatusCreate, request: Request):
    if not data.name.strip():
        raise HTTPException(422, '상태 이름을 입력하세요.')
    with write_connection(request) as conn:
        project = get_project(conn, key)
        if project['archived']:
            raise HTTPException(409, READ_ONLY_PROJECT)
        position = conn.execute(
            text('SELECT COALESCE(MAX(position), -1) + 1 FROM statuses WHERE project_id = :id'),
            {'id': project['id']},
        ).scalar_one()
        result = conn.execute(
            text(
                """
                INSERT INTO statuses (project_id, name, category, position)
                VALUES (:id, :name, :category, :position)
                """
            ),
            {
                'id': project['id'],
                'name': data.name.strip(),
                'category': data.category,
                'position': position,
            },
        )
        conn.commit()
        return {'id': result.lastrowid}


@router.patch('/statuses/{status_id}')
def update_status(status_id: int, data: StatusPatch, request: Request):
    if data.name is None and data.move is None:
        raise HTTPException(422, '변경할 내용을 확인하세요.')
    if data.name is not None and not data.name.strip():
        raise HTTPException(422, '상태 이름을 입력하세요.')
    with write_connection(request) as conn:
        row = status_with_project(conn, status_id)
        if data.name is not None:
            conn.execute(
                text('UPDATE statuses SET name = :name WHERE id = :id'),
                {'name': data.name.strip(), 'id': status_id},
            )
        if data.move is not None:
            # 순서를 0부터 다시 매긴 뒤 옆 열과 자리를 바꾼다(맨 끝에서는 그대로)
            order = list(
                conn.execute(
                    text('SELECT id FROM statuses WHERE project_id = :pid ORDER BY position, id'),
                    {'pid': row['project_id']},
                ).scalars()
            )
            at = order.index(status_id)
            to = at - 1 if data.move == 'left' else at + 1
            if 0 <= to < len(order):
                order[at], order[to] = order[to], order[at]
            for position, other_id in enumerate(order):
                conn.execute(
                    text('UPDATE statuses SET position = :pos WHERE id = :id'),
                    {'pos': position, 'id': other_id},
                )
        conn.commit()
    return {'id': status_id}


@router.delete('/statuses/{status_id}')
def delete_status(status_id: int, target_id: int, request: Request):
    """열을 지우고 그 열의 이슈를 다른 열(target_id)로 옮긴다."""
    with write_connection(request) as conn:
        row = status_with_project(conn, status_id)
        target = (
            conn.execute(
                text('SELECT * FROM statuses WHERE id = :id AND project_id = :pid'),
                {'id': target_id, 'pid': row['project_id']},
            )
            .mappings()
            .first()
        )
        if not target or target_id == status_id:
            raise HTTPException(422, '같은 프로젝트의 다른 상태를 선택하세요.')
        done_columns = conn.execute(
            text("SELECT COUNT(*) FROM statuses WHERE project_id = :pid AND category = 'done'"),
            {'pid': row['project_id']},
        ).scalar_one()
        if row['category'] == 'done' and done_columns <= 1:
            raise HTTPException(409, '완료 상태는 하나 이상 남아야 합니다.')

        # 옮겨 가는 이슈는 원래 순서를 지키며 대상 열의 맨 뒤에 붙인다(순서값이 겹치지 않게)
        top = last_rank(conn, target_id)
        moving = conn.execute(
            text(f'SELECT id FROM issues WHERE status_id = :source ORDER BY {RANK_SQL}, id'),
            {'source': status_id},
        ).scalars()
        for n, issue_id in enumerate(list(moving), 1):
            conn.execute(
                text('UPDATE issues SET rank = :rank WHERE id = :id'),
                {'rank': str(top + n * RANK_STEP), 'id': issue_id},
            )

        # 완료 열로 가면 이미 완료한 시각은 지키고, 완료가 아닌 열로 가면 지운다
        conn.execute(
            text(
                """
                UPDATE issues
                SET status_id = :target,
                    done_at = CASE WHEN :is_done THEN COALESCE(done_at, :now) ELSE NULL END,
                    updated_at = :now,
                    version = version + 1
                WHERE status_id = :source
                """
            ),
            {
                'target': target_id,
                'is_done': target['category'] == 'done',
                'now': utc_now(),
                'source': status_id,
            },
        )
        conn.execute(text('DELETE FROM statuses WHERE id = :id'), {'id': status_id})
        conn.commit()
    return {'id': status_id}
