# Streaming Hub (plugin.video.streaminghub.shinn512)

Kodi video add-on plus background service.

- Pick which installed video add-ons are "streaming services" (Settings > Manage streaming add-ons).
- Lists them at `plugin://plugin.video.streaminghub.shinn512/?action=services`.
- Records playback from those services and lists unfinished items at `?action=continue`; selecting one resumes it.

Used by the Streaming section of `skin.estuary.shinn512`.

Limitations: only playback done while Kodi is running is tracked, and resuming needs the source add-on to be able to replay the same plugin URL.

Not yet tested in a real Kodi.
