"""Capture Harbor native frames in isolated Pebble QEMU processes (one private flash per target).

Run with the pebble-tool interpreter:
  /Users/danielbally/.local/share/uv/tools/pebble-tool/bin/python execution/capture_native.py [targets...]
Needs .tmp/native/fixture.pbw from `python3 execution/build.py --fixture`.
Never touches the shared SDK emulator flash; only terminates the QEMU it started.
"""
import atexit
import bz2
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

import png
import serial
from libpebble2.communication import PebbleConnection
from libpebble2.communication.transports.qemu import QemuTransport
from libpebble2.services.appmessage import AppMessageService, Int32
from libpebble2.services.screenshot import Screenshot
from pebble_tool import wait_for_cleanup
from pebble_tool.commands.install import ToolAppInstaller
from pebble_tool.commands.screenshot import ScreenshotCommand

atexit.unregister(wait_for_cleanup)  # capture never writes SDK preferences

ROOT = Path(__file__).resolve().parents[1]
SDK = Path.home() / 'Library/Application Support/Pebble SDK/SDKs/4.33.1'
PBW = ROOT / '.tmp/native/fixture.pbw'
KEYS = json.loads((ROOT / '.tmp/message_keys.json').read_text())
PACKAGE = json.loads((ROOT / 'watchface/package.json').read_text())
UUID_VALUE = UUID(PACKAGE['pebble']['uuid'])
VERSION = PACKAGE['version']
OUT = ROOT / 'media/native'
WORK = ROOT / '.tmp/native'
FIXTURE_STEPS = 20001
DAY = datetime(2026, 12, 6, 10, 42)
NIGHT = datetime(2026, 12, 6, 21, 42)
AFTERNOON = datetime(2026, 12, 6, 15, 42)  # 24-hour clock differs from 12-hour
TARGETS = {
    'emery': ('pebble-emery', 'cortex-m33', 'mtd'),
    'gabbro': ('pebble-gabbro', 'cortex-m33', 'mtd'),
    'chalk': ('pebble-s4-bb', 'cortex-m4', 'spi'),
    'basalt': ('pebble-snowy-bb', 'cortex-m4', 'spi'),
    'diorite': ('pebble-silk-bb', 'cortex-m4', 'legacy-mtd'),
    'flint': ('pebble-flint', 'cortex-m4', 'mtd'),
    'aplite': ('pebble-bb2', 'cortex-m3', 'legacy-mtd'),
}
CLEAR, CLOUD, FOG, RAIN, SNOW, STORM = range(6)
DRY, ENDS, STARTS, ALL = range(4)


def pack(celsius, day, kind):
    return round(celsius * 10) * 16 + (8 if day else 0) + kind


def f2c(f):
    return (f - 32) * 5 / 9


