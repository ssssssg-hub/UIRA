"""이슈 변경 기록(기록 탭)."""

from sqlalchemy import text

from app.timeutil import utc_now


def record_activity(
    conn, issue_id, actor_id, field, old_value=None, new_value=None, now=None
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO activity_logs (issue_id, actor_id, field, old_value, new_value, created_at)
            VALUES (:issue, :actor, :field, :old, :new, :now)
            """
        ),
        {
            'issue': issue_id,
            'actor': actor_id,
            'field': field,
            'old': str(old_value) if old_value is not None else None,
            'new': str(new_value) if new_value is not None else None,
            'now': now or utc_now(),
        },
    )
