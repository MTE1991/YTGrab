# YTGrab

A desktop downloader for YouTube videos and audio. It saves **720p** or
**1080p** video as MP4, or extracts the **audio as MP3**. The interface looks
like a Unix terminal: monospace type, phosphor on black, ASCII progress bars,
a blinking cursor and shell-style commands.

![YTGrab home page](docs/screenshots/home-green.png)

YTGrab is a small Python app. It uses PyQt5 for the window and yt-dlp for the
downloads. It keeps a live job queue, runs several downloads at the same time,
and writes a searchable history of finished jobs.

## Features

- **Three quality presets**: 720p HD, 1080p Full HD and MP3 audio only.
- **Parallel queue**: keep pasting links. Up to 8 jobs run at the same time.
- **Live progress**: each row shows an ASCII bar, speed and time left. The
  `postproc` state shows while FFmpeg merges or converts the file.
- **Playlist support**: paste a playlist link and YTGrab queues every video
  in it.
- **Resume**: an interrupted transfer continues from the saved `.part` file.
  The file is not downloaded again from the start.
- **Folder picker**: choose the save folder once. YTGrab remembers it.
- **Two phosphor themes**: P1 green and P3 amber. Change the theme with one
  click in the sidebar.
- **Interface scale**: 90 %, 100 %, 115 % or 130 % of the normal size.
- **Download history**: search it like `grep`, open the saved folder, or read
  the details of a job.
- **Plain error messages**: private videos, age limits, missing FFmpeg and
  network errors are shown in simple words.
- **Right-click edit menu**: undo, redo, cut, copy, paste, delete and select
  all work in every text field, including paste from other apps.
- **Automatic migration**: old `dark` / `light` theme names become `green` /
  `amber`, so an old profile keeps working.

## Screenshots

### Home

The input line, the format pills and the job queue.

| Green phosphor | Amber phosphor |
| --- | --- |
| ![home green](docs/screenshots/home-green.png) | ![home amber](docs/screenshots/home-amber.png) |

The empty queue shows a short hint instead of an empty table:

![empty queue](docs/screenshots/home-empty.png)

### History

Every finished job, newest first. Type in the search box to filter the list.
Double-click a row to open the saved folder.

| Green phosphor | Amber phosphor |
| --- | --- |
| ![history green](docs/screenshots/history-green.png) | ![history amber](docs/screenshots/history-amber.png) |

### Settings

The settings page looks like a config file, `/etc/ytgrab.conf`.

![settings green](docs/screenshots/settings-green.png)

### About

The about page looks like a `man` page and has an ASCII banner.

| Green phosphor | Amber phosphor |
| --- | --- |
| ![about green](docs/screenshots/about-green.png) | ![about amber](docs/screenshots/about-amber.png) |

## Requirements

| Item | Why you need it |
| --- | --- |
| Python 3.9 or newer | Runs the app. |
| PyQt5 | Draws the window. |
| yt-dlp | Finds and downloads the video. |
| FFmpeg | Merges 1080p/720p video with audio, and makes MP3 files. |

Install FFmpeg with your package manager:

```bash
# Fedora
sudo dnf install ffmpeg

# Debian / Ubuntu
sudo apt install ffmpeg

# Arch
sudo pacman -S ffmpeg

# Windows (winget)
winget install ffmpeg

# macOS (Homebrew)
brew install ffmpeg
```

## Install and run

Download or copy the project folder, then:

