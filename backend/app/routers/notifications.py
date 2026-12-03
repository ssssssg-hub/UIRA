"""내 알림 목록과 읽음 처리."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text

from app.deps import current_user_id, engine, read_connection, rows

router = APIRouter(prefix='/api')


class ReadNotifications(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=1000)
    all: bool = False


@router.get('/notifications')
def list_notifications(request: Request):
    user_id = current_user_id(request)
    with read_connection(request) as conn:
        unread = conn.execute(
            text('SELECT COUNT(*) FROM notifications WHERE user_id = :user AND is_read = 0'),
            {'user': user_id},
        ).scalar_one()
        # 읽지 않은 알림은 모두 보이도록 개수에 맞춰 늘린다(기본 200개, 최대 1000개).
        limit = min(1000, max(200, unread + 50))
        items = rows(
            conn.execute(
                text(
                    """
                    SELECT n.id, n.type, n.issue_id, n.event_id, n.is_read, n.created_at,
                           i.title AS issue_title, i.number, p.key AS project_key,
                           e.title AS event_title, actor.display_name AS actor_name
                    FROM notifications n
                    LEFT JOIN issues i ON i.id = n.issue_id
                    LEFT JOIN projects p ON p.id = i.project_id
                    LEFT JOIN events e ON e.id = n.event_id
                    LEFT JOIN users actor ON actor.id = n.actor_id
                    WHERE n.user_id = :user
                    ORDER BY n.created_at DESC, n.id DESC
                    LIMIT :limit
                    """
                ),
                {'user': user_id, 'limit': limit},
            )
        )
        return {'items': items, 'unread': unread}


@router.post('/notifications/read')
def mark_read(data: ReadNotifications, request: Request):
    user_id = current_user_id(request)
    with engine(request).begin() as conn:
        if data.all:
            conn.execute(
                text('UPDATE notifications SET is_read = 1 WHERE user_id = :user'),
                {'user': user_id},
            )
        elif data.ids:
            conn.execute(
                text(
                    'UPDATE notifications SET is_read = 1 WHERE user_id = :user AND id IN :ids'
                ).bindparams(bindparam('ids', expanding=True)),
                {'user': user_id, 'ids': data.ids},
            )
    return {'ok': True}
