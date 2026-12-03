"""이슈 삭제(휴지통으로)·휴지통 목록·복구·비우기.

함께 지운 이슈는 같은 delete_group으로 묶여 한 번에 복구된다.
"""

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import text

from app.deps import (
    RANK_SQL,
    RANK_STEP,
    READ_ONLY_PROJECT,
    current_user_id,
    engine,
    read_connection,
    rows,
    uploads_dir,
    write_connection,
)
from app.services.activity import record_activity
from app.services.trash import in_ids, purge_trash
from app.timeutil import utc_now

router = APIRouter(prefix='/api')


class DeleteRequest(BaseModel):
    # 하위 이슈가 있으면 함께 지울지(true) 상위만 떼어 남길지(false) 골라야 한다
    include_children: bool | None = None


def issue_with_project(conn, issue_id: int):
    return (
        conn.execute(
            text(
                """
                    SELECT i.*, p.archived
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


@router.delete('/issues/{issue_id}')
def delete_issue(issue_id: int, data: DeleteRequest, request: Request):
    with write_connection(request) as conn:
        issue = issue_with_project(conn, issue_id)
        if not issue or issue['deleted_at']:
            raise HTTPException(404, '이슈를 찾을 수 없습니다.')
        if issue['archived']:
            raise HTTPException(409, READ_ONLY_PROJECT)
        descendants = (
            conn.execute(
                text(
                    """
                    WITH RECURSIVE descendants(id) AS (
                        SELECT id FROM issues WHERE parent_id = :id AND deleted_at IS NULL
                        UNION ALL
                        SELECT i.id FROM issues i JOIN descendants d ON i.parent_id = d.id WHERE i.deleted_at IS NULL
                    )
                    SELECT id FROM descendants
                    """
                ),
                {'id': issue_id},
            )
            .scalars()
            .all()
        )
        if descendants and data.include_children is None:
            raise HTTPException(422, '하위 이슈를 함께 삭제할지 선택하세요.')

        actor = current_user_id(request)
        if descendants and not data.include_children:
            # 바로 아래 하위 이슈를 떼어 남긴다. 하위 작업은 상위가 없으면 안 되므로 작업으로 바꾼다.
            children = (
                conn.execute(
                    text(
                        'SELECT id, type FROM issues WHERE parent_id = :id AND deleted_at IS NULL'
                    ),
                    {'id': issue_id},
                )
                .mappings()
                .all()
            )
            conn.execute(
                text(
                    """
                    UPDATE issues
                    SET parent_id = NULL,
                        type = CASE WHEN type = 'subtask' THEN 'task' ELSE type END,
                        updated_at = :now,
                        version = version + 1
                    WHERE parent_id = :id AND deleted_at IS NULL
                    """
                ),
                {'id': issue_id, 'now': utc_now()},
            )
            for child in children:
                record_activity(conn, child['id'], actor, 'parent_id', issue_id, None)
                if child['type'] == 'subtask':
                    record_activity(conn, child['id'], actor, 'type', 'subtask', 'task')

        ids = [issue_id] + (descendants if data.include_children else [])
        conn.execute(
            in_ids(
                """
                    UPDATE issues
                    SET deleted_at = :now, delete_group = :group_id, version = version + 1
                    WHERE id IN :ids
                """
            ),
            {'ids': ids, 'group_id': uuid4().hex, 'now': utc_now()},
        )
        for deleted_id in ids:
            record_activity(conn, deleted_id, actor, 'deleted', None, None)
        conn.commit()
    return {'id': issue_id, 'deleted_count': len(ids)}


@router.get('/trash')
def list_trash(request: Request):
    with read_connection(request) as conn:
        return rows(
            conn.execute(
                text(
                    """
                    SELECT i.id, i.number, i.title, i.deleted_at, i.delete_group, i.parent_id,
                           p.key AS project_key, p.archived
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE i.deleted_at IS NOT NULL
                    ORDER BY i.deleted_at DESC, i.id
                    """
                )
            )
        )


@router.post('/issues/{issue_id}/restore')
def restore_issue(issue_id: int, request: Request):
    with write_connection(request) as conn:
        issue = issue_with_project(conn, issue_id)
        if not issue or not issue['deleted_at']:
            raise HTTPException(404, '휴지통에서 이슈를 찾을 수 없습니다.')
        if issue['archived']:
            raise HTTPException(409, READ_ONLY_PROJECT)
        group = issue['delete_group']
        if group:
            restoring = (
                conn.execute(
                    text(
                        """
                            SELECT id, parent_id
                            FROM issues
                            WHERE delete_group = :group AND deleted_at IS NOT NULL
                        """
                    ),
                    {'group': group},
                )
                .mappings()
                .all()
            )
        else:
            restoring = [issue]
        ids = [row['id'] for row in restoring]
        for row in restoring:
            if row['parent_id'] is not None and row['parent_id'] not in ids:
                parent = conn.execute(
                    text('SELECT deleted_at FROM issues WHERE id = :id'), {'id': row['parent_id']}
                ).first()
                if parent and parent[0] is not None:
                    raise HTTPException(409, '상위 이슈를 먼저 복구하세요.')

        conn.execute(
            in_ids(
                """
                    UPDATE issues
                    SET deleted_at = NULL, delete_group = NULL, version = version + 1
                    WHERE id IN :ids
                """
            ),
            {'ids': ids},
        )
        # 복구한 이슈는 원래 순서를 지키며 각 열의 맨 뒤에 붙인다(순서값이 겹치지 않게)
        restored = (
            conn.execute(
                in_ids(
                    f'SELECT id, status_id FROM issues WHERE id IN :ids ORDER BY {RANK_SQL}, id'
                ),
                {'ids': ids},
            )
            .mappings()
            .all()
        )
        for status_id in {row['status_id'] for row in restored}:
            top = (
                conn.execute(
                    in_ids(
                        f"""
                        SELECT MAX({RANK_SQL}) FROM issues
                        WHERE status_id = :status AND deleted_at IS NULL AND id NOT IN :ids
                        """
                    ),
                    {'status': status_id, 'ids': ids},
                ).scalar()
                or 0
            )
            in_column = [row for row in restored if row['status_id'] == status_id]
            for n, row in enumerate(in_column, 1):
                conn.execute(
                    text('UPDATE issues SET rank = :rank WHERE id = :id'),
                    {'rank': str(top + n * RANK_STEP), 'id': row['id']},
                )

        actor = current_user_id(request)
        for restored_id in ids:
            record_activity(conn, restored_id, actor, 'restored', None, None)
        conn.commit()
    return {'id': issue_id, 'restored_count': len(ids)}


@router.delete('/trash')
def empty_trash(request: Request):
    if not request.client or request.client.host != '127.0.0.1':
        raise HTTPException(403, '서버 PC에서만 휴지통을 비울 수 있습니다.')
    deleted = purge_trash(engine(request), uploads_dir(request), lock=request.app.state.file_lock)
    return {'deleted_count': deleted}
