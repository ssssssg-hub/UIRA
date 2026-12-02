"""이슈: 목록·필터·CSV 내보내기·만들기·필드 수정·보드 이동·변경 기록."""

import csv
import io
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import (
    RANK_SQL,
    RANK_STEP,
    current_user,
    current_user_id,
    get_project,
    is_active_user,
    last_rank,
    read_connection,
    require_issue,
    rows,
    write_connection,
)
from app.services.activity import record_activity
from app.services.issue_notifications import notify_issue, subscribers, watch
from app.timeutil import utc_now

router = APIRouter(prefix='/api')

ISSUE_TYPES = ('epic', 'task', 'bug', 'subtask')
PRIORITIES = ('highest', 'high', 'medium', 'low', 'lowest')
EDITABLE_FIELDS = {
    'title',
    'description',
    'priority',
    'status_id',
    'assignee_id',
    'start_date',
    'due_date',
    'type',
    'parent_id',
}

# 유형별로 허용하는 상위 이슈 유형과 하위 이슈 유형
ALLOWED_PARENTS = {'epic': (), 'task': ('epic',), 'bug': ('epic',), 'subtask': ('task', 'bug')}
ALLOWED_CHILDREN = {
    'epic': {'task', 'bug'},
    'task': {'subtask'},
    'bug': {'subtask'},
    'subtask': set(),
}

# CSV는 화면과 같은 한글 이름으로 내보낸다
TYPE_NAMES = {'epic': '에픽', 'task': '작업', 'bug': '버그', 'subtask': '하위 작업'}
PRIORITY_NAMES = {
    'highest': '가장 높음',
    'high': '높음',
    'medium': '보통',
    'low': '낮음',
    'lowest': '가장 낮음',
}
CSV_HEADER = ['번호', '제목', '유형', '상태', '우선순위', '담당자', '시작일', '기한', '라벨']

# 완료 열의 카드는 완료 후 이 기간이 지나면 보드에서 숨긴다(목록·검색에는 남는다)
BOARD_DONE_DAYS = 14


class IssueCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    type: str = Field(default='task', pattern=r'^(epic|task|bug|subtask)$')
    parent_id: int | None = None
    status_id: int | None = None


class FieldChange(BaseModel):
    old: str | int | None
    new: str | int | None


class IssuePatch(BaseModel):
    # 필드마다 내가 본 값(old)과 바꿀 값(new). old가 서버 값과 다르면 충돌로 거절한다.
    changes: dict[str, FieldChange]


class IssueMove(BaseModel):
    status_id: int
    before_id: int | None = None  # 놓은 자리 바로 위 카드
    after_id: int | None = None  # 놓은 자리 바로 아래 카드
    expected_status_id: int


class IssueFilters:
    """목록·CSV가 함께 쓰는 필터 쿼리 매개변수."""

    def __init__(
        self,
        type: str | None = None,
        assignee_id: int | None = None,
        status_id: int | None = None,
        label_id: int | None = None,
        epic_id: int | None = None,
        q: str | None = None,
    ):
        self.type = type
        self.assignee_id = assignee_id
        self.status_id = status_id
        self.label_id = label_id
        self.epic_id = epic_id
        self.q = q.strip() if q and q.strip() else None


FILTERED_ISSUES_SQL = f"""
    SELECT i.id, i.number, i.type, i.title, i.status_id, i.priority, i.parent_id, i.assignee_id,
           i.start_date, i.due_date, i.done_at, i.version, i.rank,
           CASE WHEN (SELECT category FROM statuses WHERE id = i.status_id) = 'done'
                 AND (i.done_at IS NULL OR datetime(i.done_at) < datetime('now', '-{BOARD_DONE_DAYS} days'))
                THEN 0 ELSE 1 END AS board_visible,
           (SELECT GROUP_CONCAT(il.label_id, ',') FROM issue_labels il WHERE il.issue_id = i.id) AS label_ids
    FROM issues i
    WHERE i.project_id = :project_id AND i.deleted_at IS NULL
      AND (:type IS NULL OR i.type = :type)
      AND (:assignee_id IS NULL OR i.assignee_id = :assignee_id)
      AND (:status_id IS NULL OR i.status_id = :status_id)
      AND (:label_id IS NULL OR EXISTS (
            SELECT 1 FROM issue_labels il WHERE il.issue_id = i.id AND il.label_id = :label_id))
      AND (:epic_id IS NULL OR i.id = :epic_id OR i.parent_id = :epic_id OR EXISTS (
            SELECT 1 FROM issues parent WHERE parent.id = i.parent_id AND parent.parent_id = :epic_id))
      AND (:q IS NULL
           OR instr(lower(i.title), lower(:q)) > 0
           OR instr(lower(COALESCE(i.description, '')), lower(:q)) > 0
           OR instr(lower(:key || '-' || i.number), lower(:q)) > 0
           OR EXISTS (SELECT 1 FROM comments c WHERE c.issue_id = i.id AND instr(lower(c.body), lower(:q)) > 0))
    ORDER BY {RANK_SQL}, i.id
"""


