"""Create a manual backup while the server is stopped."""

from app.check_port import main as check_port
from app.config import load_config
from app.services.backup import create_backup


def main():
    if check_port():
        return 1
    path = create_backup(load_config(), reason='manual')
    print(f'백업 완료: {path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
