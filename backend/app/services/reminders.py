"""1분마다 도는 알림 작업: 일정 리마인드, 기한 임박 알림, 오래된 읽은 알림 정리."""

from datetime import datetime, timedelta

from sqlalchemy import text

from app.services.issue_notifications import process_due
from app.services.user_settings import notification_allowed
from app.timeutil import stamp, utc_now

# 읽은 알림은 이 기간이 지나면 지운다
READ_NOTIFICATION_DAYS = 90


def process_reminders(engine, now=None) -> None:
    now = now or utc_now()
    with engine.connect() as conn:
        conn.exec_driver_sql('BEGIN IMMEDIATE')
        events = (
            conn.execute(
                text(
                    """
                    SELECT id, creator_id, project_id, start_at, remind_minutes FROM events
                    WHERE reminded_at IS NULL AND remind_minutes IS NOT NULL AND start_at > :now
                    """
                ),
                {'now': stamp(now)},
            )
            .mappings()
            .all()
        )
        for event in events:
            start = datetime.fromisoformat(event['start_at'])
            if now < start - timedelta(minutes=event['remind_minutes']):
                continue
            attendees = conn.execute(
                text('SELECT user_id FROM event_attendees WHERE event_id = :id'),
                {'id': event['id']},
            ).scalars()
            for user_id in set(attendees) | {event['creator_id']}:
                active = conn.execute(
                    text('SELECT is_active FROM users WHERE id = :id'), {'id': user_id}
                ).scalar()
                if active and notification_allowed(
                    conn, user_id, 'event_reminder', event['project_id']
                ):
                    conn.execute(
                        text(
                            """
                            INSERT INTO notifications (user_id, event_id, type, is_read, created_at)
                            VALUES (:user, :event, 'event_reminder', 0, :now)
                            """
                        ),
                        {'user': user_id, 'event': event['id'], 'now': stamp(now)},
                    )
            conn.execute(
                text('UPDATE events SET reminded_at = :now WHERE id = :id'),
                {'now': stamp(now), 'id': event['id']},
            )
        process_due(conn, now)
        conn.execute(
            text('DELETE FROM notifications WHERE is_read = 1 AND created_at < :cutoff'),
            {'cutoff': stamp(now - timedelta(days=READ_NOTIFICATION_DAYS))},
        )
        conn.commit()
