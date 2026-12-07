import json
import os
import time

import xbmcaddon
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
DATA_DIR = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
DATA_FILE = os.path.join(DATA_DIR, 'data.json')

# Entries watched past this fraction are considered finished
RESUME_PROP = 'streaminghub.resume'
COMPLETED_FRACTION = 0.92
MIN_RESUME_SECONDS = 30


def _load():
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    data.setdefault('services', [])
    data.setdefault('history', [])
    return data


def _save(data):
    if not os.path.isdir(DATA_DIR):
        os.makedirs(DATA_DIR)
    tmp = DATA_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle)
    os.replace(tmp, DATA_FILE)


def get_services():
    return _load()['services']


def set_services(ids):
    data = _load()
    data['services'] = list(ids)
    _save(data)


def move_service(addon_id, offset):
    data = _load()
    ids = data['services']
    if addon_id not in ids:
        return
    index = ids.index(addon_id)
    target = max(0, min(len(ids) - 1, index + offset))
    ids.insert(target, ids.pop(index))
    _save(data)


def get_history():
    return sorted(_load()['history'], key=lambda e: e.get('updated', 0), reverse=True)


def record_progress(entry):
    """Store progress for an item, or drop it when it was (nearly) finished."""
    data = _load()
    history = [e for e in data['history'] if e['path'] != entry['path']]
    total = entry.get('total', 0)
    position = entry.get('position', 0)
    finished = total > 0 and position / total >= COMPLETED_FRACTION
    if not finished and position >= MIN_RESUME_SECONDS:
        entry['updated'] = time.time()
        history.append(entry)
    data['history'] = sorted(history, key=lambda e: e['updated'], reverse=True)[:_limit()]
    _save(data)


def remove_history(path):
    data = _load()
    data['history'] = [e for e in data['history'] if e['path'] != path]
    _save(data)


def clear_history():
    data = _load()
    data['history'] = []
    _save(data)


def _limit():
    try:
        return max(1, int(ADDON.getSetting('history_size') or 30))
    except ValueError:
        return 30


def get_cache(key, max_age):
    cached = _load().get('cache', {}).get(key)
    if cached and time.time() - cached['time'] < max_age:
        return cached['items']
    return None


def set_cache(key, items):
    data = _load()
    data.setdefault('cache', {})[key] = {'time': time.time(), 'items': items}
    _save(data)


def invalidate_cache(prefix):
    data = _load()
    cache = data.get('cache', {})
    for key in [k for k in cache if k.startswith(prefix)]:
        del cache[key]
    _save(data)
