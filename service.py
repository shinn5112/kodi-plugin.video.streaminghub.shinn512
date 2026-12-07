import xbmc
import xbmcgui

from resources.lib import storage

HOME = xbmcgui.Window(10000)
RESUME_PROP = storage.RESUME_PROP
SAVE_INTERVAL = 30


def addon_id_from_path(path):
    if path.startswith('plugin://'):
        return path[len('plugin://'):].split('/', 1)[0]
    return None


class TrackingPlayer(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.entry = None

    def onAVStarted(self):
        self.entry = None
        try:
            item = self.getPlayingItem()
            path = item.getPath()
        except RuntimeError:
            return
        addon_id = addon_id_from_path(path)
        # Only track the user's chosen streaming services
        if not addon_id or addon_id not in storage.get_services():
            return
        tag = item.getVideoInfoTag()
        art = {key: item.getArt(key) for key in ('thumb', 'poster', 'fanart', 'icon')}
        self.entry = {
            'path': path,
            'addon': addon_id,
            'title': tag.getTitle() or item.getLabel(),
            'showtitle': tag.getTVShowTitle(),
            'season': tag.getSeason(),
            'episode': tag.getEpisode(),
            'plot': tag.getPlot(),
            'mediatype': tag.getMediaType(),
            'art': {k: v for k, v in art.items() if v},
            'position': 0,
            'total': 0,
        }
        self._apply_pending_resume(path)

    def _apply_pending_resume(self, path):
        pending = HOME.getProperty(RESUME_PROP)
        if not pending:
            return
        HOME.clearProperty(RESUME_PROP)
        seconds, _, target = pending.partition('|')
        if target == path:
            try:
                self.seekTime(float(seconds))
            except ValueError:
                pass

    def snapshot(self):
        if self.entry is None or not self.isPlayingVideo():
            return
        try:
            self.entry['position'] = self.getTime()
            self.entry['total'] = self.getTotalTime()
        except RuntimeError:
            pass

    def save(self):
        if self.entry is not None:
            storage.record_progress(dict(self.entry))
            # The add-on's own feed changes after watching, so refetch it
            storage.invalidate_cache(self.entry['addon'] + ':')

    def onPlayBackStopped(self):
        self.save()
        self.entry = None

    def onPlayBackEnded(self):
        # The last position is mostly close to the end, which marks it finished
        if self.entry is not None:
            self.entry['position'] = self.entry['total'] or self.entry['position']
        self.save()
        self.entry = None


def run():
    monitor = xbmc.Monitor()
    player = TrackingPlayer()
    elapsed = 0
    while not monitor.waitForAbort(1):
        if player.entry is None:
            elapsed = 0
            continue
        player.snapshot()
        elapsed += 1
        if elapsed >= SAVE_INTERVAL:
            elapsed = 0
            player.save()


if __name__ == '__main__':
    run()
