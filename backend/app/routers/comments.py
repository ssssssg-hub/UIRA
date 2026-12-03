"""이슈 댓글: 목록·작성(임시 첨부 함께 등록)·수정·삭제."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import (
    current_user,
    current_user_id,
    read_connection,
    require_issue,
    rows,
    write_connection,
)
from app.services.activity import record_activity
from app.services.issue_notifications import mentioned_users, notify_issue, subscribers, watch
from app.timeutil import utc_now

router = APIRouter(prefix='/api')


class CommentCreate(BaseModel):
    body: str = Field(default='', max_length=50000)
    # 댓글을 쓰는 동안 미리 올린 첨부(임시 첨부)를 묶는 값
    draft_token: str | None = Field(default=None, pattern=r'^[0-9a-f]{32}$')
    attachment_ids: list[int] = Field(default_factory=list, max_length=100)


class CommentEdit(BaseModel):
    old_body: str  # 내가 본 내용. 서버 내용과 다르면 충돌
    body: str = Field(min_length=1, max_length=50000)


def comment_row(conn, comment_id: int):
    row = (
        conn.execute(text('SELECT issue_id, body FROM comments WHERE id = :id'), {'id': comment_id})
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '댓글을 찾을 수 없습니다.')
    require_issue(conn, row['issue_id'], write=True)
    return row


@router.get('/issues/{issue_id}/comments')
def list_comments(issue_id: int, request: Request):
    with read_connection(request) as conn:
        require_issue(conn, issue_id)
        return rows(
            conn.execute(
                text(
                    """
                    SELECT c.id, c.body, c.created_at, c.updated_at, c.author_id, u.display_name AS author
                    FROM comments c
                    JOIN users u ON u.id = c.author_id
                    WHERE c.issue_id = :id
                    ORDER BY c.created_at, c.id
                    """
                ),
                {'id': issue_id},
            )
        )


@router.post('/issues/{issue_id}/comments', status_code=201)
def add_comment(issue_id: int, data: CommentCreate, request: Request):
    if not data.body.strip() and not data.attachment_ids:
        raise HTTPException(422, '댓글이나 첨부파일을 입력하세요.')
    with write_connection(request) as conn:
        require_issue(conn, issue_id, write=True)
        user = current_user(request)
        if len(set(data.attachment_ids)) != len(data.attachment_ids) or (
            data.attachment_ids and not data.draft_token
        ):
            raise HTTPException(422, '임시 첨부를 확인하세요.')
        drafts = []
        if data.draft_token:
            drafts = (
                conn.execute(
                    text(
                        """
                        SELECT id, filename FROM attachments
                        WHERE issue_id = :issue AND uploader_id = :user AND draft_token = :token
                        ORDER BY id
                        """
                    ),
                    {'issue': issue_id, 'user': user['id'], 'token': data.draft_token},
                )
                .mappings()
                .all()
            )
            # 다른 탭에서 임시 첨부를 지웠거나 더했으면 다시 확인하게 한다
            if {draft['id'] for draft in drafts} != set(data.attachment_ids):
                raise HTTPException(409, '임시 첨부가 변경되었습니다. 다시 확인하세요.')

        now = utc_now()
        result = conn.execute(
            text(
                """
                INSERT INTO comments (issue_id, author_id, body, created_at, updated_at)
                VALUES (:issue, :author, :body, :now, :now)
                """
            ),
            {'issue': issue_id, 'author': user['id'], 'body': data.body, 'now': now},
        )
        comment_id = result.lastrowid
        for draft in drafts:
            conn.execute(
                text(
                    """
                        UPDATE attachments
                        SET comment_id = :comment, draft_token = NULL
                        WHERE id = :id
                    """
                ),
                {'comment': comment_id, 'id': draft['id']},
            )
            record_activity(conn, issue_id, user['id'], 'attachment_added', None, draft['filename'])

        project_id = conn.execute(
            text('SELECT project_id FROM issues WHERE id = :id'), {'id': issue_id}
        ).scalar_one()
        watch(conn, issue_id, user['id'])
        notify_issue(
            conn, issue_id, project_id, user['id'], subscribers(conn, issue_id), 'commented'
        )
        notify_issue(
            conn, issue_id, project_id, user['id'], mentioned_users(conn, data.body), 'mentioned'
        )
        record_activity(conn, issue_id, user['id'], 'comment_added', None, data.body)
        conn.commit()
        return {'id': comment_id}


@router.patch('/comments/{comment_id}')
def edit_comment(comment_id: int, data: CommentEdit, request: Request):
    if not data.body.strip():
        raise HTTPException(422, '댓글 내용을 입력하세요.')
    with write_connection(request) as conn:
        row = comment_row(conn, comment_id)
        if row['body'] != data.old_body:
            raise HTTPException(
                409,
                detail={'message': '다른 사용자가 댓글을 수정했습니다.', 'current': row['body']},
            )
        conn.execute(
            text('UPDATE comments SET body = :body, updated_at = :now WHERE id = :id'),
            {'body': data.body, 'now': utc_now(), 'id': comment_id},
        )
        record_activity(
            conn,
            row['issue_id'],
            current_user_id(request),
            'comment_edited',
            row['body'],
            data.body,
        )
        conn.commit()
    return {'id': comment_id}


@router.delete('/comments/{comment_id}')
def delete_comment(comment_id: int, request: Request):
    with write_connection(request) as conn:
        row = comment_row(conn, comment_id)
        record_activity(
            conn, row['issue_id'], current_user_id(request), 'comment_removed', row['body'], None
        )
        conn.execute(text('DELETE FROM comments WHERE id = :id'), {'id': comment_id})
        conn.commit()
    return {'id': comment_id}
