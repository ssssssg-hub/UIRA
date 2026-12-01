import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    data_dir: Path
    host: str
    port: int
    database: Path
    environment: str
    uploads: Path
    upload_max_bytes: int
    backups: Path
    backup_retention_days: int
    disk_warning_bytes: int


def load_config() -> Config:
    raw_dir = os.environ.get('TRACKER_DATA_DIR')
    if not raw_dir:
        raise RuntimeError('TRACKER_DATA_DIR에 데이터 폴더 경로를 지정하세요.')
    data_dir = Path(raw_dir).expanduser().resolve()
    with (data_dir / 'server.toml').open('rb') as file:
        data = tomllib.load(file)
    port = data.get('port', 8000)
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError('유효하지 않은 포트입니다.')
    upload_max_bytes = data.get('upload_max_bytes', 10485760)
    if (
        isinstance(upload_max_bytes, bool)
        or not isinstance(upload_max_bytes, int)
        or not 1 <= upload_max_bytes <= 104857600
    ):
        raise ValueError('upload_max_bytes는 1부터 104857600 사이여야 합니다.')
    retention = data.get('backup_retention_days', 30)
    warning = data.get('disk_warning_bytes', 1073741824)
    if isinstance(retention, bool) or not isinstance(retention, int) or not 1 <= retention <= 3650:
        raise ValueError('backup_retention_days는 1부터 3650 사이여야 합니다.')
    if isinstance(warning, bool) or not isinstance(warning, int) or warning < 0:
        raise ValueError('disk_warning_bytes는 0 이상의 정수여야 합니다.')
    return Config(
        data_dir,
        data.get('host', '0.0.0.0'),
        port,
        data_dir / data.get('database', 'app.db'),
        data.get('environment', 'development'),
        data_dir / data.get('uploads', 'uploads'),
        upload_max_bytes,
        data_dir / data.get('backups', 'backups'),
        retention,
        warning,
    )
