"""휴지통 영구 삭제. 30일 지난 이슈를 매일 지우고, 서버 PC에서는 바로 비울 수 있다."""

import logging
from contextlib import nullcontext

from sqlalchemy import bindparam, text

from app.services.file_deletions import enqueue_file_deletion, retry_file_deletions

log = logging.getLogger('tracker')

# 이슈를 지우기 전에 함께 지울 하위 테이블
DEPENDENT_TABLES = ('attachments', 'checklist_items', 'comments', 'activity_logs')


def in_ids(sql: str):
    return text(sql).bindparams(bindparam('ids', expanding=True))


def purge_trash(engine, uploads, cutoff=None, lock=None) -> int:
    """휴지통 이슈(cutoff가 있으면 그 전에 지운 것만)를 영구 삭제하고 지운 개수를 돌려준다."""
    with lock if lock is not None else nullcontext():
        return _purge(engine, uploads, cutoff)


def _purge(engine, uploads, cutoff) -> int:
    # DB 행은 한 트랜잭션에서 지우고, 첨부 파일은 그 뒤에 삭제 대기열로 지운다.
    with engine.connect() as conn:
        conn.exec_driver_sql('BEGIN IMMEDIATE')
        ids = (
            conn.execute(
                text(
                    """
                        SELECT id
                        FROM issues
                        WHERE deleted_at IS NOT NULL AND (:cutoff IS NULL OR deleted_at <= :cutoff)
                    """
                ),
                {'cutoff': cutoff},
            )
            .scalars()
            .all()
        )
        if not ids:
            conn.commit()
            return 0
        params = {'ids': ids}
        files = conn.execute(
            in_ids('SELECT stored_name FROM attachments WHERE issue_id IN :ids'), params
        ).scalars()
        for name in list(files):
            enqueue_file_deletion(conn, name)
        # 남는 이슈가 지울 이슈를 상위로 가리키지 않게 끊는다
        conn.execute(
            in_ids('UPDATE issues SET parent_id = NULL WHERE parent_id IN :ids AND id NOT IN :ids'),
            params,
        )
        conn.execute(in_ids('DELETE FROM issue_labels WHERE issue_id IN :ids'), params)
        for table in DEPENDENT_TABLES:
            conn.execute(in_ids(f'DELETE FROM {table} WHERE issue_id IN :ids'), params)
        conn.execute(in_ids('UPDATE issues SET parent_id = NULL WHERE id IN :ids'), params)
        conn.execute(in_ids('DELETE FROM issues WHERE id IN :ids'), params)
        conn.commit()
    try:
        retry_file_deletions(engine, uploads)
    except Exception:
        log.exception('첨부 파일 삭제 대기열 처리 실패')
    return len(ids)
