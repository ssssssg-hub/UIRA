"""SQLite online backups with the matching attachment files and settings."""

import json
import logging
import re
import shutil
import sqlite3
import tempfile
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

log = logging.getLogger('tracker')
SEOUL = ZoneInfo('Asia/Seoul')
BACKUP_PATTERN = re.compile(r'^backup-\d{8}T\d{6}-[0-9a-f]{12}$')
STORED_NAME = re.compile(r'^[0-9a-f]{32}$')


def create_backup(config, lock=None, reason='daily', now=None):
    if not config.database.is_file():
        raise FileNotFoundError('백업할 DB 파일이 없습니다.')
    if reason not in ('daily', 'before-migration', 'manual'):
        raise ValueError('백업 사유가 올바르지 않습니다.')
    config.backups.mkdir(parents=True, exist_ok=True)
    with lock if lock is not None else nullcontext():
        timestamp = now or datetime.now(timezone.utc)
        # TemporaryDirectory is under the destination so rename publishes a complete snapshot atomically.
        with tempfile.TemporaryDirectory(
            prefix='.tracker-backup-', dir=config.backups
        ) as temporary:
            directory = Path(temporary)
            snapshot = directory / 'app.db'
            source = sqlite3.connect(config.database.as_uri() + '?mode=ro', uri=True, timeout=30)
            try:
                target = sqlite3.connect(snapshot)
                try:
                    source.backup(target)
                    if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                        raise RuntimeError('백업 DB 무결성 검사에 실패했습니다.')
                    has_attachments = target.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attachments'"
                    ).fetchone()
                    files = (
                        [row[0] for row in target.execute('SELECT stored_name FROM attachments')]
                        if has_attachments
                        else []
                    )
                finally:
                    target.close()
            finally:
                source.close()
            out = directory / 'uploads'
            out.mkdir()
            for name in files:
                if not isinstance(name, str) or not STORED_NAME.fullmatch(name):
                    raise RuntimeError('첨부 저장 이름이 올바르지 않습니다.')
                source_file = config.uploads / name
                if not source_file.is_file():
                    raise FileNotFoundError(f'첨부 파일이 없어 백업을 중단했습니다: {name}')
                shutil.copy2(source_file, out / name)
            shutil.copy2(config.data_dir / 'users.toml', directory / 'users.toml')
            shutil.copy2(config.data_dir / 'server.toml', directory / 'server.toml')
            metadata = {
                'format': 1,
                'created_at': timestamp.isoformat(),
                'reason': reason,
                'database': 'app.db',
                'uploads': 'uploads',
                'files': len(files),
            }
            (directory / 'manifest.json').write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8'
            )
            name = f"backup-{timestamp.strftime('%Y%m%dT%H%M%S')}-{uuid4().hex[:12]}"
            destination = config.backups / name
            directory.rename(destination)
            return destination


def cleanup_backups(config, now=None):
    now = now or datetime.now(timezone.utc)
    if not config.backups.exists():
        return 0
    cutoff = now - timedelta(days=config.backup_retention_days)
    removed = 0
    for child in config.backups.iterdir():
        if not child.is_dir() or child.is_symlink() or not BACKUP_PATTERN.fullmatch(child.name):
            continue
        try:
            metadata = json.loads((child / 'manifest.json').read_text(encoding='utf-8'))
            created = datetime.fromisoformat(metadata['created_at'])
            if metadata.get('format') != 1 or created.tzinfo is None or created >= cutoff:
                continue
            shutil.rmtree(child)
            removed += 1
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            log.warning('백업 보관 기간 검사 실패: %s', child, exc_info=True)
    return removed


def ensure_daily_backup(config, lock=None, now=None):
    now = now or datetime.now(timezone.utc)
    day = now.astimezone(SEOUL).date()
    if config.backups.is_dir():
        for item in config.backups.iterdir():
            if not item.is_dir() or item.is_symlink() or not BACKUP_PATTERN.fullmatch(item.name):
                continue
            try:
                manifest = json.loads((item / 'manifest.json').read_text(encoding='utf-8'))
                when = datetime.fromisoformat(manifest['created_at'])
                if (
                    manifest.get('format') == 1
                    and manifest.get('reason') == 'daily'
                    and when.tzinfo is not None
                    and when.astimezone(SEOUL).date() == day
                ):
                    return None
            except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue
    result = create_backup(config, lock, reason='daily', now=now)
    cleanup_backups(config, now)
    return result
