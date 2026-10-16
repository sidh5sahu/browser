# NoTrace browser

A Python desktop browser built with PyQt6 and Qt WebEngine, with request
filtering, YouTube ad handling, bookmarks, history, split panes and an AI website hub.

## Run

```powershell
python -m pip install -r requirements.txt
python main.py
```

Optional Windows password imports require `pywin32` and `pycryptodome`.
Firefox login records remain encrypted; imported records are displayed rather
than connected to autofill.

## Video, audio and read aloud

Settings → Media Player opens local video and audio files, with play/pause,
seeking, speed, volume, full screen and a list of opened files. The player uses
an installed VLC application through `python-vlc` for broad codec coverage.
If VLC is unavailable, it falls back to Qt (Windows Media Foundation on Windows).
MP4, MKV, WebM, AVI, MOV and common audio formats can be selected; actual
playability depends on the installed backend and the file's codecs. DRM media
and every possible codec are not guaranteed.

Settings → Document Reader & Read Aloud opens PDF, DOCX, TXT, Markdown, CSV
and HTML as extracted text. Choose a voice and speed, then read the entire text
or a selected passage. Pause, resume and stop controls are provided. Text can
also be pasted directly. Windows speech voices are used locally; no document
upload is needed. Scanned PDFs require OCR, and password-protected PDFs must
be unlocked first. Files are limited to 25 MB and two million extracted
characters. Document formatting is not preserved in the text reader.

Settings → Read This Webpage extracts the current page's text into the reader
and starts speaking. Browser tabs now also allow the built-in PDF viewer.
Media and speech modules load when their tools are opened, keeping startup light.

## Page and tab tools

| Shortcut | Action |
| --- | --- |
| Ctrl+T | Open a local new tab |
| Ctrl+W | Close the current tab |
| Ctrl+Shift+T | Reopen a recently closed regular tab |
| Ctrl+Tab / Ctrl+Shift+Tab | Switch tabs |
| Ctrl+L / Alt+D | Select the address bar |
| Ctrl+F | Find text in the page |
| Ctrl++ / Ctrl+- / Ctrl+0 | Zoom in / out / reset |
| Ctrl+R / F5 | Reload |
| Escape | Close page search or stop loading |
| Alt+Left / Alt+Right | Back / forward |
| Ctrl+D | Toggle bookmark |
| Ctrl+H | Open history |
| F11 | Toggle full screen |

These tools also appear under Settings → Page & Tab Tools. Tabs can be dragged
to reorder them. The selected search engine is remembered between launches.
Recently closed URLs are retained in memory, up to 20 entries; reopening does
not restore a page's form state or full navigation history.

## Performance

Startup uses a local new-tab page and does not preload external websites.
Simple ad-block domains use a set lookup, while contextual rules keep the
adblockparser matcher and allowlist handling. Request decisions have a bounded
4,096-entry cache. Closed tabs are deleted to release their resources.
History writes are batched and flushed when the window closes. The profile
uses memory-only HTTP caching. The AI Hub reuses loaded service pages when
possible and ignores pending injections for older questions.

## Privacy and limitations

History, bookmarks and DNS settings are saved under `~/.notrace`. The search
engine preference uses Qt's platform settings store. Cookies and HTTP cache
are configured without persistence. This is not an anonymity tool.

The bundled EasyList snapshot does not automatically update; see
`filters/README.md`. Supported network rules are applied across the shared
profile. YouTube ad handling depends on player markup and cannot guarantee
removal of every video ad. The AI Hub embeds service websites and may require
manual sign-in and submission.

## Verification

```powershell
python -m unittest test_browser_features test_ad_blocking test_media_documents -v
```

These tests use Qt WebEngine to check blocked requests, simulated YouTube ad
states, normal playback preservation, page search, zoom, tab disposal and
reopening, local startup, history batching, and filter exceptions. They do not
verify live signed-in YouTube ad playback.
