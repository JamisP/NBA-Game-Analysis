"""Shared helpers for the standalone NBA refresh: folders, downloads, Eastern dates."""
import os, json, time, datetime as dt, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get('NBA_DATA', os.path.join(ROOT, 'data'))
RAW = os.path.join(DATA, 'raw')
JSONDIR = os.path.join(DATA, 'json')
WORK = os.environ.get('NBA_WORK', os.path.join(DATA, 'work'))
LIVE = os.path.join(ROOT, 'live')
LOCKS = os.path.join(ROOT, 'locks')
SITE = os.path.join(ROOT, 'site')
MODEL = os.path.join(ROOT, 'models', 'v1_0')
ET = ZoneInfo('America/New_York')
UA = {'User-Agent': 'Mozilla/5.0 (game-intelligence refresh)'}

for d in (RAW, JSONDIR, WORK, LIVE, LOCKS, MODEL):
    os.makedirs(d, exist_ok=True)


def today_et():
    return dt.datetime.now(ET).date()


def get(url, timeout=60, tries=3):
    """GET a URL and return bytes, retrying on network errors."""
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - network errors vary by platform
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f'GET failed after {tries} tries: {url}: {last}')


def get_json(url, **kw):
    return json.loads(get(url, **kw))


def download(url, path, timeout=120):
    """Download to path atomically. Returns False on failure (missing files are normal for future seasons)."""
    try:
        b = get(url, timeout=timeout)
    except RuntimeError:
        return False
    tmp = path + '.part'
    with open(tmp, 'wb') as f:
        f.write(b)
    os.replace(tmp, path)
    return True
