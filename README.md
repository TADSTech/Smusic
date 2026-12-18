# smusic

A small tool for working with audio. Cut a clip out of a track, turn a sung or played melody into a MIDI file, or find a song's tempo. It comes as a terminal app, a command line, and a web page. The project is about 25 KB and has no build step.

## What it does

- **Cut**: trim a track to a start and end time, with optional fade in and out and peak normalization. Exports WAV.
- **Sound to MIDI**: turns a single melody line into a `.mid` file. Works for a voice, a whistle or a flute.
- **BPM**: estimates the tempo.
- **Web only**: drag on the waveform to select a range, play it back, and see the detected notes as a piano roll.
- **TUI only**: a colored waveform strip, and a note list after a MIDI conversion.

## Requirements

- Python 3 (tested on 3.13)
- Python packages: `numpy`, `soundfile`, `textual` (see `requirements.txt`)
- `ffmpeg`, only for formats the Python side cannot read directly, such as m4a and some mp3 files. WAV, FLAC and OGG work without it.
- For the web page: a modern browser and an internet connection. The page loads Pico CSS and Pyodide from a CDN.

## Setup

The tool works in your global Python, so you can skip a virtual environment:

```
pip install -r requirements.txt
```

If you prefer to keep your global Python clean, use a venv:

```
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Run `deactivate` to leave the venv. To remove everything the venv installed, delete the `.venv` folder.

### Installing ffmpeg

Skip this if you only use WAV, FLAC or OGG files.

| System | Command |
| --- | --- |
| Windows | `winget install Gyan.FFmpeg` |
| macOS | `brew install ffmpeg` |
| Debian / Ubuntu | `sudo apt install ffmpeg` |
| Fedora | `sudo dnf install ffmpeg` (needs RPM Fusion enabled) |

Open a new terminal afterwards and check it with `ffmpeg -version`.

## Usage

### Terminal app

```
python smusic.py
```

Type a file path and press Enter to see the waveform. Fill in start, end and fade (in seconds) if you want to cut, then press a button. Press `q` to quit. Output files are written next to the input: `song_cut.wav` and `song.mid`.

### Command line

```
python smusic.py info song.mp3
python smusic.py bpm song.mp3
python smusic.py midi hum.wav -o hum.mid
python smusic.py cut song.mp3 --start 12.5 --end 40 --fade 0.2 --norm -o clip.wav
```

### Web page

```
python smusic.py web --port 8000
```

This starts a local server on `127.0.0.1` and opens your browser. Drop a file onto the page. The cut runs in plain JavaScript. Sound to MIDI and BPM run `core.py` in Pyodide, which is Python compiled to WebAssembly, so your audio never leaves the machine. The first MIDI or BPM click downloads about 10 MB of Pyodide, and the browser caches it after that.

## How it is laid out

| File | Purpose |
| --- | --- |
| `core.py` | Cutting, pitch tracking, MIDI writing, BPM. Uses only numpy, so the same file runs natively and in the browser. |
| `smusic.py` | Command line, terminal app, local web server. |
| `index.html`, `style.css`, `app.js` | The web page. |
| `test_core.py` | Self-check on synthetic audio. Run it with `python test_core.py`. |

## Limits

Sound to MIDI handles one note at a time, so chords and full mixes give wrong results. The BPM figure can be off by a few BPM. See `CONTRIBUTOR.md` for the full list and ideas for improving them.
