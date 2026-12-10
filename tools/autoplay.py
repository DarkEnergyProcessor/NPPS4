import sys  # isort: skip

if sys.platform != "win32":
    raise RuntimeError("Windows only")

import argparse
import asyncio
import ctypes
import ctypes.wintypes
import itertools
import json
import pathlib
import time
import unicodedata

import sqlalchemy.exc

import npps4.db
import npps4.db.live
import npps4.idol

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAP_SECONDS = 0.035
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
MAPVK_VSC_TO_VK_EX = 3
ESCAPE_SCAN = 0x01
CONTROL_KEY = 0x11
KEY_DOWN_STATE = 0x8000
EXE = ("sampleproject.exe", "lovelive.exe")


def normalized(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


async def find_chart(query: str, difficulty: int, asset: str | None) -> tuple[str, pathlib.Path]:
    track_model = npps4.db.live.LiveTrack
    setting_model = npps4.db.live.LiveSetting
    async with npps4.idol.BasicSchoolIdolContext() as context:
        db = context.db.live
        tracks = await db.scalars(sqlalchemy.select(track_model).order_by(track_model.live_track_id))
        matches = []
        for row in tracks:
            track = npps4.db.decrypt_row(db, row)
            if track is not None and any(query in normalized(title) for title in (track.name, track.name_en) if title):
                matches.append(track)
        if not matches:
            raise ValueError("No song matches that title.")
        if len(matches) > 1:
            candidates = "\n".join(
                f"  {track.live_track_id}: {song_label(track.name, track.name_en)}" for track in matches
            )
            raise ValueError(f"Multiple songs match:\n{candidates}")

        track = matches[0]
        label = song_label(track.name, track.name_en)
        rows = await db.scalars(
            sqlalchemy.select(setting_model).where(
                setting_model.live_track_id == track.live_track_id,
                setting_model.difficulty == difficulty,
            )
        )
        assets = sorted(
            {
                setting.notes_setting_asset
                for row in rows
                if (setting := npps4.db.decrypt_row(db, row)) is not None and setting.notes_setting_asset
            }
        )
        if not assets:
            raise ValueError(f"{label} has no chart with difficulty {difficulty}.")
        if asset is None and len(assets) == 1:
            asset = assets[0]
        if asset not in assets:
            candidates = "\n".join(f"  {name}" for name in assets)
            raise ValueError(f"Choose a chart for {label} at difficulty {difficulty} with --chart:\n{candidates}")
        return label, ROOT / "beatmaps" / asset


def song_label(japanese: str, english: str | None) -> str:
    if english and normalized(english) != normalized(japanese):
        return f"{japanese} / {english}"
    return japanese


def chart_events(path: pathlib.Path) -> list[tuple[float, bool, int]]:
    notes = json.loads(path.read_text(encoding="utf-8"))
    if not notes:
        raise ValueError(f"Chart has no notes: {path.name}")

    first = min(note["timing_sec"] for note in notes)
    events = []
    by_lane = sorted(notes, key=lambda note: (note["position"], note["timing_sec"]))
    for position, lane in itertools.groupby(by_lane, key=lambda note: note["position"]):
        if not 1 <= position <= 9:
            raise ValueError(f"Invalid lane {position} in {path.name}")
        sequence = list(lane)
        for index, note in enumerate(sequence):
            start = note["timing_sec"] - first
            effect = note["effect"]
            if effect not in (1, 2, 3, 4):
                raise ValueError(f"Note effect {effect} in {path.name} is unsupported by keyboard autoplay.")
            duration = note["effect_value"] if effect == 3 else TAP_SECONDS
            if index + 1 < len(sequence):
                gap = sequence[index + 1]["timing_sec"] - note["timing_sec"]
                if gap <= 0 or (effect == 3 and duration > gap):
                    raise ValueError(f"Overlapping notes in lane {position} of {path.name}")
                if effect != 3:
                    duration = min(duration, gap / 2)
            if duration <= 0:
                raise ValueError(f"Invalid note duration in {path.name}")
            events.extend(((start, True, position), (start + duration, False, position)))
    # At the same timestamp, release a held lane before pressing it again.
    return sorted(events)


wintypes = ctypes.wintypes


class WindowsInput:
    def __init__(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.enum_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.enum_windows = user32.EnumWindows
        self.enum_windows.argtypes = (self.enum_callback, wintypes.LPARAM)
        self.is_visible = user32.IsWindowVisible
        self.is_visible.argtypes = (wintypes.HWND,)
        self.window_pid = user32.GetWindowThreadProcessId
        self.window_pid.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self.foreground = user32.GetForegroundWindow
        self.foreground.restype = wintypes.HWND
        self.key_state = user32.GetAsyncKeyState
        self.key_state.argtypes = (ctypes.c_int,)
        self.key_state.restype = ctypes.c_short
        self.open_process = kernel32.OpenProcess
        self.open_process.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self.open_process.restype = wintypes.HANDLE
        self.query_image = kernel32.QueryFullProcessImageNameW
        self.query_image.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        self.close_handle = kernel32.CloseHandle
        self.close_handle.argtypes = (wintypes.HANDLE,)
        self.post_message = user32.PostMessageW
        self.post_message.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        self.post_message.restype = wintypes.BOOL
        self.map_virtual_key = user32.MapVirtualKeyW
        self.map_virtual_key.argtypes = (wintypes.UINT, wintypes.UINT)
        self.map_virtual_key.restype = wintypes.UINT

    def find_game(self) -> tuple[int, pathlib.Path]:
        games = []

        @self.enum_callback
        def visit(window: int, _param: int) -> bool:
            if self.is_visible(window):
                pid = wintypes.DWORD()
                self.window_pid(window, ctypes.byref(pid))
                handle = self.open_process(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
                if handle:
                    try:
                        path = ctypes.create_unicode_buffer(32768)
                        size = wintypes.DWORD(len(path))
                        if self.query_image(handle, 0, path, ctypes.byref(size)):
                            executable = pathlib.Path(path.value)
                            if executable.name.lower() in EXE:
                                games.append((window, executable))
                                return False
                    finally:
                        self.close_handle(handle)
            return True

        self.enum_windows(visit, 0)
        if not games:
            raise ValueError("No visible SampleProject.exe window found. Start the game first.")
        return games[0]

    def send(self, window: int, events: list[tuple[int, bool]]) -> int:
        for index, (scan, pressed) in enumerate(events):
            virtual_key = self.map_virtual_key(scan, MAPVK_VSC_TO_VK_EX)
            key_data = 1 | ((scan & 0xFF) << 16)
            if scan > 0xFF:
                key_data |= 1 << 24
            if not pressed:
                key_data |= (1 << 30) | (1 << 31)
            message = WM_KEYDOWN if pressed else WM_KEYUP
            if not self.post_message(window, message, virtual_key, key_data):
                return index
        return len(events)

    def check_playback(self, window: int):
        if self.foreground() == window and self.key_state(CONTROL_KEY) & self.key_state(ord("C")) & KEY_DOWN_STATE:
            raise KeyboardInterrupt

    def send_escape(self, window: int):
        sent = self.send(window, [(ESCAPE_SCAN, True), (ESCAPE_SCAN, False)])
        if sent == 1:
            sent += self.send(window, [(ESCAPE_SCAN, False)])
        if sent != 2:
            print("Could not send the complete Escape keypress.", file=sys.stderr)


# SDL scancode names refer to physical key positions. These are Windows set 1 scan codes.
SCAN_CODES = {
    **dict(zip("1234567890", range(0x02, 0x0C), strict=True)),
    **dict(zip("QWERTYUIOP[]", range(0x10, 0x1C), strict=True)),
    **dict(zip("ASDFGHJKL;'\x60", range(0x1E, 0x2A), strict=True)),
    **dict(zip("ZXCVBNM,./", range(0x2C, 0x36), strict=True)),
    "\\": 0x2B,
    "-": 0x0C,
    "=": 0x0D,
    "SPACE": 0x39,
    "TAB": 0x0F,
    "UP": 0xE048,
    "DOWN": 0xE050,
    "LEFT": 0xE04B,
    "RIGHT": 0xE04D,
}


def lane_keys(executable: pathlib.Path) -> list[int]:
    mapping = json.loads(executable.with_name("distribution_info.json").read_text(encoding="utf-8")).get("keymap")
    if not isinstance(mapping, list) or len(mapping) != 9 or any(not isinstance(key, str) for key in mapping):
        raise ValueError("distribution_info.json must define nine keymap entries.")
    scans = []
    # Playground lists touch points left to right. SIF position 1 is on the right.
    for key in reversed(mapping):
        scan = SCAN_CODES.get(key.upper())
        if scan is None:
            raise ValueError(f"Unsupported keymap entry: {key!r}")
        scans.append(scan)
    if len(set(scans)) != len(scans):
        raise ValueError("distribution_info.json assigns the same key to multiple lanes.")
    return scans


def play(
    windows: WindowsInput,
    window: int,
    scans: list[int],
    events: list[tuple[float, bool, int]],
) -> float:
    held = set()
    started = False
    interrupted = False
    origin = time.perf_counter()
    max_lateness = 0.0
    try:
        for offset, group in itertools.groupby(events, key=lambda event: event[0]):
            positions = [(position, press) for _, press, position in group]
            batch = [(scans[position - 1], press) for position, press in positions]
            deadline = origin + offset
            while (remaining := deadline - time.perf_counter()) > 0:
                windows.check_playback(window)
                time.sleep(min(remaining, 0.02))
            windows.check_playback(window)
            dispatched = time.perf_counter()
            max_lateness = max(max_lateness, dispatched - deadline)
            sent = windows.send(window, batch)
            for (position, _), (scan, press) in zip(positions[:sent], batch[:sent], strict=True):
                if press:
                    held.add(scan)
                    started = True
                else:
                    held.discard(scan)
            for (position, _), (scan, press) in zip(positions[:sent], batch[:sent], strict=True):
                if press:
                    print(
                        f"Press lane {position} (scan {scan:#04x}) | "
                        f"scheduled {offset:.3f} s | dispatched {dispatched - origin:.3f} s",
                        flush=True,
                    )
            if sent != len(batch):
                error = ctypes.WinError(ctypes.get_last_error())
                raise ValueError(f"Posted {sent} of {len(batch)} key messages: {error}")
    except KeyboardInterrupt:
        interrupted = True
        raise
    finally:
        if held:
            releases = [(scan, False) for scan in sorted(held)]
            if windows.send(window, releases) != len(releases):
                print("Some held keys could not be released.", file=sys.stderr)
        if interrupted and started:
            windows.send_escape(window)
    return max_lateness


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Play a local SIF chart through SampleProject.exe/lovelive.exe for testing."
    )
    parser.add_argument("song", help="substring of the English or Japanese song title")
    parser.add_argument("difficulty", type=int, help="numeric difficulty from the Live database")
    parser.add_argument("--chart", help="chart filename when the song has multiple charts at that difficulty")
    args = parser.parse_args()
    query = normalized(args.song.strip())
    if not query or args.difficulty < 1:
        parser.error("provide a song title and a positive difficulty number")

    try:
        title, chart = asyncio.run(find_chart(query, args.difficulty, args.chart))
        events = chart_events(chart)
        windows = WindowsInput()
        window, executable = windows.find_game()
        scans = lane_keys(executable)
        print(f"{title} | Difficulty {args.difficulty} | {chart.name}")
        print(f"Game: {executable}")
        input("Press Enter when the first note should be hit. ")
        lateness = play(windows, window, scans, events)
        print(f"Posted {len(events)} key messages. Maximum dispatch lateness: {lateness * 1000:.1f} ms.")
    except (OSError, ValueError, sqlalchemy.exc.SQLAlchemyError, EOFError) as exc:
        print(f"Autoplay failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAutoplay cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
