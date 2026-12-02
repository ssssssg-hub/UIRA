"""프로젝트 라벨 관리와 이슈에 붙은 라벨."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text

from app.deps import (
    READ_ONLY_PROJECT,
    current_user_id,
    get_project,
    read_connection,
    rows,
    write_connection,
)
from app.services.activity import record_activity

router = APIRouter(prefix='/api')


class LabelInput(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    color: str = Field(default='blue', pattern=r'^(blue|green|gray)$')


class LabelSelection(BaseModel):
    old: list[int]  # 내가 본 라벨. 서버 값과 다르면 충돌
    new: list[int]


def label_with_project(conn, label_id: int):
    row = (
        conn.execute(
            text(
                """
                    SELECT l.project_id, p.archived
                    FROM labels l
                    JOIN projects p ON p.id = l.project_id
                    WHERE l.id = :id
                """
            ),
            {'id': label_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '라벨을 찾을 수 없습니다.')
    if row['archived']:
        raise HTTPException(409, READ_ONLY_PROJECT)
    return row


def name_taken(conn, project_id: int, name: str, except_id: int | None = None) -> bool:
    found = conn.execute(
        text(
            """
                SELECT 1
                FROM labels
                WHERE project_id = :pid AND name = :name AND (:except IS NULL OR id != :except)
            """
        ),
        {'pid': project_id, 'name': name, 'except': except_id},
    ).first()
    return found is not None


def issue_label_ids(conn, issue_id: int) -> list[int]:
    return list(
        conn.execute(
            text('SELECT label_id FROM issue_labels WHERE issue_id = :id ORDER BY label_id'),
            {'id': issue_id},
        ).scalars()
    )


@router.get('/projects/{key}/labels')
def list_labels(key: str, request: Request):
    with read_connection(request) as conn:
        project = get_project(conn, key)
        return rows(
            conn.execute(
                text('SELECT id, name, color FROM labels WHERE project_id = :id ORDER BY name'),
                {'id': project['id']},
            )
        )


@router.post('/projects/{key}/labels', status_code=201)
def add_label(key: str, data: LabelInput, request: Request):
    name = data.name.strip()
    if not name:
        raise HTTPException(422, '라벨 이름을 입력하세요.')
    with write_connection(request) as conn:
        project = get_project(conn, key)
        if project['archived']:
            raise HTTPException(409, READ_ONLY_PROJECT)
        if name_taken(conn, project['id'], name):
            raise HTTPException(409, '같은 이름의 라벨이 있습니다.')
        result = conn.execute(
            text('INSERT INTO labels (project_id, name, color) VALUES (:id, :name, :color)'),
            {'id': project['id'], 'name': name, 'color': data.color},
        )
        conn.commit()
    return {'id': result.lastrowid}


@router.patch('/labels/{label_id}')
def update_label(label_id: int, data: LabelInput, request: Request):
    name = data.name.strip()
    if not name:
        raise HTTPException(422, '라벨 이름을 입력하세요.')
    with write_connection(request) as conn:
        row = label_with_project(conn, label_id)
        if name_taken(conn, row['project_id'], name, except_id=label_id):
            raise HTTPException(409, '같은 이름의 라벨이 있습니다.')
        conn.execute(
            text('UPDATE labels SET name = :name, color = :color WHERE id = :id'),
            {'name': name, 'color': data.color, 'id': label_id},
        )
        conn.commit()
    return {'id': label_id}


@router.delete('/labels/{label_id}')
def delete_label(label_id: int, request: Request):
    with write_connection(request) as conn:
        label_with_project(conn, label_id)
        conn.execute(text('DELETE FROM issue_labels WHERE label_id = :id'), {'id': label_id})
        conn.execute(text('DELETE FROM labels WHERE id = :id'), {'id': label_id})
        conn.commit()
    return {'id': label_id}


@router.get('/issues/{issue_id}/labels')
def list_issue_labels(issue_id: int, request: Request):
    with read_connection(request) as conn:
        found = conn.execute(
            text('SELECT 1 FROM issues WHERE id = :id AND deleted_at IS NULL'), {'id': issue_id}
        ).first()
        if not found:
            raise HTTPException(404, '이슈를 찾을 수 없습니다.')
        return issue_label_ids(conn, issue_id)


@router.put('/issues/{issue_id}/labels')
def set_issue_labels(issue_id: int, data: LabelSelection, request: Request):
    if len(data.new) != len(set(data.new)) or len(data.old) != len(set(data.old)):
        raise HTTPException(422, '중복 라벨입니다.')
    with write_connection(request) as conn:
        issue = (
            conn.execute(
                text(
                    """
                    SELECT i.project_id, i.deleted_at, p.archived
                    FROM issues i JOIN projects p ON p.id = i.project_id
                    WHERE i.id = :id
                    """
                ),
                {'id': issue_id},
            )
            .mappings()
            .first()
        )
        if not issue or issue['deleted_at']:
            raise HTTPException(404, '이슈를 찾을 수 없습니다.')
        if issue['archived']:
            raise HTTPException(409, READ_ONLY_PROJECT)
        current = issue_label_ids(conn, issue_id)
        if sorted(data.old) != current:
            raise HTTPException(
                409, detail={'message': '라벨이 변경되었습니다.', 'current': current}
            )
        if data.new:
            available = conn.execute(
                text('SELECT id FROM labels WHERE project_id = :pid AND id IN :ids').bindparams(
                    bindparam('ids', expanding=True)
                ),
                {'pid': issue['project_id'], 'ids': data.new},
            ).scalars()
            if set(available) != set(data.new):
                raise HTTPException(422, '해당 프로젝트의 라벨을 선택하세요.')

        conn.execute(text('DELETE FROM issue_labels WHERE issue_id = :id'), {'id': issue_id})
        for label_id in data.new:
            conn.execute(
                text('INSERT INTO issue_labels (issue_id, label_id) VALUES (:issue, :label)'),
                {'issue': issue_id, 'label': label_id},
            )
        new = sorted(data.new)
        if new != current:
            conn.execute(
                text('UPDATE issues SET version = version + 1 WHERE id = :id'), {'id': issue_id}
            )
            record_activity(
                conn,
                issue_id,
                current_user_id(request),
                'labels',
                ','.join(map(str, current)),
                ','.join(map(str, new)),
            )
        conn.commit()
    return {'labels': new}
