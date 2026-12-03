"""개인 설정 값과 알림 수신 여부. 설정은 기본값과 다른 항목만 JSON으로 저장한다."""

import json

from sqlalchemy import text

DEFAULTS = {
    'theme': 'light',
    'start_screen': 'my_work',
    'start_project': None,
    'week_start': 'monday',
    'my_work_sort': 'due_date',
    'notification_sound': True,
    'due_days': 1,
    'default_reminder': 10,
    'notify_assigned': True,
    'notify_commented': True,
    'notify_mentioned': True,
    'notify_status_changed': True,
    'notify_due_soon': True,
    'notify_event_reminder': True,
}

CHOICES = {
    'theme': {'light', 'dark', 'auto'},
    'start_screen': {'my_work', 'last', 'project'},
    'week_start': {'monday', 'sunday'},
    'my_work_sort': {'due_date', 'priority', 'updated'},
    'due_days': {1, 3},
    'default_reminder': {None, 10, 30, 60},
}

BOOL_KEYS = {key for key, value in DEFAULTS.items() if isinstance(value, bool)}


def get_settings(conn, user_id: int) -> dict:
    raw = conn.execute(
        text('SELECT data FROM user_settings WHERE user_id = :id'), {'id': user_id}
    ).scalar()
    return {**DEFAULTS, **(json.loads(raw) if raw else {})}


def notification_allowed(conn, user_id: int, kind: str, project_id: int | None = None) -> bool:
    """알림 종류를 껐거나 프로젝트 알림을 끈 사용자에게는 보내지 않는다."""
    if not get_settings(conn, user_id).get('notify_' + kind, True):
        return False
    if project_id is not None:
        muted = conn.execute(
            text(
                """
                    SELECT muted
                    FROM user_project_prefs
                    WHERE user_id = :user AND project_id = :project
                """
            ),
            {'user': user_id, 'project': project_id},
        ).scalar()
        if muted:
            return False
    return True
