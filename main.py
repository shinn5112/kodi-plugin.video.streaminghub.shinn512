import json
import sys
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

from resources.lib import adapters, storage

ADDON = xbmcaddon.Addon()
BASE_URL = 'plugin://%s/' % ADDON.getAddonInfo('id')
HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1


def tr(string_id):
    return ADDON.getLocalizedString(string_id)


def url(**params):
    return BASE_URL + '?' + urlencode(params)


def installed_video_addons():
    """Enabled video add-ons, excluding this one."""
    request = {
        'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.GetAddons',
        'params': {
            'type': 'xbmc.python.pluginsource', 'content': 'video',
            'enabled': True, 'properties': ['name', 'thumbnail'],
        },
    }
    response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    addons = response.get('result', {}).get('addons', [])
    return [a for a in addons if a['addonid'] != ADDON.getAddonInfo('id')]


def addon_info(addon_id):
    try:
        other = xbmcaddon.Addon(addon_id)
    except RuntimeError:
        return None
    return {
        'name': other.getAddonInfo('name'),
        'icon': other.getAddonInfo('icon'),
        'fanart': other.getAddonInfo('fanart'),
    }


def finish(items, content='files'):
    xbmcplugin.setContent(HANDLE, content)
    xbmcplugin.addDirectoryItems(HANDLE, items, len(items))
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


def list_root():
    items = []
    for label, action, icon in (
        (tr(30000), 'services', 'DefaultAddonVideo.png'),
        (tr(30001), 'continue', 'DefaultInProgressShows.png'),
    ):
        item = xbmcgui.ListItem(label)
        item.setArt({'icon': icon, 'thumb': icon})
        items.append((url(action=action), item, True))
    finish(items)


def list_services():
    items = []
    ids = storage.get_services()
    for addon_id in ids:
        info = addon_info(addon_id)
        if info is None or not xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % addon_id):
            continue
        item = xbmcgui.ListItem(info['name'])
        item.setArt({'icon': info['icon'], 'thumb': info['icon'], 'fanart': info['fanart']})
        item.addContextMenuItems([
            (tr(30010), 'RunPlugin(%s)' % url(action='move', addon=addon_id, offset=-1)),
            (tr(30011), 'RunPlugin(%s)' % url(action='move', addon=addon_id, offset=1)),
            (tr(30012), 'RunPlugin(%s)' % url(action='remove_service', addon=addon_id)),
        ])
        items.append(('plugin://%s/' % addon_id, item, True))
    manage = xbmcgui.ListItem(tr(30002))
    manage.setArt({'icon': 'DefaultAddSource.png', 'thumb': 'DefaultAddSource.png'})
    manage.setProperty('IsPlayable', 'true')
    items.append((url(action='manage'), manage, False))
    finish(items)


def continue_entries():
    """Add-on specific feeds first (authoritative), then locally tracked items of the other add-ons."""
    entries = []
    covered = set()
    if ADDON.getSettingBool('use_adapters'):
        for addon_id in storage.get_services():
            if not adapters.has_feed(addon_id, 'continue'):
                continue
            fetched = adapters.fetch(addon_id, 'continue')
            if fetched:
                entries.extend(fetched)
                covered.add(addon_id)
    entries.extend(e for e in storage.get_history() if e['addon'] not in covered)
    return entries


def list_continue():
    items = []
    for entry in continue_entries():
        item = xbmcgui.ListItem(entry.get('title') or entry['path'])
        tag = item.getVideoInfoTag()
        tag.setTitle(entry.get('title', ''))
        tag.setPlot(entry.get('plot', ''))
        if entry.get('mediatype'):
            tag.setMediaType(entry['mediatype'])
        if entry.get('showtitle'):
            tag.setTvShowTitle(entry['showtitle'])
        if entry.get('season', -1) >= 0 and entry.get('episode', -1) >= 0:
            tag.setSeason(entry['season'])
            tag.setEpisode(entry['episode'])
        tag.setResumePoint(entry['position'], entry['total'])
        tag.setDuration(int(entry['total']))
        item.setArt(entry.get('art', {}))
        item.setProperty('IsPlayable', 'true')
        if not entry.get('adapter'):
            item.addContextMenuItems([
                (tr(30013), 'RunPlugin(%s)' % url(action='forget', path=entry['path'])),
            ])
        # Add-on feeds resume through the add-on itself, so play their URL directly
        target = entry['path'] if entry.get('adapter') else url(action='resume', path=entry['path'], position=int(entry['position']))
        items.append((target, item, False))
    finish(items, 'episodes')


def manage():
    if HANDLE >= 0:
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
    available = installed_video_addons()
    if not available:
        xbmcgui.Dialog().ok(tr(30003), tr(30020))
        return
    current = storage.get_services()
    entries = []
    for addon in available:
        entry = xbmcgui.ListItem(addon['name'], addon['addonid'])
        entry.setArt({'icon': addon.get('thumbnail', '')})
        entries.append(entry)
    preselect = [i for i, a in enumerate(available) if a['addonid'] in current]
    chosen = xbmcgui.Dialog().multiselect(tr(30003), entries, preselect=preselect, useDetails=True)
    if chosen is None:
        return
    picked = [available[i]['addonid'] for i in chosen]
    # Keep the existing order, append new ones
    ordered = [a for a in current if a in picked] + [a for a in picked if a not in current]
    storage.set_services(ordered)
    refresh()


def resume(path, position):
    # Nothing to resolve: playback is started directly so it can be seeked
    if HANDLE >= 0:
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
    xbmcgui.Window(10000).setProperty(storage.RESUME_PROP, '%s|%s' % (position, path))
    xbmc.Player().play(path)


def refresh():
    xbmc.executebuiltin('Container.Refresh')


def router(query):
    params = dict(parse_qsl(query))
    action = params.get('action')
    if action == 'services':
        list_services()
    elif action == 'continue':
        list_continue()
    elif action == 'manage':
        manage()
    elif action == 'move':
        storage.move_service(params['addon'], int(params['offset']))
        refresh()
    elif action == 'remove_service':
        storage.set_services([a for a in storage.get_services() if a != params['addon']])
        refresh()
    elif action == 'forget':
        storage.remove_history(params['path'])
        refresh()
    elif action == 'clear':
        storage.clear_history()
        refresh()
    elif action == 'resume':
        resume(params['path'], params.get('position', '0'))
    else:
        list_root()


if __name__ == '__main__':
    router(sys.argv[2][1:] if len(sys.argv) > 2 else '')
