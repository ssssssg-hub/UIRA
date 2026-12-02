"""상단 검색과 이슈 번호(예: DEV-12)로 이슈 찾기."""

import re

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text

from app.deps import read_connection, rows

router = APIRouter(prefix='/api')

ISSUE_KEY = re.compile(r'([A-Z][A-Z0-9]{1,9})-([1-9][0-9]{0,17})')


@router.get('/search')
def search(q: str, request: Request):
    q = q.strip()
    if not q or len(q) > 200:
        return {'projects': [], 'issues': []}
    with read_connection(request) as conn:
        projects = rows(
            conn.execute(
                text(
                    """
                    SELECT key, name, archived FROM projects
                    WHERE instr(lower(name), lower(:q)) > 0 OR instr(lower(key), lower(:q)) > 0
                    ORDER BY archived, name
                    LIMIT 30
                    """
                ),
                {'q': q},
            )
        )
        issues = rows(
            conn.execute(
                text(
                    """
                    SELECT i.id, i.number, i.title, i.type, p.key AS project_key, p.name AS project_name
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE i.deleted_at IS NULL
                      AND (instr(lower(i.title), lower(:q)) > 0
                           OR instr(lower(COALESCE(i.description, '')), lower(:q)) > 0
                           OR instr(lower(p.key || '-' || i.number), lower(:q)) > 0
                           OR EXISTS (SELECT 1 FROM comments c
                                      WHERE c.issue_id = i.id AND instr(lower(c.body), lower(:q)) > 0))
                    ORDER BY i.updated_at DESC, i.id DESC
                    LIMIT 50
                    """
                ),
                {'q': q},
            )
        )
    return {'projects': projects, 'issues': issues}


@router.get('/issue-key/{issue_key}')
def issue_by_key(issue_key: str, request: Request):
    match = ISSUE_KEY.fullmatch(issue_key)
    if not match:
        raise HTTPException(404, '이슈를 찾을 수 없습니다.')
    with read_connection(request) as conn:
        row = (
            conn.execute(
                text(
                    """
                    SELECT i.id, p.key AS project_key
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE p.key = :key AND i.number = :number AND i.deleted_at IS NULL
                    """
                ),
                {'key': match.group(1), 'number': int(match.group(2))},
            )
            .mappings()
            .first()
        )
    if not row:
        raise HTTPException(404, '이슈를 찾을 수 없습니다.')
    return dict(row)
