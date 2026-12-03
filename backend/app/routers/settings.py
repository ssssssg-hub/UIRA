"""개인 설정과 프로젝트별 개인 설정(고정·순서·알림 끄기·마지막 보기)."""

import json

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from sqlalchemy import text

from app.deps import current_user_id, engine, get_project, read_connection, write_connection
from app.services.user_settings import BOOL_KEYS, CHOICES, DEFAULTS, get_settings
from app.timeutil import now_stamp

router = APIRouter(prefix='/api/me')


class ProjectPref(BaseModel):
    model_config = ConfigDict(extra='forbid')
    pinned: StrictBool = False
    position: StrictInt = Field(default=0, ge=0, le=1000000)
    muted: StrictBool = False
    last_view: str = Field(default='board', pattern=r'^(board|timeline|list)$')


class ProjectOrder(BaseModel):
    model_config = ConfigDict(extra='forbid')
    keys: list[str] = Field(max_length=1000)


def validate_setting(key: str, value) -> None:
    if key in BOOL_KEYS:
        if type(value) is not bool:
            raise HTTPException(422, f'{key} 값을 확인하세요.')
    elif key == 'start_project':
        if value is not None and (not isinstance(value, str) or len(value) > 10):
            raise HTTPException(422, '프로젝트 키를 확인하세요.')
    elif key in CHOICES:
        # True == 1 이므로 bool은 따로 막는다
        wrong_type = isinstance(value, (bool, list, dict)) or (
            key in ('due_days', 'default_reminder') and value is not None and type(value) is not int
        )
        if wrong_type or value not in CHOICES[key]:
            raise HTTPException(422, f'{key} 값을 확인하세요.')


@router.get('/settings')
def read_settings(request: Request):
    with read_connection(request) as conn:
        return get_settings(conn, current_user_id(request))


@router.patch('/settings')
def update_settings(request: Request, data: dict):
    if not data or set(data) - set(DEFAULTS):
        raise HTTPException(422, '알 수 없는 설정 항목입니다.')
    for key, value in data.items():
        validate_setting(key, value)
    with write_connection(request) as conn:
        user_id = current_user_id(request)
        if data.get('start_project') is not None:
            get_project(conn, data['start_project'])
        merged = {**get_settings(conn, user_id), **data}
        if merged['start_screen'] == 'project' and not merged['start_project']:
            raise HTTPException(422, '시작 프로젝트를 선택하세요.')
        # 기본값과 다른 항목만 저장한다
        differences = {key: value for key, value in merged.items() if value != DEFAULTS[key]}
        conn.execute(
            text(
                """
                INSERT INTO user_settings (user_id, data, updated_at) VALUES (:id, :data, :now)
                ON CONFLICT (user_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at
                """
            ),
            {
                'id': user_id,
                'data': json.dumps(differences, ensure_ascii=False),
                'now': now_stamp(),
            },
        )
        conn.commit()
    return merged


@router.delete('/settings')
def reset_settings(request: Request):
    user_id = current_user_id(request)
    with engine(request).begin() as conn:
        conn.execute(text('DELETE FROM user_settings WHERE user_id = :id'), {'id': user_id})
        conn.execute(
            text(
                """
                    UPDATE user_project_prefs
                    SET pinned = 0, position = 0, muted = 0
                    WHERE user_id = :id
                """
            ),
            {'id': user_id},
        )
    return DEFAULTS


@router.get('/project-prefs')
def list_project_prefs(request: Request):
    with read_connection(request) as conn:
        prefs = (
            conn.execute(
                text(
                    """
                    SELECT p.key, up.pinned, up.position, up.muted, up.last_view
                    FROM user_project_prefs up
                    JOIN projects p ON p.id = up.project_id
                    WHERE up.user_id = :id
                    """
                ),
                {'id': current_user_id(request)},
            )
            .mappings()
            .all()
        )
        return [
            {**dict(pref), 'pinned': bool(pref['pinned']), 'muted': bool(pref['muted'])}
            for pref in prefs
        ]


# 아래 /{key}보다 먼저 등록해야 'order'가 프로젝트 키로 잡히지 않는다
@router.put('/project-prefs/order')
def order_project_prefs(data: ProjectOrder, request: Request):
    with write_connection(request) as conn:
        user_id = current_user_id(request)
        pinned = conn.execute(
            text(
                """
                SELECT p.key FROM user_project_prefs up
                JOIN projects p ON p.id = up.project_id
                WHERE up.user_id = :uid AND up.pinned = 1 AND p.archived = 0
                """
            ),
            {'uid': user_id},
        ).scalars()
        if len(data.keys) != len(set(data.keys)) or set(data.keys) != set(pinned):
            raise HTTPException(409, '고정 프로젝트가 변경되었습니다. 다시 불러오세요.')
        for position, key in enumerate(data.keys):
            conn.execute(
                text(
                    """
                    UPDATE user_project_prefs SET position = :pos
                    WHERE user_id = :uid AND project_id = (SELECT id FROM projects WHERE key = :key)
                    """
                ),
                {'pos': position, 'uid': user_id, 'key': key},
            )
        conn.commit()
    return {'keys': data.keys}


@router.put('/project-prefs/{key}')
def save_project_pref(key: str, data: ProjectPref, request: Request):
    with write_connection(request) as conn:
        project = get_project(conn, key)
        conn.execute(
            text(
                """
                INSERT INTO user_project_prefs (user_id, project_id, pinned, position, muted, last_view)
                VALUES (:uid, :pid, :pinned, :position, :muted, :last_view)
                ON CONFLICT (user_id, project_id) DO UPDATE SET
                    pinned = excluded.pinned, position = excluded.position,
                    muted = excluded.muted, last_view = excluded.last_view
                """
            ),
            {'uid': current_user_id(request), 'pid': project['id'], **data.model_dump()},
        )
        conn.commit()
    return {'key': key, **data.model_dump()}
