"""Kodi RunScript: play the 4K HEVC grid, or pass compare for all six clips."""
import re
import sys
import time
from pathlib import Path

import xbmc
import xbmcgui


ROOT = Path(__file__).resolve().parent
HEVC_4K = ("2160p", "HEVC", "grid.mkv")
CLIPS = (
    ("1080p", "H.264", "1080p-h264.mkv"),
    ("1080p", "HEVC", "1080p-hevc.mkv"),
    ("1080p", "AV1", "1080p-av1.mkv"),
    ("2160p", "H.264", "2160p-h264.mkv"),
    HEVC_4K,
    ("2160p", "AV1", "2160p-av1.mkv"),
)


def read(path):
    try:
        return Path(path).read_text(errors="replace").strip() or "unavailable"
    except OSError:
        return "unavailable"


def field(text, key):
    match = re.search(r"\b" + re.escape(key) + r"\s*:?\s*([\w-]+)", text)
    return match[1] if match else "unavailable"


def sample():
    state = read("/sys/class/video/video_state")
    decoder = read("/sys/class/vdec/vdec_status")
    return " ".join((
        "decoder=" + field(decoder, "device name"),
        "hdmi=" + read("/sys/class/display/mode"),
        "axis=[" + read("/sys/class/video/axis") + "]",
        "afbc=" + field(state, "afbc"),
        "double_write=" + field(state, "double_write"),
        "vskip=" + field(state, "vscale_skip_count"),
        "hskip=" + field(state, "hscale_skip_count"),
        "scaler=" + field(state, "VPP_line_in_length_") + "x" + field(state, "pic_in_height"),
        "hphase=" + field(state, "hscale phase step"),
        "vphase=" + field(state, "vscale phase step"),
    ))


class Player(xbmc.Player):
    ended = False
    stopped = False

    def onPlayBackEnded(self):
        self.ended = True

    def onPlayBackStopped(self):
        self.stopped = True

    def onPlayBackError(self):
        self.stopped = True

    def playing(self, clip):
        try:
            return self.isPlayingVideo() and self.getPlayingFile() == clip
        except RuntimeError:
            return False


class Grid(xbmcgui.WindowXML):
    cancelled = False

    def onInit(self):
        self.getControl(20).setLabel(self.title)

    def onAction(self, action):
        if action.getId() in (10, 13, 92):  # Previous menu, Stop, Back
            self.cancelled = True


def play(monitor, clip, title, log):
    player = Player()
    if player.isPlaying():
        return False
    player.play(clip)
    deadline = time.monotonic() + 15
    while not player.playing(clip):
        if player.stopped or time.monotonic() >= deadline or monitor.waitForAbort(0.1):
            return False
    started = time.monotonic()
    if monitor.waitForAbort(3) or not player.playing(clip):
        return False

    window = Grid("Grid.xml", str(ROOT), "Default", "1080i")
    window.title = title
    window.show()
    try:
        next_sample = 8
        while not monitor.waitForAbort(0.2):
            if window.cancelled:
                if player.playing(clip):
                    player.stop()
                return False
            if player.stopped:
                return False
            if player.ended:
                return True
            if not player.playing(clip):
                # The decoder can take several seconds to drain before Kodi signals EOF.
                deadline = time.monotonic() + 15
                while not (player.ended or player.stopped):
                    if window.cancelled or time.monotonic() >= deadline or monitor.waitForAbort(0.1):
                        return False
                return player.ended
            elapsed = time.monotonic() - started
            if next_sample <= 14 and elapsed >= next_sample:
                print(f"{elapsed:.1f}s {sample()}", file=log, flush=True)
                next_sample += 6
        return False
    finally:
        window.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "quick"
    if mode not in ("quick", "compare") or xbmc.Player().isPlaying():
        xbmc.log("Grid test needs an idle player and mode quick or compare", xbmc.LOGWARNING)
        return
    monitor = xbmc.Monitor()
    clips = CLIPS if mode == "compare" else (HEVC_4K,)
    with (ROOT / f"{mode}.txt").open("w", encoding="utf-8") as log:
        version = next((s for s in read("/etc/os-release").splitlines()
                        if s.startswith("PRETTY_NAME=")), "")
        print(time.strftime("%Y-%m-%d %H:%M:%S"), version, file=log)
        for i, (resolution, codec, name) in enumerate(clips, 1):
            if i > 1 and monitor.waitForAbort(2):
                return
            title = f"{i}/{len(clips)}    {resolution}    {codec}"
            print(title, file=log, flush=True)
            if not play(monitor, str(ROOT / name), title, log):
                print("Interrupted", file=log)
                return
        print("Complete", file=log)


main()
