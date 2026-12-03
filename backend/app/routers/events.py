"""팀 일정과 캘린더(일정 + 기간이 있는 이슈).

일정 시각은 시간대가 있는 값으로 받고 UTC 문자열로 저장한다. 종일 일정은 한국 시간 자정 경계여야 한다.
"""

from datetime import date, datetime, time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text

from app.deps import current_user, read_connection, rows, write_connection
from app.timeutil import SEOUL, now_stamp, stamp

router = APIRouter(prefix='/api')

REMIND_CHOICES = (None, 10, 30, 60)
MAX_RANGE_DAYS = 366


class EventInput(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default='', max_length=50000)
    start_at: datetime
    end_at: datetime
    all_day: bool = False
    project_id: int | None = None
    remind_minutes: int | None = 10
    attendee_ids: list[int] = Field(default_factory=list, max_length=100)
    # 수정할 때 내가 본 updated_at. 서버 값과 다르면 충돌
    expected_updated_at: str | None = None


def validate_event(conn, data: EventInput, existing_attendees=None) -> None:
    if not data.title.strip():
        raise HTTPException(422, '일정 제목을 입력하세요.')
    if data.start_at.utcoffset() is None or data.end_at.utcoffset() is None:
        raise HTTPException(422, '시간대가 포함된 시간을 입력하세요.')
    if data.start_at >= data.end_at:
        raise HTTPException(422, '종료 시각은 시작 시각보다 늦어야 합니다.')
    if data.all_day and (
        data.start_at.astimezone(SEOUL).time() != time.min
        or data.end_at.astimezone(SEOUL).time() != time.min
    ):
        raise HTTPException(422, '종일 일정은 한국 시간의 날짜 경계로 입력하세요.')
    if data.remind_minutes not in REMIND_CHOICES:
        raise HTTPException(422, '리마인드 시간을 확인하세요.')
    if len(set(data.attendee_ids)) != len(data.attendee_ids):
        raise HTTPException(422, '참석자가 중복되었습니다.')
    if data.project_id is not None:
        if not conn.execute(
            text('SELECT 1 FROM projects WHERE id = :id'), {'id': data.project_id}
        ).first():
            raise HTTPException(422, '프로젝트를 찾을 수 없습니다.')
    if data.attendee_ids:
        users = (
            conn.execute(
                text('SELECT id, is_active FROM users WHERE id IN :ids').bindparams(
                    bindparam('ids', expanding=True)
                ),
                {'ids': data.attendee_ids},
            )
            .mappings()
            .all()
        )
        # 이미 참석자였던 비활성 팀원은 그대로 둘 수 있다
        kept = set(existing_attendees or [])
        if len(users) != len(data.attendee_ids) or any(
            not u['is_active'] and u['id'] not in kept for u in users
        ):
            raise HTTPException(422, '유효한 참석자를 선택하세요.')


def validate_range(start: date, end: date) -> tuple[str, str]:
    """조회 기간을 한국 시간 자정 기준 UTC 문자열로 바꾼다."""
    if start >= end or (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, '조회 기간을 확인하세요.')
    return stamp(datetime.combine(start, time.min, SEOUL)), stamp(
        datetime.combine(end, time.min, SEOUL)
    )


def with_attendees(conn, row) -> dict:
    result = dict(row)
    result['all_day'] = bool(result['all_day'])
    result['attendee_ids'] = list(
        conn.execute(
            text('SELECT user_id FROM event_attendees WHERE event_id = :id ORDER BY user_id'),
            {'id': row['id']},
        ).scalars()
    )
    return result


def event_row(conn, event_id: int):
    row = (
        conn.execute(text('SELECT * FROM events WHERE id = :id'), {'id': event_id})
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '일정을 찾을 수 없습니다.')
    return row


def events_between(conn, start: str, end: str) -> list[dict]:
    found = (
        conn.execute(
            text(
                """
                    SELECT *
                    FROM events
                    WHERE start_at < :end AND end_at > :start
                    ORDER BY start_at, id
                """
            ),
            {'start': start, 'end': end},
        )
        .mappings()
        .all()
    )
    return [with_attendees(conn, row) for row in found]


def save_attendees(conn, event_id: int, attendee_ids: list[int]) -> None:
    conn.execute(text('DELETE FROM event_attendees WHERE event_id = :id'), {'id': event_id})
    for user_id in attendee_ids:
        conn.execute(
            text('INSERT INTO event_attendees (event_id, user_id) VALUES (:event, :user)'),
            {'event': event_id, 'user': user_id},
        )