def weather(at, now_kind, kinds, temps_f, day=True, rain=DRY, rain_at=None, snow=False):
    """Weather AppMessage with the same keys pkjs sends. temps_f: six slot temps (°F)."""
    stamp = int(at.timestamp())
    hour_at = (stamp // 3600 + 1) * 3600
    temps = [f2c(t) for t in temps_f] + [f2c(temps_f[-1])] * 3
    kinds = list(kinds) + [kinds[-1]] * 3
    msg = {'WX_AT': stamp, 'WX_NOW': pack(temps[0], day, now_kind), 'WX_HOUR_AT': hour_at,
           'WX_RAIN': rain + (4 if snow else 0), 'WX_RAIN_AT': int(rain_at.timestamp()) if rain_at else stamp + 6 * 3600}
    for i in range(8):
        msg[f'WX_H{i}'] = pack(temps[i + 1], day, kinds[i + 1])
    return msg


CONCEPT_TEMPS = [54, 55, 56, 57, 59, 60]
CONCEPT_KINDS = [RAIN, RAIN, CLOUD, CLOUD, CLEAR, CLEAR]
STATES = {
    'day-rain': (DAY, weather(DAY, RAIN, CONCEPT_KINDS, CONCEPT_TEMPS, rain=ENDS, rain_at=DAY + timedelta(minutes=48))),
    'day-clear': (DAY, weather(DAY, CLEAR, [CLEAR] * 6, [61, 63, 65, 66, 66, 65])),
    'night-clear': (NIGHT, weather(NIGHT, CLEAR, [CLEAR] * 6, [48, 47, 46, 45, 44, 44], day=False)),
    'day-snow': (DAY, weather(DAY, SNOW, [SNOW, SNOW, SNOW, CLOUD, CLOUD, CLOUD], [29, 30, 31, 31, 32, 31],
                              rain=ENDS, rain_at=DAY + timedelta(hours=2, minutes=3), snow=True)),
}
EXTRA = {  # all remaining scene states, emery only, for the contact sheet
    'day-cloudy': (DAY, weather(DAY, CLOUD, [CLOUD] * 6, [58, 59, 60, 60, 61, 60])),
    'day-fog': (DAY, weather(DAY, FOG, [FOG, FOG, CLOUD, CLOUD, CLEAR, CLEAR], [47, 48, 50, 52, 54, 55])),
    'day-storm': (DAY, weather(DAY, STORM, [STORM, STORM, RAIN, RAIN, CLOUD, CLOUD], [71, 70, 68, 67, 67, 66],
                               rain=ENDS, rain_at=DAY + timedelta(hours=3, minutes=15))),
    'night-cloudy': (NIGHT, weather(NIGHT, CLOUD, [CLOUD] * 6, [50, 49, 49, 48, 48, 47], day=False)),
    'night-fog': (NIGHT, weather(NIGHT, FOG, [FOG] * 6, [44, 44, 43, 43, 42, 42], day=False)),
    'night-rain': (NIGHT, weather(NIGHT, RAIN, [RAIN] * 6, [52, 52, 51, 51, 50, 50], day=False,
                                  rain=ALL, rain_at=NIGHT)),
    'night-snow': (NIGHT, weather(NIGHT, SNOW, [SNOW] * 6, [27, 27, 26, 26, 25, 25], day=False,
                                  rain=ALL, rain_at=NIGHT, snow=True)),
    'night-storm': (NIGHT, weather(NIGHT, STORM, [STORM, RAIN, RAIN, CLOUD, CLOUD, CLOUD], [66, 65, 64, 63, 62, 62],
                                   day=False, rain=ENDS, rain_at=NIGHT + timedelta(hours=2, minutes=45))),
    'day-rain-later': (DAY, weather(DAY, CLOUD, [CLOUD, CLOUD, RAIN, RAIN, RAIN, CLOUD], [58, 58, 57, 56, 56, 57],
                                    rain=STARTS, rain_at=DAY + timedelta(hours=1, minutes=48))),
}


class Stream:
    def __init__(self, process):
        self.process = process

    def recv(self, count):
        return self.process.stdout.read1(count)

    def send(self, data):
        self.process.stdin.write(data)
        self.process.stdin.flush()


class SerialStream:
    def __init__(self, device):
        self.port = serial.Serial(device, 115200, timeout=None)

    def recv(self, count):
        first = self.port.read(1)
        return first + self.port.read(min(self.port.in_waiting, count - 1))

    def send(self, data):
        self.port.write(data)


def capture(platform, extra=False, production=False):
    machine, cpu, flash_type = TARGETS[platform]
    firmware = SDK / 'sdk-core/pebble' / platform / 'qemu'
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    flash = WORK / f'{platform}.bin'
    flash.write_bytes(bz2.decompress((firmware / 'qemu_spi_flash.bin.bz2').read_bytes()))
    flash_args = {
        'mtd': ['-drive', f'if=mtd,format=raw,file={flash}'],
        'legacy-mtd': ['-mtdblock', str(flash)],
        'spi': ['-drive', f'if=none,id=spi-flash,format=raw,file={flash}'],
    }
    cmd = [str(SDK / 'toolchain/bin/qemu-pebble'), '-display', 'none', '-monitor', 'none',
           '-rtc', 'base=localtime', '-serial', 'null', '-serial', 'pty' if platform == 'aplite' else 'stdio',
           '-serial', 'null', '-kernel', str(firmware / 'qemu_micro_flash.bin'), '-machine', machine, '-cpu', cpu,
           *flash_args[flash_type], '-audio', 'driver=none,id=audio0']
    with (WORK / f'{platform}.log').open('wb') as log, subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
        env={**os.environ, 'DYLD_LIBRARY_PATH': str(SDK / 'toolchain/lib')},
    ) as proc:
        try:
            time.sleep(7 if platform == 'aplite' else 2)
            if proc.poll() is not None:
                raise RuntimeError(f'QEMU exited for {platform}; see {log.name}')
            transport = Stream(proc)
            if platform == 'aplite':
                startup = Path(log.name).read_text(errors='replace')
                candidates = re.findall(r'/dev/ttys?[0-9A-Za-z]+', startup)
                if not candidates:
                    startup = proc.stdout.readline().decode(errors='replace')
                    candidates = re.findall(r'/dev/ttys?[0-9A-Za-z]+', startup)
                transport = SerialStream(candidates[0])
            pebble = PebbleConnection(QemuTransport(socket=transport))
            pebble.run_async()
            print(f'{platform}: connected', flush=True)
            ScreenshotCommand._set_time(pebble, DAY)
            pbw = ROOT / f'dist/Harbor-{VERSION}.pbw' if production else PBW
            installer = ToolAppInstaller(pebble, str(pbw), quiet=True)
            installer.install()
            time.sleep(1.5)
            service = AppMessageService(pebble)
            if production:
                # Production boot on a fresh flash: no phone, so the face must show its offline state.
                frame_rows = Screenshot(pebble).grab_image()
                formatting = ScreenshotCommand()
                formatting.pebble = pebble
                png.from_array(formatting._roundify(frame_rows), mode='RGBA;8').save(
                    str(OUT / f'{platform}_production-boot.png'))
                print(f'{platform}: production PBW installed and drew a frame', flush=True)
                return

            def send(values):
                tuples = {}
                for key, value in values.items():
                    tuples[KEYS[key] if isinstance(key, str) else key] = Int32(value)
                service.send_message(UUID_VALUE, tuples)
                time.sleep(0.6)

            def frame(name):
                rows = Screenshot(pebble).grab_image()
                formatting = ScreenshotCommand()
                formatting.pebble = pebble
                png.from_array(formatting._roundify(rows), mode='RGBA;8').save(str(OUT / f'{platform}_{name}.png'))
                return tuple(bytes(row) for row in rows)

            def set_time(when):
                ScreenshotCommand._set_time(pebble, when)
                time.sleep(1.2)  # the time packet lands after a following AppMessage otherwise

            def state(name, when, message):
                set_time(when)
                send({FIXTURE_STEPS: 6214})
                send(message)
                return frame(name)

            frames = {}
            for name, (when, message) in STATES.items():
                frames[name] = state(name, *STATES[name])
            if extra:
                for name, (when, message) in EXTRA.items():
                    frames[name] = state(name, when, message)
            # Offline: the last weather is now 3 hours old, so the face must drop the numbers.
            set_time(DAY + timedelta(hours=3))
            send({FIXTURE_STEPS: 6214})
            frames['offline'] = frame('offline')
            # Weather off in settings.
            set_time(DAY)
            send({'WEATHER': 0})
            frames['weather-off'] = frame('weather-off')
            send({'WEATHER': 1})
            # °C, 24-hour clock and a date format (YYYY-MM-DD) over the concept weather.
            send({'UNITS': 1, 'CLOCK': 1, 'DATE': 1})
            frames['metric'] = state('metric-24h-date', AFTERNOON, weather(
                AFTERNOON, RAIN, CONCEPT_KINDS, CONCEPT_TEMPS, rain=ENDS, rain_at=AFTERNOON + timedelta(minutes=48)))
            # The other two date formats over the same weather.
            send({'DATE': 2})
            frames['date-mdy'] = frame('metric-24h-mdy')
            send({'DATE': 3})
            frames['date-dmy'] = frame('metric-24h-dmy')
            assert len(set(frames.values())) == len(frames), f'{platform}: duplicate frames among states'
            # Reinstall: settings and weather must come back from persistent storage.
            service.shutdown()
            installer = ToolAppInstaller(pebble, str(PBW), quiet=True)
            installer.install()
            time.sleep(1.5)
            service = AppMessageService(pebble)
            set_time(AFTERNOON)
            send({FIXTURE_STEPS: 6214})
            restored = frame('restored')
            assert restored == frames['date-dmy'], f'{platform}: settings did not survive reinstall'
            print(f'{platform}: {len(frames)} distinct states, reinstall restored settings', flush=True)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            flash.unlink(missing_ok=True)


def main():
    def timed_out(signum, frame):
        raise TimeoutError('emulator capture exceeded 300 seconds')
    signal.signal(signal.SIGALRM, timed_out)
    failures = []
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    production = '--production' in sys.argv
    every_scene = '--all-scenes' in sys.argv  # store media: all 12 scenes on every target
    for target in args or TARGETS:
        signal.alarm(300)
        try:
            capture(target, extra=(target == 'emery' or every_scene) and not production, production=production)
        except Exception as error:  # report and continue with the next target
            failures.append(target)
            print(f'{target}: FAILED {error!r}', flush=True)
        finally:
            signal.alarm(0)
    if failures:
        sys.exit(f'failed: {", ".join(failures)}')


if __name__ == '__main__':
    main()
