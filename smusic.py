"""smusic: cut audio, sound -> MIDI, BPM. TUI, CLI and local web app. Needs numpy, soundfile, textual; ffmpeg optional (mp3/m4a)."""
import argparse, functools, http.server, io, subprocess, webbrowser
from pathlib import Path

import numpy as np
import soundfile as sf

import core

HERE = Path(__file__).parent


def load(path):
    try:
        return sf.read(path, dtype="float32", always_2d=True)
    except Exception:  # formats libsndfile lacks: let ffmpeg decode
        wav = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "wav", "-"],
                             capture_output=True, check=True).stdout
        return sf.read(io.BytesIO(wav), dtype="float32", always_2d=True)


def do_cut(path, start, end, fade, norm, out=None):
    x, sr = load(path)
    out = out or str(Path(path).with_suffix("")) + "_cut.wav"
    sf.write(out, core.cut(x, sr, start, end, fade, norm), sr)
    return f"wrote {out}"


NAMES = "C C# D D# E F F# G G# A A# B".split()
COLORS = ["#ff5fa2", "#c25cff", "#7c5cff", "#4f8bff", "#29d3ff"]


def note_name(n):
    return f"{NAMES[n % 12]}{n // 12 - 1}"


def do_midi(path, out=None):
    x, sr = load(path)
    out = out or str(Path(path).with_suffix(".mid"))
    ns = core.notes(x, sr)
    Path(out).write_bytes(core.to_midi(x, sr))
    head = "\n".join(f"  {note_name(n):<4} {a:6.2f}s - {b:6.2f}s" for a, b, n, _ in ns[:12])
    more = f"\n  ... {len(ns) - 12} more" if len(ns) > 12 else ""
    return f"wrote {out} ({len(ns)} notes)\n{head}{more}"


def do_bpm(path):
    x, sr = load(path)
    return f"{core.bpm(x, sr):.1f} BPM"


def do_info(path):
    x, sr = load(path)
    return f"{len(x) / sr:.2f}s  {sr} Hz  {x.shape[1]} ch  peak {np.abs(x).max():.2f}"


def wavebar(path, width=72):
    """One-line colored waveform: block height = loudness of each slice."""
    from rich.text import Text
    x, _ = load(path)
    m = np.abs(x).max(axis=1)
    p = np.array([c.max() if len(c) else 0 for c in np.array_split(m, width)])
    p = p / max(p.max(), 1e-9)
    t = Text()
    for i, v in enumerate(p):
        t.append("\u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588"[min(7, int(v * 8))], COLORS[i * len(COLORS) // width])
    return t


CSS = """
Screen { background: #14102b; }
Input { border: tall #7c5cff; margin: 0 1; width: 1fr; }
Input:focus { border: tall #29d3ff; }
Horizontal { height: auto; }
Button { margin: 1 1 0 1; min-width: 12; }
#wave { height: 3; margin: 1 2; content-align: center middle; }
#big { height: 3; text-style: bold; color: #29d3ff; content-align: center middle; }
RichLog { border: round #ff5fa2; margin: 1; height: 1fr; }
"""


def tui():
    from textual.app import App
    from textual.containers import Horizontal
    from textual.widgets import Button, Footer, Header, Input, RichLog, Static

    class App_(App):
        TITLE = "smusic"
        SUB_TITLE = "cut / sound to MIDI / BPM"
        CSS = globals()["CSS"]
        BINDINGS = [("q", "quit", "Quit")]

        def compose(self):
            yield Header()
            yield Input(placeholder="audio file path, then press Enter", id="f")
            with Horizontal():
                yield Input(placeholder="start s (0)", id="s")
                yield Input(placeholder="end s (blank = end)", id="e")
                yield Input(placeholder="fade s (0)", id="d")
            with Horizontal():
                for i, var in (("Info", "default"), ("Cut", "primary"), ("Normalized cut", "success"),
                               ("MIDI", "warning"), ("BPM", "error")):
                    yield Button(i, id=i.split()[0].lower(), variant=var)
            yield Static("drop in a file to see its shape", id="wave")
            yield Static("", id="big")
            yield RichLog(wrap=True)
            yield Footer()

        def v(self, i):
            return self.query_one(f"#{i}", Input).value.strip().strip('"')

        def on_input_submitted(self, ev):
            if ev.input.id == "f":
                try: self.query_one("#wave", Static).update(wavebar(self.v("f")))
                except Exception as e: self.query_one(RichLog).write(f"[red]error:[/] {e}")

        def on_button_pressed(self, ev):
            v, log = self.v, self.query_one(RichLog)
            try:
                f, b = v("f"), ev.button.id
                if b == "info": r = do_info(f)
                elif b == "midi": r = do_midi(f)
                elif b == "bpm":
                    r = do_bpm(f); self.query_one("#big", Static).update(r)
                else: r = do_cut(f, float(v("s") or 0), float(v("e")) if v("e") else None,
                                 float(v("d") or 0), b == "normalized")
                log.write(f"[#7cd] {b}[/] {r}")
                self.query_one("#wave", Static).update(wavebar(f))
            except Exception as e:
                log.write(f"[red]error:[/] {e}")

    App_().run()


def web(port):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), h) as s:
        webbrowser.open(f"http://127.0.0.1:{port}/")
        print(f"serving on http://127.0.0.1:{port}  (ctrl+c to stop)")
        try: s.serve_forever()
        except KeyboardInterrupt: pass


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("tui")
    w = sub.add_parser("web"); w.add_argument("--port", type=int, default=8000)
    for n in ("info", "bpm", "midi", "cut"):
        q = sub.add_parser(n); q.add_argument("file")
        if n in ("midi", "cut"): q.add_argument("-o", "--out")
        if n == "cut":
            q.add_argument("--start", type=float, default=0); q.add_argument("--end", type=float)
            q.add_argument("--fade", type=float, default=0); q.add_argument("--norm", action="store_true")
    a = p.parse_args()
    if a.cmd == "web": web(a.port)
    elif a.cmd in (None, "tui"): tui()
    elif a.cmd == "cut": print(do_cut(a.file, a.start, a.end, a.fade, a.norm, a.out))
    elif a.cmd == "midi": print(do_midi(a.file, a.out))
    else: print({"info": do_info, "bpm": do_bpm}[a.cmd](a.file))


if __name__ == "__main__":
    main()
