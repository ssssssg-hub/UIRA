"""이슈 체크리스트 항목: 목록·추가·고치기(내용·완료)·삭제."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import current_user_id, read_connection, require_issue, rows, write_connection
from app.services.activity import record_activity
from app.timeutil import utc_now

router = APIRouter(prefix='/api')


class ChecklistCreate(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class ChecklistPatch(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=500)
    is_done: bool | None = None


def checklist_item(conn, item_id: int):
    item = (
        conn.execute(
            text('SELECT issue_id, content, is_done FROM checklist_items WHERE id = :id'),
            {'id': item_id},
        )
        .mappings()
        .first()
    )
    if not item:
        raise HTTPException(404, '항목을 찾을 수 없습니다.')
    require_issue(conn, item['issue_id'], write=True)
    return item


@router.get('/issues/{issue_id}/checklist')
def list_checklist(issue_id: int, request: Request):
    with read_connection(request) as conn:
        require_issue(conn, issue_id)
        return rows(
            conn.execute(
                text(
                    """
                    SELECT id, content, is_done, position FROM checklist_items
                    WHERE issue_id = :id
                    ORDER BY position, id
                    """
                ),
                {'id': issue_id},
            )
        )


@router.post('/issues/{issue_id}/checklist', status_code=201)
def add_checklist_item(issue_id: int, data: ChecklistCreate, request: Request):
    content = data.content.strip()
    if not content:
        raise HTTPException(422, '항목 내용을 입력하세요.')
    with write_connection(request) as conn:
        require_issue(conn, issue_id, write=True)
        position = conn.execute(
            text(
                'SELECT COALESCE(MAX(position), -1) + 1 FROM checklist_items WHERE issue_id = :id'
            ),
            {'id': issue_id},
        ).scalar_one()
        result = conn.execute(
            text(
                """
                INSERT INTO checklist_items (issue_id, content, is_done, position, created_at)
                VALUES (:id, :content, 0, :position, :now)
                """
            ),
            {'id': issue_id, 'content': content, 'position': position, 'now': utc_now()},
        )
        record_activity(conn, issue_id, current_user_id(request), 'checklist_added', None, content)
        conn.commit()
        return {'id': result.lastrowid}


@router.patch('/checklist/{item_id}')
def update_checklist_item(item_id: int, data: ChecklistPatch, request: Request):
    values = data.model_dump(exclude_unset=True)
    has_empty = any(value is None for value in values.values())
    if not values or has_empty or ('content' in values and not values['content'].strip()):
        raise HTTPException(422, '항목 내용을 확인하세요.')
    with write_connection(request) as conn:
        item = checklist_item(conn, item_id)
        assignments = ', '.join(f'{field} = :{field}' for field in values)
        conn.execute(
            text(f'UPDATE checklist_items SET {assignments} WHERE id = :id'),
            {**values, 'id': item_id},
        )
        actor = current_user_id(request)
        for field, value in values.items():
            if item[field] != value:
                record_activity(
                    conn, item['issue_id'], actor, 'checklist_' + field, item[field], value
                )
        conn.commit()
    return {'id': item_id}


@router.delete('/checklist/{item_id}')
def delete_checklist_item(item_id: int, request: Request):
    with write_connection(request) as conn:
        item = checklist_item(conn, item_id)
        record_activity(
            conn,
            item['issue_id'],
            current_user_id(request),
            'checklist_removed',
            item['content'],
            None,
        )
        conn.execute(text('DELETE FROM checklist_items WHERE id = :id'), {'id': item_id})
        conn.commit()
    return {'id': item_id}
