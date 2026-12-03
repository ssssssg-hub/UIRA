"""첨부 파일: 목록·올리기·내려받기, 댓글 작성 중 미리 올리는 임시 첨부.

쓰기 요청은 JSON만 받는 보안 규칙을 지키려고 파일을 base64로 감싸 올린다.
"""

import base64
import binascii
import json
import logging
import re
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.deps import (
    current_user,
    engine,
    read_connection,
    require_issue,
    rows,
    uploads_dir,
    write_connection,
)
from app.services.activity import record_activity
from app.services.file_deletions import enqueue_file_deletion, retry_file_deletions
from app.timeutil import utc_now

router = APIRouter(prefix='/api')
log = logging.getLogger('tracker')

DRAFT_TOKEN = re.compile(r'[0-9a-f]{32}')
TOO_LARGE = '파일 크기 제한을 초과했습니다.'


def base64_length(size: int) -> int:
    return ((size + 2) // 3) * 4


def parse_upload(raw: bytes, limit: int):
    """올린 JSON에서 (파일 이름, 내용, 댓글 id, 임시 첨부 값)을 꺼낸다. 형식이 틀리면 422."""
    try:
        payload = json.loads(raw)
        filename = payload['filename']
        encoded = payload['data']
        comment_id = payload.get('comment_id')
        draft_token = payload.get('draft_token')
        if not isinstance(filename, str) or not isinstance(encoded, str):
            raise ValueError()
        if comment_id is not None and (
            not isinstance(comment_id, int) or isinstance(comment_id, bool)
        ):
            raise ValueError()
        if draft_token is not None:
            # 임시 첨부는 아직 댓글이 없으므로 comment_id와 함께 올 수 없다
            if (
                not isinstance(draft_token, str)
                or not DRAFT_TOKEN.fullmatch(draft_token)
                or comment_id is not None
            ):
                raise ValueError()
        # 윈도우 경로(\)도 경로 구분자로 보고 마지막 이름만 쓴다
        filename = filename.replace('\\', '/').split('/')[-1].strip()
        if not filename or len(filename) > 255 or any(ord(ch) < 32 for ch in filename):
            raise ValueError()
        if len(encoded) > base64_length(limit):
            raise HTTPException(413, TOO_LARGE)
        content = base64.b64decode(encoded, validate=True)
        if len(content) > limit:
            raise HTTPException(413, TOO_LARGE)
    except (ValueError, TypeError, KeyError, UnicodeError, binascii.Error, json.JSONDecodeError):
        raise HTTPException(422, '첨부 파일 정보를 확인하세요.')
    return filename, content, comment_id, draft_token


def require_draft_token(request: Request) -> str:
    token = request.headers.get('X-Draft-Token', '')
    if not DRAFT_TOKEN.fullmatch(token):
        raise HTTPException(422, '임시 첨부 식별자가 올바르지 않습니다.')
    return token


@router.get('/issues/{issue_id}/attachments')
def list_attachments(issue_id: int, request: Request):
    with read_connection(request) as conn:
        require_issue(conn, issue_id)
        return rows(
            conn.execute(
                text(
                    """
                    SELECT id, comment_id, filename, size, mime_type, created_at FROM attachments
                    WHERE issue_id = :id AND draft_token IS NULL
                    ORDER BY id
                    """
                ),
                {'id': issue_id},
            )
        )


@router.post('/issues/{issue_id}/attachments', status_code=201)
async def upload_attachment(issue_id: int, request: Request):
    limit = request.app.state.config.upload_max_bytes
    # 본문을 끝까지 읽기 전에 크기를 넘으면 바로 멈춘다(JSON 껍데기 여유 16 KiB)
    maximum = base64_length(limit) + 16384
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > maximum:
            raise HTTPException(413, TOO_LARGE)
    filename, content, comment_id, draft_token = parse_upload(raw, limit)

    # 올린 쪽이 알려 준 형식은 믿지 않는다. 내려받기는 항상 octet-stream.
    mime = 'application/octet-stream'
    stored = uuid4().hex
    uploads = uploads_dir(request)
    uploads.mkdir(parents=True, exist_ok=True)
    path = uploads / stored
    with request.app.state.file_lock:
        try:
            with write_connection(request) as conn:
                require_issue(conn, issue_id, write=True)
                if comment_id is not None:
                    found = conn.execute(
                        text('SELECT 1 FROM comments WHERE id = :id AND issue_id = :issue'),
                        {'id': comment_id, 'issue': issue_id},
                    ).first()
                    if not found:
                        raise HTTPException(422, '해당 이슈의 댓글을 선택하세요.')
                user = current_user(request)
                with path.open('xb') as out:
                    out.write(content)
                result = conn.execute(
                    text(
                        """
                        INSERT INTO attachments (issue_id, comment_id, uploader_id, filename, stored_name,
                                                 size, mime_type, created_at, draft_token)
                        VALUES (:issue, :comment, :uploader, :filename, :stored, :size, :mime, :now, :draft)
                        """
                    ),
                    {
                        'issue': issue_id,
                        'comment': comment_id,
                        'uploader': user['id'],
                        'filename': filename,
                        'stored': stored,
                        'size': len(content),
                        'mime': mime,
                        'now': utc_now(),
                        'draft': draft_token,
                    },
                )
                if draft_token is None:
                    record_activity(conn, issue_id, user['id'], 'attachment_added', None, filename)
                conn.commit()
        except BaseException:
            # DB에 들어가지 못한 파일은 남기지 않는다
            path.unlink(missing_ok=True)
            raise
    return {'id': result.lastrowid}


@router.get('/attachments/{attachment_id}')
def download_attachment(attachment_id: int, request: Request):
    not_found = HTTPException(404, '첨부 파일을 찾을 수 없습니다.')
    with read_connection(request) as conn:
        row = (
            conn.execute(
                text(
                    """
                        SELECT a.*, i.deleted_at
                        FROM attachments a
                        JOIN issues i ON i.id = a.issue_id
                        WHERE a.id = :id
                    """
                ),
                {'id': attachment_id},
            )
            .mappings()
            .first()
        )
    if not row or row['deleted_at']:
        raise not_found
    if row['draft_token'] is not None:
        # 임시 첨부는 올린 사람이 같은 임시 첨부 값을 보낼 때만 내려준다
        user = current_user(request)
        if (
            not user
            or row['uploader_id'] != user['id']
            or request.headers.get('X-Draft-Token') != row['draft_token']
        ):
            raise not_found
    path = uploads_dir(request) / row['stored_name']
    if not path.is_file():
        raise not_found
    return FileResponse(
        path,
        media_type='application/octet-stream',
        filename=row['filename'],
        headers={'X-Content-Type-Options': 'nosniff'},
    )


@router.get('/issues/{issue_id}/draft-attachments')
def list_draft_attachments(issue_id: int, request: Request):
    token = require_draft_token(request)
    user = current_user(request)
    with read_connection(request) as conn:
        require_issue(conn, issue_id)
        return rows(
            conn.execute(
                text(
                    """
                    SELECT id, filename, size, mime_type, created_at FROM attachments
                    WHERE issue_id = :issue AND uploader_id = :user AND draft_token = :token
                    ORDER BY id
                    """
                ),
                {'issue': issue_id, 'user': user['id'], 'token': token},
            )
        )


@router.delete('/attachments/{attachment_id}/draft')
def delete_draft_attachment(attachment_id: int, request: Request):
    token = require_draft_token(request)
    user = current_user(request)
    with request.app.state.file_lock:
        with write_connection(request) as conn:
            row = (
                conn.execute(
                    text(
                        """
                        SELECT issue_id, stored_name FROM attachments
                        WHERE id = :id AND uploader_id = :user AND draft_token = :token
                        """
                    ),
                    {'id': attachment_id, 'user': user['id'], 'token': token},
                )
                .mappings()
                .first()
            )
            if not row:
                raise HTTPException(404, '임시 첨부를 찾을 수 없습니다.')
            require_issue(conn, row['issue_id'], write=True)
            enqueue_file_deletion(conn, row['stored_name'])
            conn.execute(text('DELETE FROM attachments WHERE id = :id'), {'id': attachment_id})
            conn.commit()
        try:
            retry_file_deletions(engine(request), uploads_dir(request))
        except Exception:
            log.exception('임시 첨부 삭제 대기열 처리 실패')
    return {'id': attachment_id}