def event_values(data: EventInput) -> dict:
    return {
        'title': data.title.strip(),
        'description': data.description,
        'start': stamp(data.start_at),
        'end': stamp(data.end_at),
        'all_day': data.all_day,
        'project': data.project_id,
        'remind': data.remind_minutes,
    }


@router.get('/events')
def list_events(request: Request, start: date, end: date):
    start_at, end_at = validate_range(start, end)
    with read_connection(request) as conn:
        return events_between(conn, start_at, end_at)


@router.get('/events/{event_id}')
def get_event(event_id: int, request: Request):
    with read_connection(request) as conn:
        return with_attendees(conn, event_row(conn, event_id))


@router.post('/events', status_code=201)
def create_event(data: EventInput, request: Request):
    with write_connection(request) as conn:
        validate_event(conn, data)
        now = now_stamp()
        result = conn.execute(
            text(
                """
                INSERT INTO events (title, description, start_at, end_at, all_day, creator_id, project_id,
                                    remind_minutes, created_at, updated_at)
                VALUES (:title, :description, :start, :end, :all_day, :creator, :project, :remind, :now, :now)
                """
            ),
            {**event_values(data), 'creator': current_user(request)['id'], 'now': now},
        )
        save_attendees(conn, result.lastrowid, data.attendee_ids)
        conn.commit()
        return {'id': result.lastrowid}


@router.patch('/events/{event_id}')
def update_event(event_id: int, data: EventInput, request: Request):
    with write_connection(request) as conn:
        old = event_row(conn, event_id)
        if not data.expected_updated_at or data.expected_updated_at != old['updated_at']:
            raise HTTPException(409, '다른 사용자가 일정을 변경했습니다. 다시 불러오세요.')
        existing = list(
            conn.execute(
                text('SELECT user_id FROM event_attendees WHERE event_id = :id'), {'id': event_id}
            ).scalars()
        )
        validate_event(conn, data, existing)
        # 시작 시각·리마인드·참석자가 바뀌면 리마인드를 다시 보낸다
        reset_reminder = (
            stamp(data.start_at) != old['start_at']
            or data.remind_minutes != old['remind_minutes']
            or set(existing) != set(data.attendee_ids)
        )
        conn.execute(
            text(
                """
                UPDATE events
                SET title = :title, description = :description, start_at = :start, end_at = :end,
                    all_day = :all_day, project_id = :project, remind_minutes = :remind,
                    reminded_at = :reminded, updated_at = :now
                WHERE id = :id
                """
            ),
            {
                **event_values(data),
                'id': event_id,
                'reminded': None if reset_reminder else old['reminded_at'],
                'now': now_stamp(),
            },
        )
        save_attendees(conn, event_id, data.attendee_ids)
        conn.commit()
    return {'id': event_id}


@router.delete('/events/{event_id}')
def delete_event(event_id: int, request: Request):
    with write_connection(request) as conn:
        event_row(conn, event_id)
        conn.execute(text('DELETE FROM event_attendees WHERE event_id = :id'), {'id': event_id})
        conn.execute(text('DELETE FROM events WHERE id = :id'), {'id': event_id})
        conn.commit()
    return {'id': event_id}


@router.get('/calendar')
def calendar(request: Request, start: date, end: date):
    start_at, end_at = validate_range(start, end)
    with read_connection(request) as conn:
        events = events_between(conn, start_at, end_at)
        # 시작일~기한이 조회 기간과 겹치는 이슈. 시작일이 없거나 기한보다 늦으면 기한 하루로 본다.
        issues = rows(
            conn.execute(
                text(
                    """
                    SELECT i.id, i.number, i.title, i.type, i.assignee_id, i.start_date, i.due_date,
                           p.key AS project_key, s.category AS status_category
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    JOIN statuses s ON s.id = i.status_id
                    WHERE i.deleted_at IS NULL AND i.due_date IS NOT NULL AND i.due_date >= :start
                      AND (CASE WHEN i.start_date IS NOT NULL AND i.start_date <= i.due_date
                                THEN i.start_date ELSE i.due_date END) < :end
                    ORDER BY COALESCE(i.start_date, i.due_date), i.due_date, i.id
                    """
                ),
                {'start': start.isoformat(), 'end': end.isoformat()},
            )
        )
        return {'events': events, 'issues': issues}