def filtered_issues(conn, project_id: int, key: str, filters: IssueFilters) -> list[dict]:
    params = {'project_id': project_id, 'key': key, **vars(filters)}
    result = []
    for row in conn.execute(text(FILTERED_ISSUES_SQL), params).mappings():
        labels = [int(x) for x in row['label_ids'].split(',')] if row['label_ids'] else []
        result.append({**dict(row), 'label_ids': labels})
    return result


def validate_hierarchy(
    conn, project_id: int, issue_type: str, parent_id, issue_id: int | None = None
) -> None:
    """에픽 > 작업·버그 > 하위 작업 계층을 지키는지 확인한다."""
    if issue_type not in ISSUE_TYPES:
        raise HTTPException(422, '이슈 유형을 확인하세요.')
    if parent_id is not None:
        if type(parent_id) is not int or parent_id < 1 or parent_id == issue_id:
            raise HTTPException(422, '상위 이슈를 확인하세요.')
        parent_type = conn.execute(
            text(
                """
                    SELECT type
                    FROM issues
                    WHERE id = :id AND project_id = :pid AND deleted_at IS NULL
                """
            ),
            {'id': parent_id, 'pid': project_id},
        ).scalar()
        if parent_type not in ALLOWED_PARENTS[issue_type]:
            raise HTTPException(422, '같은 프로젝트에서 올바른 유형의 상위 이슈를 선택하세요.')
    elif issue_type == 'subtask':
        raise HTTPException(422, '하위 작업에는 상위 작업 또는 버그가 필요합니다.')
    if issue_id is not None:
        # 휴지통의 하위 이슈도 복구될 수 있으므로 함께 본다
        children = set(
            conn.execute(
                text('SELECT DISTINCT type FROM issues WHERE parent_id = :id'), {'id': issue_id}
            ).scalars()
        )
        if not children.issubset(ALLOWED_CHILDREN[issue_type]):
            raise HTTPException(409, '하위 이슈 또는 휴지통의 하위 이슈와 맞지 않는 유형입니다.')


def validate_changes(conn, row, values: dict, issue_id: int) -> None:
    """바꿀 값의 형식과 규칙을 확인한다."""
    if 'title' in values:
        title = values['title']
        if not isinstance(title, str) or not title.strip() or len(title) > 255:
            raise HTTPException(422, '제목을 확인하세요.')
    if 'description' in values:
        description = values['description']
        if description is not None and (
            not isinstance(description, str) or len(description) > 50000
        ):
            raise HTTPException(422, '설명을 확인하세요.')
    if 'priority' in values and values['priority'] not in PRIORITIES:
        raise HTTPException(422, '우선순위를 확인하세요.')
    type_changed = 'type' in values and values['type'] != row['type']
    parent_changed = 'parent_id' in values and values['parent_id'] != row['parent_id']
    if type_changed or parent_changed:
        validate_hierarchy(
            conn,
            row['project_id'],
            values.get('type', row['type']),
            values.get('parent_id', row['parent_id']),
            issue_id,
        )
    if 'assignee_id' in values and values['assignee_id'] is not None:
        assignee = values['assignee_id']
        if type(assignee) is not int or not is_active_user(conn, assignee):
            raise HTTPException(422, '활성 팀원을 담당자로 선택하세요.')
    for field in ('start_date', 'due_date'):
        value = values.get(field)
        if field in values and value is not None and not is_iso_date(value):
            raise HTTPException(422, '날짜는 YYYY-MM-DD 형식이어야 합니다.')
    start = values.get('start_date', row['start_date'])
    due = values.get('due_date', row['due_date'])
    if start and due and start > due:
        raise HTTPException(
            422, '시작일은 기한보다 늦을 수 없습니다. 기한을 먼저 바꾸거나 시작일을 앞당기세요.'
        )


def is_iso_date(value) -> bool:
    try:
        return (
            isinstance(value, str)
            and len(value) == 10
            and date.fromisoformat(value).isoformat() == value
        )
    except ValueError:
        return False


