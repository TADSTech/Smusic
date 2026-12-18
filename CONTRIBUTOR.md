# Contributor guide

The goal is a small tool with no build step, so changes that add a dependency or a toolchain need a strong reason.

## Ground rules

- `core.py` imports numpy only. It has to keep running inside Pyodide.
- No node modules. The web page uses CDN scripts and plain files.
- Run `python test_core.py` before sending a change. Add a check there when you add logic to `core.py`.

## Known limitations

Pitch and MIDI
- One note at a time. Chords, backing tracks and full mixes are not supported.
- Pitch comes from autocorrelation on 64 ms frames. It can jump an octave on noisy or breathy input, and low notes below about 60 Hz are ignored.
- There is no vibrato smoothing and no pitch-bend output. A wobbly note can split into several short ones, and notes shorter than four frames (about 64 ms) are dropped.
- The note threshold is 5% of the loudest frame. Quiet passages next to loud ones vanish.
- The MIDI file is fixed at 120 BPM with one track and one instrument. The tempo argument exists in `to_midi` but no interface exposes it, and note timing is not quantized to a grid.

BPM
- It assumes a steady tempo between 60 and 200 BPM. Songs with tempo changes, rubato, or very sparse rhythm give poor results.
- The onset grid is 10 ms, so the answer is only accurate to a BPM or two. It can land on half or double the true tempo.

Cutting
- Cuts are placed by time only. There is no snapping to zero crossings or beats, and no crossfade, so clicks are possible when the fade is 0.
- Export is WAV only, in the web page 16-bit.

Web page
- Everything is decoded into memory. Very long files can exhaust the tab.
- The waveform shows channel 0 only, and there is no zoom.
- It needs internet for Pico CSS and Pyodide, and downloads about 10 MB of Pyodide on first use. For offline use, vendor those files and point the page at them.
- I tested the Python side and the terminal app. The page itself has no automated tests.

Terminal app and command line
- Files load fully into memory, and buttons block while a job runs, so large files freeze the screen for a moment.
- There is no playback.
- Formats that libsndfile cannot read need `ffmpeg` installed.
- Only tested on Windows with Python 3.13.

Security
- The web server has no authentication and is meant for `127.0.0.1`. Do not expose it to a network.

## Ideas

- Polyphonic transcription, for example with a constant-Q or harmonic-sum approach.
- A pitch tracker such as pYIN, plus note smoothing and pitch-bend output.
- Beat-grid snapping and a tempo field for MIDI export.
- A waveform zoom, a spectrogram view, and keyboard shortcuts in the web page.
- Playback in the terminal app.
- Tests that drive the web page headlessly.
