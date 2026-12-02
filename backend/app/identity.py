import ipaddress
import re
import tomllib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


class IdentityRegistry:
    def __init__(self, path, engine):
        self.path = path
        self.engine = engine
        self.by_ip = {}
        self.last_bytes = None
        self.error = None

    def reload(self):
        try:
            content = self.path.read_bytes()
            if content == self.last_bytes:
                self.error = None
                return
            data = tomllib.loads(content.decode('utf-8'))
            users = data.get('users', [])
            if not isinstance(users, list):
                raise ValueError('users는 목록이어야 합니다.')
            by_ip, names = {}, {}
            for user in users:
                username, name, ips = user['id'], user['name'], user['ips']
                if (
                    not isinstance(username, str)
                    or not re.fullmatch(r'[\w.-]+', username)
                    or username in names
                ):
                    raise ValueError('사용자 아이디가 올바르지 않거나 중복됩니다.')
                if not isinstance(name, str) or not name.strip() or not isinstance(ips, list):
                    raise ValueError('이름과 IP 목록을 확인하세요.')
                names[username] = name
                for ip in ips:
                    if not isinstance(ip, str):
                        raise ValueError('IP는 문자열로 입력해야 합니다.')
                    address = str(ipaddress.IPv4Address(ip))
                    if address in by_ip:
                        raise ValueError(f'중복 IP: {address}')
                    by_ip[address] = username
            with Session(self.engine) as session, session.begin():
                existing = {u.username: u for u in session.scalars(select(User))}
                for username, user in existing.items():
                    user.is_active = username in names
                for username, name in names.items():
                    user = existing.get(username)
                    if user:
                        user.display_name = name
                    else:
                        session.add(User(username=username, display_name=name, is_active=True))
            self.by_ip, self.last_bytes, self.error = by_ip, content, None
        except (
            OSError,
            UnicodeError,
            ValueError,
            KeyError,
            TypeError,
            tomllib.TOMLDecodeError,
        ) as exc:
            self.error = str(exc)
            if self.last_bytes is None:
                raise RuntimeError(f'팀원 설정 오류: {exc}') from exc

    def lookup(self, ip):
        username = self.by_ip.get(ip)
        if not username:
            return None
        with Session(self.engine) as session:
            user = session.scalar(
                select(User).where(User.username == username, User.is_active.is_(True))
            )
            return (
                {'id': user.id, 'username': user.username, 'name': user.display_name}
                if user
                else None
            )
