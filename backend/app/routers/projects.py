"""프로젝트 목록·만들기·정보 수정·보관."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.deps import get_project, is_active_user, read_connection, rows, write_connection
from app.timeutil import utc_now

router = APIRouter(prefix='/api')

# 새 프로젝트의 기본 보드 열: (이름, 분류)
DEFAULT_STATUSES = [
    ('할 일', 'todo'),
    ('진행 중', 'in_progress'),
    ('검토', 'in_progress'),
    ('완료', 'done'),
]


class ProjectCreate(BaseModel):
    key: str = Field(pattern=r'^[A-Z][A-Z0-9]{1,9}$')
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default='', max_length=5000)


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    archived: bool | None = None
    lead_id: int | None = None


@router.get('/projects')
def list_projects(request: Request):
    with read_connection(request) as conn:
        return rows(
            conn.execute(
                text(
                    """
                        SELECT id, key, name, description, lead_id, archived
                        FROM projects
                        ORDER BY name
                    """
                )
            )
        )


@router.post('/projects', status_code=201)
def create_project(data: ProjectCreate, request: Request):
    if not data.name.strip():
        raise HTTPException(422, '프로젝트 이름을 입력하세요.')
    with write_connection(request) as conn:
        if conn.execute(text('SELECT 1 FROM projects WHERE key = :key'), {'key': data.key}).first():
            raise HTTPException(409, '이미 사용 중인 프로젝트 키입니다.')
        result = conn.execute(
            text(
                """
                INSERT INTO projects (key, name, description, next_issue_no, archived, created_at)
                VALUES (:key, :name, :description, 1, 0, :now)
                """
            ),
            {**data.model_dump(), 'name': data.name.strip(), 'now': utc_now()},
        )
        for position, (name, category) in enumerate(DEFAULT_STATUSES):
            conn.execute(
                text(
                    """
                        INSERT INTO statuses (project_id, name, category, position)
                        VALUES (:id, :name, :category, :pos)
                    """
                ),
                {'id': result.lastrowid, 'name': name, 'category': category, 'pos': position},
            )
        conn.commit()
    return {'key': data.key}


@router.get('/projects/{key}')
def read_project(key: str, request: Request):
    with read_connection(request) as conn:
        return dict(get_project(conn, key))


@router.patch('/projects/{key}')
def update_project(key: str, data: ProjectPatch, request: Request):
    values = data.model_dump(exclude_unset=True)
    # 리드만 비울 수 있다(null). 다른 항목은 값이 있어야 한다.
    has_empty = any(value is None and field != 'lead_id' for field, value in values.items())
    if not values or has_empty or ('name' in values and not values['name'].strip()):
        raise HTTPException(422, '변경할 프로젝트 정보를 확인하세요.')
    with write_connection(request) as conn:
        project = get_project(conn, key)
        # 보관된 프로젝트는 보관 해제만 할 수 있다
        if project['archived'] and values != {'archived': False}:
            raise HTTPException(409, '보관된 프로젝트는 읽기 전용입니다.')
        lead = values.get('lead_id')
        if (
            'lead_id' in values
            and lead is not None
            and lead != project['lead_id']
            and not is_active_user(conn, lead)
        ):
            raise HTTPException(422, '활성 팀원을 프로젝트 리드로 선택하세요.')
        assignments = ', '.join(f'{field} = :{field}' for field in values)
        conn.execute(
            text(f'UPDATE projects SET {assignments} WHERE id = :id'),
            {**values, 'id': project['id']},
        )
        conn.commit()
    return {'key': key}