def status_category(conn, status_id, project_id) -> str | None:
    return conn.execute(
        text('SELECT category FROM statuses WHERE id = :id AND project_id = :pid'),
        {'id': status_id, 'pid': project_id},
    ).scalar()


def issue_with_project(conn, issue_id: int):
    """수정할 이슈. 없거나 휴지통에 있거나 보관된 프로젝트면 거절한다."""
    row = (
        conn.execute(
            text(
                """
                    SELECT i.*, p.archived
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE i.id = :id
                """
            ),
            {'id': issue_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, '이슈를 찾을 수 없습니다.')
    if row['deleted_at'] or row['archived']:
        raise HTTPException(409, '삭제되었거나 보관된 이슈입니다.')
    return row


# ── 목록·내보내기 ──


@router.get('/projects/{key}/issues')
def list_issues(
    key: str,
    request: Request,
    type: str | None = None,
    assignee_id: int | None = None,
    status_id: int | None = None,
    label_id: int | None = None,
    epic_id: int | None = None,
    q: str | None = None,
):
    filters = IssueFilters(type, assignee_id, status_id, label_id, epic_id, q)
    with read_connection(request) as conn:
        project = get_project(conn, key)
        return filtered_issues(conn, project['id'], key, filters)


@router.get('/projects/{key}/issues/export')
def export_issues(
    key: str,
    request: Request,
    type: str | None = None,
    assignee_id: int | None = None,
    status_id: int | None = None,
    label_id: int | None = None,
    epic_id: int | None = None,
    q: str | None = None,
):
    """목록 화면과 같은 필터로 CSV를 만든다. 엑셀에서 한글이 깨지지 않게 BOM을 붙인다."""
    filters = IssueFilters(type, assignee_id, status_id, label_id, epic_id, q)
    with read_connection(request) as conn:
        project = get_project(conn, key)
        issues = filtered_issues(conn, project['id'], key, filters)
        statuses = dict(
            conn.execute(
                text('SELECT id, name FROM statuses WHERE project_id = :id'), {'id': project['id']}
            ).all()
        )
        users = dict(conn.execute(text('SELECT id, display_name FROM users')).all())
        labels = dict(
            conn.execute(
                text('SELECT id, name FROM labels WHERE project_id = :id'), {'id': project['id']}
            ).all()
        )

    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(CSV_HEADER)
    for issue in issues:
        cells = (
            issue['title'],
            TYPE_NAMES.get(issue['type'], issue['type']),
            statuses.get(issue['status_id'], ''),
            PRIORITY_NAMES.get(issue['priority'], issue['priority']),
            users.get(issue['assignee_id'], ''),
            issue['start_date'],
            issue['due_date'],
            ', '.join(labels.get(label_id, '') for label_id in issue['label_ids']),
        )
        writer.writerow([f"{key}-{issue['number']}", *(csv_safe(cell) for cell in cells)])
    return Response(
        content='﻿' + out.getvalue(),
        media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="{key}-issues.csv"'},
    )


def csv_safe(value) -> str:
    """엑셀이 수식으로 실행하지 않도록 =, +, -, @ 등으로 시작하는 값 앞에 '를 붙인다."""
    value = str(value or '')
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value


# ── 만들기·조회·수정 ──


@router.post('/projects/{key}/issues', status_code=201)
def create_issue(key: str, data: IssueCreate, request: Request):
    title = data.title.strip()
    if not title:
        raise HTTPException(422, '제목을 입력하세요.')
    with write_connection(request) as conn:
        project = get_project(conn, key)
        if project['archived']:
            raise HTTPException(409, '보관된 프로젝트는 수정할 수 없습니다.')
        validate_hierarchy(conn, project['id'], data.type, data.parent_id)
        if data.status_id is None:
            # 열을 고르지 않으면 첫 번째 열
            status = conn.execute(
                text(
                    """
                        SELECT id, category
                        FROM statuses
                        WHERE project_id = :id
                        ORDER BY position
                        LIMIT 1
                    """
                ),
                {'id': project['id']},
            )
        else:
            status = conn.execute(
                text('SELECT id, category FROM statuses WHERE project_id = :pid AND id = :id'),
                {'pid': project['id'], 'id': data.status_id},
            )
        status = status.mappings().first()
        if not status:
            raise HTTPException(422, '해당 프로젝트의 상태를 선택하세요.')

        user = current_user(request)
        now = utc_now()
        number = project['next_issue_no']
        result = conn.execute(
            text(
                """
                INSERT INTO issues (project_id, number, type, title, status_id, priority, reporter_id, parent_id,
                                    version, created_at, updated_at, done_at)
                VALUES (:pid, :number, :type, :title, :status, 'medium', :reporter, :parent,
                        1, :now, :now, :done_at)
                """
            ),
            {
                'pid': project['id'],
                'number': number,
                'type': data.type,
                'title': title,
                'status': status['id'],
                'reporter': user['id'],
                'parent': data.parent_id,
                'now': now,
                'done_at': now if status['category'] == 'done' else None,
            },
        )
        issue_id = result.lastrowid
        watch(conn, issue_id, user['id'])
        record_activity(conn, issue_id, user['id'], 'created', None, title)
        conn.execute(
            text('UPDATE projects SET next_issue_no = next_issue_no + 1 WHERE id = :id'),
            {'id': project['id']},
        )
        conn.commit()
        return {'id': issue_id, 'key': f'{key}-{number}'}


@router.get('/issues/{issue_id}')
def get_issue(issue_id: int, request: Request):
    with read_connection(request) as conn:
        row = (
            conn.execute(
                text(
                    """
                    SELECT i.*, p.key AS project_key, p.archived AS project_archived,
                           (SELECT COUNT(*) FROM issues child
                            WHERE child.parent_id = i.id AND child.deleted_at IS NULL) AS child_count
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE i.id = :id AND i.deleted_at IS NULL
                    """
                ),
                {'id': issue_id},
            )
            .mappings()
            .first()
        )
        if not row:
            raise HTTPException(404, '이슈를 찾을 수 없습니다.')
        return dict(row)


@router.patch('/issues/{issue_id}')
def update_issue(issue_id: int, data: IssuePatch, request: Request):
    if not data.changes or set(data.changes) - EDITABLE_FIELDS:
        raise HTTPException(422, '수정할 수 없는 필드입니다.')
    with write_connection(request) as conn:
        row = issue_with_project(conn, issue_id)
        conflicts = {
            field: row[field] for field, change in data.changes.items() if row[field] != change.old
        }
        if conflicts:
            raise HTTPException(
                409, detail={'message': '다른 사용자가 수정했습니다.', 'current': conflicts}
            )
        values = {field: change.new for field, change in data.changes.items()}
        validate_changes(conn, row, values, issue_id)

        if 'status_id' in values:
            category = status_category(conn, values['status_id'], row['project_id'])
            if category is None:
                raise HTTPException(422, '해당 프로젝트의 상태를 선택하세요.')
            # 이미 완료한 이슈를 다른 완료 열로 옮기면 처음 완료한 시각을 지킨다
            values['done_at'] = (row['done_at'] or utc_now()) if category == 'done' else None
            if values['status_id'] != row['status_id']:
                # 옛 열의 순서값을 그대로 가져가면 새 열의 카드와 겹칠 수 있으므로 새 열의 맨 뒤로 보낸다
                values['rank'] = str(
                    last_rank(conn, values['status_id'], exclude_id=issue_id) + RANK_STEP
                )

        now = utc_now()
        assignments = ', '.join(f'{field} = :{field}' for field in values)
        conn.execute(
            text(
                f'UPDATE issues SET {assignments}, version = version + 1, updated_at = :now WHERE id = :id'
            ),
            {**values, 'now': now, 'id': issue_id},
        )

        actor = current_user_id(request)
        if 'assignee_id' in values and row['assignee_id'] != values['assignee_id']:
            watch(conn, issue_id, values['assignee_id'])
            notify_issue(
                conn, issue_id, row['project_id'], actor, [values['assignee_id']], 'assigned'
            )
        if 'status_id' in values and row['status_id'] != values['status_id']:
            notify_issue(
                conn,
                issue_id,
                row['project_id'],
                actor,
                subscribers(conn, issue_id),
                'status_changed',
            )
        for field, change in data.changes.items():
            if change.old != change.new:
                record_activity(conn, issue_id, actor, field, change.old, change.new, now=now)
        conn.commit()
    return {'id': issue_id, 'version': row['version'] + 1}


# ── 보드 이동 ──


@router.post('/issues/{issue_id}/move')
def move_issue(issue_id: int, data: IssueMove, request: Request):
    """보드에서 카드를 끌어 놓은 자리로 옮긴다. 이웃 카드가 바뀌었으면 충돌로 거절한다.

    순서값은 앞뒤 카드 순서값의 가운데로 정하고, 틈이 없으면 그 열 전체를 다시 매긴다.
    """
    with write_connection(request) as conn:
        issue = conn.execute(
            text(
                """
                    SELECT i.*, p.archived
                    FROM issues i
                    JOIN projects p ON p.id = i.project_id
                    WHERE i.id = :id
                """
            ),
            {'id': issue_id},
        )
        issue = issue.mappings().first()
        if not issue:
            raise HTTPException(404, '이슈를 찾을 수 없습니다.')
        if issue['deleted_at'] or issue['archived']:
            raise HTTPException(409, '삭제되었거나 보관된 이슈입니다.')
        if issue['status_id'] != data.expected_status_id:
            raise HTTPException(409, '이슈 상태가 변경되었습니다. 다시 시도하세요.')
        category = status_category(conn, data.status_id, issue['project_id'])
        if category is None:
            raise HTTPException(422, '이동할 상태를 확인하세요.')

        # 대상 열의 카드(자기 자신 제외). 보드에 보이는 카드만 이웃이 될 수 있고,
        # 숨겨진 오래된 완료 카드도 순서 계산에는 남는다.
        column = (
            conn.execute(
                text(
                    f"""
                    SELECT id, {RANK_SQL} AS pos,
                           CASE WHEN :is_done = 0 OR (done_at IS NOT NULL AND datetime(done_at) >= datetime(:cutoff))
                                THEN 1 ELSE 0 END AS visible
                    FROM issues
                    WHERE project_id = :pid AND status_id = :status AND deleted_at IS NULL AND id != :id
                    ORDER BY pos, id
                    """
                ),
                {
                    'pid': issue['project_id'],
                    'status': data.status_id,
                    'id': issue_id,
                    'is_done': category == 'done',
                    'cutoff': utc_now() - timedelta(days=BOARD_DONE_DAYS),
                },
            )
            .mappings()
            .all()
        )
        ids = [card['id'] for card in column]
        visible = [card['id'] for card in column if card['visible']]

        if data.before_id is None:
            visible_index = 0
        elif data.before_id in visible:
            visible_index = visible.index(data.before_id) + 1
        else:
            raise HTTPException(409, '보드 순서가 변경되었습니다. 다시 시도하세요.')
        expected_after = visible[visible_index] if visible_index < len(visible) else None
        if expected_after != data.after_id:
            raise HTTPException(409, '보드 순서가 변경되었습니다. 다시 시도하세요.')

        if data.after_id is not None:
            index = ids.index(data.after_id)
        elif data.before_id is not None:
            index = ids.index(data.before_id) + 1
        else:
            index = len(ids)
        left = column[index - 1]['pos'] if index else 0
        right = column[index]['pos'] if index < len(column) else left + 2 * RANK_STEP
        if right - left <= 1:
            for n, card in enumerate(column, 1):
                conn.execute(
                    text('UPDATE issues SET rank = :rank WHERE id = :id'),
                    {'rank': str(n * RANK_STEP), 'id': card['id']},
                )
            left = index * RANK_STEP
            right = (index + 1) * RANK_STEP

        now = utc_now()
        same_column = issue['status_id'] == data.status_id
        done_at = issue['done_at'] if same_column else (now if category == 'done' else None)
        conn.execute(
            text(
                """
                UPDATE issues
                SET status_id = :status, rank = :rank, done_at = :done, updated_at = :now, version = version + 1
                WHERE id = :id
                """
            ),
            {
                'status': data.status_id,
                'rank': str((left + right) // 2),
                'done': done_at,
                'now': now,
                'id': issue_id,
            },
        )
        if not same_column:
            actor = current_user_id(request)
            record_activity(conn, issue_id, actor, 'status_id', issue['status_id'], data.status_id)
            notify_issue(
                conn,
                issue_id,
                issue['project_id'],
                actor,
                subscribers(conn, issue_id),
                'status_changed',
            )
        conn.commit()
    return {'id': issue_id}


# ── 변경 기록 ──


@router.get('/issues/{issue_id}/activity')
def list_activity(issue_id: int, request: Request):
    with read_connection(request) as conn:
        require_issue(conn, issue_id)
        return rows(
            conn.execute(
                text(
                    """
                    SELECT a.id, a.field, a.old_value, a.new_value, a.created_at, u.display_name AS actor
                    FROM activity_logs a
                    JOIN users u ON u.id = a.actor_id
                    WHERE a.issue_id = :id
                    ORDER BY a.id DESC
                    """
                ),
                {'id': issue_id},
            )
        )
