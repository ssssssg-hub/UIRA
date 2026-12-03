"""이슈 구독자와 이슈 알림(담당·댓글·멘션·상태 변경·기한 임박)."""

import re
from datetime import datetime, timedelta

from sqlalchemy import text

from app.services.user_settings import get_settings, notification_allowed
from app.timeutil import SEOUL, stamp, utc_now

# 같은 이슈의 읽지 않은 알림은 이 시간 안이면 하나로 합친다.
GROUP_MINUTES = 5


def watch(conn, issue_id: int, user_id: int | None) -> None:
    if user_id is not None:
        conn.execute(
            text('INSERT OR IGNORE INTO issue_watchers (issue_id, user_id) VALUES (:issue, :user)'),
            {'issue': issue_id, 'user': user_id},
        )


def subscribers(conn, issue_id: int) -> set[int]:
    return set(
        conn.execute(
            text('SELECT user_id FROM issue_watchers WHERE issue_id = :id'), {'id': issue_id}
        ).scalars()
    )


def notify_issue(conn, issue_id, project_id, actor_id, recipients, kind, now=None) -> None:
    now = now or utc_now()
    for recipient in set(recipients):
        if recipient is None or recipient == actor_id:
            continue
        if not conn.execute(
            text('SELECT 1 FROM users WHERE id = :id AND is_active = 1'), {'id': recipient}
        ).first():
            continue
        if not notification_allowed(conn, recipient, kind, project_id):
            continue
        existing = conn.execute(
            text(
                """
                SELECT id FROM notifications
                WHERE user_id = :user AND issue_id = :issue AND is_read = 0
                  AND dedupe_key IS NULL AND created_at >= :cutoff
                ORDER BY id DESC
                LIMIT 1
                """
            ),
            {
                'user': recipient,
                'issue': issue_id,
                'cutoff': stamp(now - timedelta(minutes=GROUP_MINUTES)),
            },
        ).scalar()
        if existing:
            conn.execute(
                text(
                    """
                        UPDATE notifications
                        SET actor_id = :actor, type = :kind, created_at = :now
                        WHERE id = :id
                    """
                ),
                {'actor': actor_id, 'kind': kind, 'now': stamp(now), 'id': existing},
            )
        else:
            conn.execute(
                text(
                    """
                    INSERT INTO notifications (user_id, issue_id, actor_id, type, is_read, created_at)
                    VALUES (:user, :issue, :actor, :kind, 0, :now)
                    """
                ),
                {
                    'user': recipient,
                    'issue': issue_id,
                    'actor': actor_id,
                    'kind': kind,
                    'now': stamp(now),
                },
            )


def mentioned_users(conn, body: str) -> set[int]:
    """`@아이디`로 언급한 활성 팀원. 아이디는 users.toml의 id이며 이메일 주소는 잡지 않는다."""
    names = set(re.findall(r'(?<![\w@])@([\w.-]+)', body, flags=re.UNICODE))
    if not names:
        return set()
    users = conn.execute(text('SELECT id, username FROM users WHERE is_active = 1')).mappings()
    return {
        user['id']
        for user in users
        if user['username'] in names
        or any(name.rstrip('.,-') == user['username'] for name in names)
    }


def process_due(conn, now: datetime) -> None:
    """기한이 다가온 담당 이슈 알림. 같은 기한에는 한 번만 보낸다(dedupe_key)."""
    today = now.astimezone(SEOUL).date()
    issues = (
        conn.execute(
            text(
                """
                SELECT i.id, i.assignee_id, i.project_id, i.due_date
                FROM issues i
                JOIN statuses s ON s.id = i.status_id
                JOIN projects p ON p.id = i.project_id
                JOIN users u ON u.id = i.assignee_id
                WHERE i.deleted_at IS NULL AND p.archived = 0 AND s.category != 'done' AND u.is_active = 1
                  AND i.due_date IS NOT NULL AND i.due_date >= :today AND i.due_date <= :latest
                """
            ),
            {'today': today.isoformat(), 'latest': (today + timedelta(days=3)).isoformat()},
        )
        .mappings()
        .all()
    )
    for issue in issues:
        user = issue['assignee_id']
        settings = get_settings(conn, user)
        due = datetime.fromisoformat(issue['due_date']).date()
        if due > today + timedelta(days=settings['due_days']):
            continue
        if not notification_allowed(conn, user, 'due_soon', issue['project_id']):
            continue
        conn.execute(
            text(
                """
                INSERT OR IGNORE INTO notifications (user_id, issue_id, type, is_read, created_at, dedupe_key)
                VALUES (:user, :issue, 'due_soon', 0, :now, :key)
                """
            ),
            {
                'user': user,
                'issue': issue['id'],
                'now': stamp(now),
                'key': 'due:' + issue['due_date'],
            },
        )
