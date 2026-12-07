"""Add-on specific integrations.

An adapter knows a plugin URL of a supported add-on that lists something useful
(e.g. the add-on's own "continue watching"). The generic player tracking in
service.py is used for every add-on without an adapter.

To support another add-on, add an entry to ADAPTERS with the plugin URL for each feed.
"""
import json

import xbmc

from resources.lib import storage

CACHE_SECONDS = 600
PROPERTIES = ['title', 'showtitle', 'season', 'episode', 'plot', 'art', 'resume', 'runtime', 'file']

ADAPTERS = {
    'plugin.video.crunchyroll': {
        # Crunchyroll's server side "continue watching": next episode per series, across devices
        'continue': 'plugin://plugin.video.crunchyroll/?mode=resume',
    },
}


def has_feed(addon_id, feed):
    return feed in ADAPTERS.get(addon_id, {})


def _directory(path, limit):
    request = {
        'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
        'params': {
            'directory': path, 'media': 'video', 'properties': PROPERTIES,
            'limits': {'start': 0, 'end': limit},
        },
    }
    response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    return response.get('result', {}).get('files', [])


def _to_entry(addon_id, raw):
    if raw.get('filetype') == 'directory' or not raw.get('file'):
        return None
    resume = raw.get('resume') or {}
    return {
        'path': raw['file'],
        'addon': addon_id,
        'title': raw.get('title') or raw.get('label', ''),
        'showtitle': raw.get('showtitle', ''),
        'season': raw.get('season', -1),
        'episode': raw.get('episode', -1),
        'plot': raw.get('plot', ''),
        'mediatype': 'episode' if raw.get('showtitle') else 'video',
        'art': {k: v for k, v in (raw.get('art') or {}).items() if v},
        'position': resume.get('position', 0),
        'total': resume.get('total') or raw.get('runtime', 0),
        'adapter': True,
    }


def fetch(addon_id, feed, limit=20):
    """Entries from an add-on's own feed, or None if unavailable. Cached to keep the home screen fast."""
    path = ADAPTERS.get(addon_id, {}).get(feed)
    if not path:
        return None
    key = '%s:%s' % (addon_id, feed)
    cached = storage.get_cache(key, CACHE_SECONDS)
    if cached is not None:
        return cached
    try:
        raw_items = _directory(path, limit)
    except (ValueError, KeyError):
        return None
    entries = [e for e in (_to_entry(addon_id, r) for r in raw_items) if e]
    # An empty result may be a failed login or network error: don't cache it
    if entries:
        storage.set_cache(key, entries)
    return entries
