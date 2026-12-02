"""내 업무: 나에게 할당된 완료 전 이슈. 정렬은 개인 설정을 따른다."""

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.deps import current_user_id, read_connection, rows
from app.services.user_settings import get_settings

router = APIRouter(prefix='/api/me')

ORDERINGS = {
    'due_date': 'i.due_date IS NULL, i.due_date, i.updated_at DESC, i.id DESC',
    'priority': """
        CASE i.priority
            WHEN 'highest' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4
        END,
        i.due_date IS NULL, i.due_date, i.id DESC
    """,
    'updated': 'i.updated_at DESC, i.id DESC',
}


@router.get('/issues')
def my_issues(request: Request):
    user_id = current_user_id(request)
    with read_connection(request) as conn:
        ordering = ORDERINGS[get_settings(conn, user_id)['my_work_sort']]
        return rows(
            conn.execute(
                text(
                    f"""
                    SELECT i.id, i.number, i.title, i.type, i.priority,
                           i.due_date, i.start_date, i.updated_at,
                           p.key AS project_key, p.name AS project_name,
                           s.name AS status_name, s.category AS status_category
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    JOIN statuses s ON s.id = i.status_id
                    WHERE i.assignee_id = :user AND i.deleted_at IS NULL
                      AND p.archived = 0 AND s.category != 'done'
                    ORDER BY {ordering}
                    """
                ),
                {'user': user_id},
            )
        )