```bash
cd ytgrab
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On Windows, use `.venv\Scripts\activate` in place of the `source` line above.

`requirements.txt` has two packages:

```
PyQt5>=5.15.9
yt-dlp>=2025.1.1
```

## Use YTGrab

1. Paste a YouTube video or playlist link into the `$ ytgrab` line.
   Use `ctrl+v` or the right-click menu.
2. Pick a format: `720p`, `1080p` or `mp3`.
3. Press **Enter** or click **exec**. The job goes into the queue.
4. Watch the row. The bar shows progress, and the file goes to the save
   folder when the job ends.

### Queue rows

Each row shows the title, format, status, progress, speed, time left and the
row actions that fit the state:

| Action | What it does |
| --- | --- |
| `[x]` | Cancel a running or queued job. |
| `[r]` | Retry a failed, cancelled or finished job. |
| `dir` | Open the folder that holds the file. |
| `rm` | Remove the row from the list. It does not delete the file. |

Right-click a row for the same actions plus `info`, which shows the title, URL,
format, size and error text.

### Playlists

Paste a link that contains a `list=` value. YTGrab reads the playlist, then
queues every video in it with the format you picked. A long playlist adds one
row per video, so the queue fills quickly.

### History

The history page lists every job that ended, including failed jobs. Use the
search box to filter by title or URL. `dir` opens the selected file's folder
and `rm all` clears the history. Double-click a row to open its folder.

## Settings

All settings are on the settings page. A change is saved at once to the config
file.

| Key | Values | Notes |
| --- | --- | --- |
| `dir:` | any folder | Save folder for new jobs. |
| `fmt:` | `720p`, `1080p`, `mp3` | Default format at startup. The home selector always wins. |
| `jobs:` | 1 to 8 | Number of jobs that run at the same time. |
| `phosphor:` | `green`, `amber` | Theme. Changes at once. |
| `scale:` | `90`, `100`, `115`, `130` | Interface size in percent. Takes effect after a restart. |

The window size follows the scale. YTGrab never makes the window larger than
the screen.

## Keyboard and mouse

| Input | Action |
| --- | --- |
| `Enter` in the URL line | Add the link to the queue. |
| `ctrl+v` | Paste a link from the clipboard. |
| Right-click in a text field | Undo, redo, cut, copy, paste, delete, select all. |
| Right-click a queue row | Row actions and job details. |
| Double-click a history row | Open the saved folder. |

## Where YTGrab keeps data

YTGrab writes two files to `~/.ytgrab/`:

| File | Content |
| --- | --- |
| `config.json` | Settings: folder, format, job limit, theme, scale. |
| `history.json` | Last 500 jobs (finished, failed or cancelled). |

Example `config.json`:

```json
{
  "download_dir": "/home/you/Videos/YTGrab",
  "default_format": "1080p",
  "max_concurrent": 3,
  "theme": "green",
  "ui_scale": 100
}
```

Set the `YTGRAB_HOME` environment variable to use a different folder:

```bash
YTGRAB_HOME=/tmp/ytgrab-profile python main.py
```

This is also how the tests stay separate from your real profile.

## How downloads work

1. A worker thread asks yt-dlp for the video title and length.
2. yt-dlp downloads the video and audio streams into `.part` files.
3. For 720p and 1080p, FFmpeg merges the two streams into one MP4 file and
   adds the metadata.
4. For MP3, FFmpeg extracts the audio and writes a VBR MP3 file.
5. The item moves to the history when the file is complete.

Files are named `<title> [<video id>].mp4` or `.mp3`. The app uses safe file
names on Windows too. If a transfer stops, run the job again: yt-dlp keeps the
`.part` file and resumes.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| A download fails after a YouTube change | Update yt-dlp: `pip install -U yt-dlp`. |
| `This format requires FFmpeg` | Install FFmpeg and start YTGrab again. |
| `This video is private` or `Members-only video` | The account cannot watch this video. Use a link you can open in a browser. |
| `YouTube is asking to sign in` | Try again later, or use cookies with yt-dlp. |
| `YouTube throttled the transfer` | Wait a few minutes, then use `[r]` to retry. |
| The text is too small or too large | Change `scale:` in settings, then restart. |
| Paste from another app does nothing | Update YTGrab: newer versions read the clipboard before the menu opens. |

## Project structure

```
ytgrab/
├── main.py                  # entrypoint: builds the window, starts the app
├── requirements.txt
├── docs/screenshots/        # images used by this README
├── ytgrab/
│   ├── __init__.py          # version string
│   ├── models.py            # DownloadItem, Format, Status, humanizers
│   ├── config.py            # saved settings and theme migration
│   ├── history.py           # history file (JSON, capped at 500 entries)
│   ├── paths.py             # config/history locations, YTGRAB_HOME
│   ├── engine.py            # yt-dlp options, probe, progress parsing
│   ├── worker.py            # one QThread per active download
│   ├── queue_manager.py     # queue, concurrency limit, history writes
│   ├── playlist.py          # playlist detection and expansion
│   └── ui/
│       ├── main_window.py   # sidebar, pages, queue table, status bar
│       ├── sidebar.py       # menu, blinking cursor, theme button
│       ├── theme.py         # phosphor palettes and the stylesheet
│       ├── widgets.py       # pills, chips, toast, edit menu
│       ├── cells.py         # ASCII bars, row actions, table style
│       ├── history_page.py  # searchable job history
│       ├── settings_page.py # settings as /etc/ytgrab.conf
│       ├── about_page.py    # man page and banner
│       ├── probe.py         # background metadata thread
│       ├── anim.py          # small opacity fade
│       └── icon.py          # window icon, drawn with QPainter
└── tests/
    ├── conftest.py
    ├── test_core.py         # engine, config, models, queue logic
    ├── test_ui.py           # widget behaviour (offscreen)
    └── test_worker_e2e.py   # worker run with a fake yt-dlp
```

## Testing

The tests run without a screen.

```bash
pip install pytest
python -m pytest tests/ -v
```

`tests/conftest.py` sets a temporary `YTGRAB_HOME`, so a test run never
touches your config or history.

## Version

`ytgrab 1.1.1`. The version string is in `ytgrab/__init__.py` and it appears
in the sidebar and on the about page.

## Notes

- YouTube changes its site from time to time. If downloads start to fail,
  update yt-dlp first.
- Download only content that you own or that the owner allows you to reuse.
  You are responsible for the YouTube Terms of Service.
- YTGrab does not collect data and does not send anything except the requests
  yt-dlp makes to YouTube.
