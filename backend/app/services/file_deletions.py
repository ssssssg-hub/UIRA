"""Retry file deletion after the corresponding database rows are removed."""

import logging
import re
from contextlib import nullcontext
from datetime import datetime, timezone

from sqlalchemy import text

log = logging.getLogger('tracker')
STORED_NAME = re.compile(r'^[0-9a-f]{32}$')


def enqueue_file_deletion(conn, name):
    if not isinstance(name, str) or not STORED_NAME.fullmatch(name):
        raise ValueError('첨부 저장 이름이 올바르지 않습니다.')
    conn.execute(
        text(
            """
                INSERT OR IGNORE INTO pending_file_deletions(stored_name,queued_at,attempts)
                VALUES (:name,:now,0)
            """
        ),
        {'name': name, 'now': datetime.now(timezone.utc).isoformat()},
    )


def retry_file_deletions(engine, uploads, lock=None):
    with lock if lock is not None else nullcontext():
        with engine.connect() as conn:
            names = list(
                conn.execute(
                    text('SELECT stored_name FROM pending_file_deletions ORDER BY queued_at')
                ).scalars()
            )
        for name in names:
            try:
                if not isinstance(name, str) or not STORED_NAME.fullmatch(name):
                    raise ValueError('첨부 저장 이름이 올바르지 않습니다.')
                (uploads / name).unlink(missing_ok=True)
            except (OSError, ValueError) as exc:
                log.warning('첨부 파일 삭제를 나중에 다시 시도합니다: %s', name, exc_info=True)
                with engine.begin() as conn:
                    conn.execute(
                        text(
                            """
                                UPDATE pending_file_deletions
                                SET attempts=attempts+1,last_error=:error
                                WHERE stored_name=:name
                            """
                        ),
                        {'name': name, 'error': str(exc)[:1000]},
                    )
            else:
                with engine.begin() as conn:
                    conn.execute(
                        text('DELETE FROM pending_file_deletions WHERE stored_name=:name'),
                        {'name': name},
                    )
