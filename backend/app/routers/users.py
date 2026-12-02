"""팀원 목록. 팀원은 users.toml로 관리하고 여기서는 읽기만 한다."""

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.deps import read_connection, rows

router = APIRouter(prefix='/api')


@router.get('/users')
def list_users(request: Request):
    with read_connection(request) as conn:
        return rows(
            conn.execute(
                text(
                    """
                        SELECT id, username, display_name, is_active
                        FROM users
                        ORDER BY is_active DESC, display_name
                    """
                )
            )
        )
