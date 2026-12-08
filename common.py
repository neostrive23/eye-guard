"""Portable application paths and first-run defaults."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

from engine import Settings

TITLE = '护眼助手 · Eye Guard'
TZ = timezone(timedelta(hours=8))


def application_home():
    override = os.environ.get('EYE_GUARD_HOME')
    if override:
        return Path(override).expanduser().resolve()
    local = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
    return (Path(local) if local else Path.home()/'.local'/'share')/'EyeGuard'


APP_HOME = application_home()
DATA_DIR = APP_HOME/'data'


def timestamp():
    return datetime.now(TZ).isoformat(timespec='seconds')


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def load_settings():
    path = APP_HOME/'settings.json'
    if not path.exists():
        defaults = Settings()
        atomic_json(path, defaults.__dict__)
        return defaults
    return Settings(**json.loads(path.read_text(encoding='utf-8'))).validate()
