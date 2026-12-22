"""Record the HLS player while the network gets slower and faster again (P2 exercise 5).

The player is opened in a headless Chromium browser (Brave, Chrome or Edge). The browser
limits its own network, first to a good speed and then to a slow one, and the player
chooses the quality by itself: nothing in the page is forced. The frames are joined into a GIF with FFmpeg.

    python scripts/record_player.py <job id> screenshots/ex5_quality_switching.gif

Needs the API running with a job made with hls=true, FFmpeg, and `pip install websockets`.
"""
import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

API = "http://127.0.0.1:8000"
PORT = 9333
BROWSERS = [
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "chromium", "google-chrome",
]
WIDTH, HEIGHT = 1000, 470
# (second of the video when it starts, Mb/s): a good network, and then a slow one.
# No third, fast phase: hls.js is careful when it goes up again, and with the small
# segments of 360p its estimate rose only 0.2 Mb/s every 2 s, too slow for this clip
PHASES = [(0, 15), (8, 1.5)]
STOP_AT = 20  # second of the video
# Text added to the recording (not part of the player) so the GIF says what changed
CAPTION = """
(() => {{
  let box = document.getElementById('recording-caption');
  if (!box) {{
    box = document.createElement('div');
    box.id = 'recording-caption';
    box.style.cssText = 'position:fixed;top:14px;right:20px;padding:6px 12px;border-radius:4px;'
      + 'font:600 16px system-ui;color:#fff';
    document.body.appendChild(box);
  }}
  box.textContent = 'Network limited by the browser: {mbps} Mb/s';
  box.style.background = {slow} ? '#b00020' : '#191919';
}})()
"""


def find_browser():
    for path in BROWSERS:
        if os.path.isfile(path) or shutil.which(path):
            return path
    raise SystemExit("No Chromium browser found")


class Browser:
    """The few DevTools protocol commands this script needs."""

    def __init__(self, socket):
        self.socket = socket
        self.next_id = 0
        self.frames = []        # (seconds, jpeg bytes)

    async def call(self, method, **params):
        self.next_id += 1
        await self.socket.send(json.dumps({"id": self.next_id, "method": method,
                                           "params": params}))
        while True:
            message = json.loads(await self.socket.recv())
            if message.get("method") == "Page.screencastFrame":
                await self.keep_frame(message["params"])
            elif message.get("id") == self.next_id:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message.get("result", {})

    async def wait_for(self, event):
        while True:
            message = json.loads(await self.socket.recv())
            if message.get("method") == event:
                return

    async def keep_frame(self, frame):
        self.frames.append((frame["metadata"]["timestamp"], base64.b64decode(frame["data"])))
        # Without this answer the browser stops sending frames
        await self.socket.send(json.dumps({
            "id": 0, "method": "Page.screencastFrameAck",
            "params": {"sessionId": frame["sessionId"]}}))

    async def evaluate(self, expression):
        result = await self.call("Runtime.evaluate", expression=expression, returnByValue=True)
        return result["result"].get("value")

    async def network(self, mbps):
        await self.call("Network.emulateNetworkConditions", offline=False, latency=40,
                        downloadThroughput=mbps * 1e6 / 8, uploadThroughput=mbps * 1e6 / 8)
        await self.evaluate(CAPTION.format(mbps=f"{mbps:g}", slow=str(mbps < 5).lower()))


async def record(socket_url, url):
    async with websockets.connect(socket_url, max_size=None) as socket:
        browser = Browser(socket)
        await browser.call("Network.enable")
        await browser.call("Page.enable")
        await browser.call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT,
                           deviceScaleFactor=1, mobile=False)
        await browser.call("Page.navigate", url=url)
        await browser.wait_for("Page.loadEventFired")
        await browser.network(PHASES[0][1])
        await browser.call("Page.startScreencast", format="jpeg", quality=85,
                           maxWidth=WIDTH, maxHeight=HEIGHT)
        phase = 0
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            state = await browser.evaluate(
                "({time: document.getElementById('video').currentTime,"
                " ended: document.getElementById('video').ended})")
            if state and (state["ended"] or state["time"] >= STOP_AT):
                break
            if phase + 1 < len(PHASES) and state and state["time"] >= PHASES[phase + 1][0]:
                phase += 1
                await browser.network(PHASES[phase][1])
            await browser.call("Runtime.evaluate", expression="1")  # collects frames
            await asyncio.sleep(0.1)
        await asyncio.sleep(1)  # the last picture
        await browser.call("Runtime.evaluate", expression="1")
        changes = await browser.evaluate(
            "[...document.querySelectorAll('#changes li')].map(li => li.textContent).reverse()")
        await browser.call("Page.stopScreencast")
        return browser.frames, changes


def make_gif(frames, output, folder):
    # Each picture lasts until the next one: the browser only sends a frame when the page changes
    lines = ["ffconcat version 1.0"]
    for number, (timestamp, jpeg) in enumerate(frames):
        name = os.path.join(folder, f"frame_{number:05d}.jpg")
        with open(name, "wb") as f:
            f.write(jpeg)
        following = frames[number + 1][0] if number + 1 < len(frames) else timestamp + 1
        lines += [f"file '{name}'", f"duration {following - timestamp:.3f}"]
    lines.append(f"file '{name}'")  # the concat format ignores the last duration otherwise
    playlist = os.path.join(folder, "frames.txt")
    with open(playlist, "w") as f:
        f.write("\n".join(lines) + "\n")
    # One palette for the whole GIF, and only the changed pixels are stored again
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-safe", "0", "-f", "concat", "-i", playlist,
        "-vf", "fps=5,scale=720:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];"
               "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
        "-loop", "0", output], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("job", help="id of a ladder job made with hls=true")
    parser.add_argument("output", help="GIF to write")
    args = parser.parse_args()

    profile = tempfile.mkdtemp(prefix="player_profile_")
    browser = subprocess.Popen([
        find_browser(), "--headless=new", f"--remote-debugging-port={PORT}",
        f"--user-data-dir={profile}", f"--window-size={WIDTH},{HEIGHT}",
        "--autoplay-policy=no-user-gesture-required", "--no-first-run", "--mute-audio",
        "--hide-scrollbars",
        "about:blank"])
    try:
        for _ in range(50):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.2)
        socket_url = next(tab for tab in tabs if tab["type"] == "page")["webSocketDebuggerUrl"]
        frames, changes = asyncio.run(record(socket_url, f"{API}/player?job={args.job}"))
    finally:
        browser.terminate()
        browser.wait()
        shutil.rmtree(profile, ignore_errors=True)

    with tempfile.TemporaryDirectory() as folder:
        make_gif(frames, args.output, folder)
    sys.stdout.reconfigure(encoding="utf-8")  # the arrows in the list of changes
    print(f"{len(frames)} frames, {frames[-1][0] - frames[0][0]:.1f} s")
    print("Changes of quality:", *changes, sep="\n  ")
    print(f"{args.output}: {os.path.getsize(args.output) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
