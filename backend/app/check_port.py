"""Refuse offline deployment while the configured server port is in use."""

import socket
import sys

from app.config import load_config


def main():
    config = load_config()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(('127.0.0.1', config.port))
    except OSError as exc:
        print(
            f'포트 {config.port}를 사용할 수 없습니다. 서버를 중지했는지 확인하세요: {exc}',
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
