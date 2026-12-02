"""서버가 켜져 있는 동안 도는 주기 작업."""

import asyncio
import logging
from datetime import timedelta

from app.middleware import notify_since
from app.services.backup import ensure_daily_backup
from app.services.file_deletions import retry_file_deletions
from app.services.reminders import process_reminders
from app.services.trash import purge_trash
from app.timeutil import utc_now

log = logging.getLogger('tracker')

TRASH_DAYS = 30


async def refresh_users(registry, realtime) -> None:
    """1분마다 users.toml을 다시 읽어 팀원 변경을 반영한다."""
    while True:
        await asyncio.sleep(60)
        previous_content, previous_error = registry.last_bytes, registry.error
        registry.reload()
        await realtime.reconcile()
        if registry.last_bytes != previous_content or registry.error != previous_error:
            await realtime.broadcast({'type': 'identity.changed'})
        if registry.error:
            log.error('팀원 설정 오류: %s', registry.error)


async def cleanup_trash(engine, config, file_lock) -> None:
    """하루에 한 번 30일 지난 휴지통 이슈를 영구 삭제한다."""
    while True:
        try:
            cutoff = utc_now() - timedelta(days=TRASH_DAYS)
            await asyncio.to_thread(purge_trash, engine, config.uploads, cutoff, file_lock)
        except Exception:
            log.exception('휴지통 자동 정리 실패')
        await asyncio.sleep(24 * 60 * 60)


async def reminder_loop(engine, config, realtime, file_lock) -> None:
    """1분마다 일정·기한 알림을 만들고, 못 지운 첨부 파일 삭제를 다시 시도한다."""
    while True:
        try:
            started = utc_now()
            await asyncio.to_thread(process_reminders, engine)
            await asyncio.to_thread(retry_file_deletions, engine, config.uploads, file_lock)
            await notify_since(engine, realtime, started)
        except Exception:
            log.exception('일정 리마인드 처리 실패')
        await asyncio.sleep(60)


async def backup_loop(config, file_lock) -> None:
    """1시간마다 오늘 백업이 있는지 보고 없으면 만든다."""
    while True:
        await asyncio.sleep(3600)
        try:
            await asyncio.to_thread(ensure_daily_backup, config, file_lock)
        except Exception:
            log.exception('일일 백업 실패')


def start_background_tasks(engine, config, registry, realtime, file_lock) -> list[asyncio.Task]:
    return [
        asyncio.create_task(refresh_users(registry, realtime)),
        asyncio.create_task(cleanup_trash(engine, config, file_lock)),
        asyncio.create_task(reminder_loop(engine, config, realtime, file_lock)),
        asyncio.create_task(backup_loop(config, file_lock)),
    ]
