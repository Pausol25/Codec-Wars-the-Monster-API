"""Use the frontend like a person would, in a headless browser, and take screenshots
(P2 exercise 6).

1. Upload a video, choose AV1, follow the progress, and check that the result plays.
2. The same with the ladder: the HLS player inside the page must play it.
3. A file that is not a video must end in "K.O." with the API's message.
4. H.265: the page must say when the browser cannot play it. Brave on this computer can,
   so the script then pretends to be a browser that cannot (canPlayType answers "").

    python scripts/frontend_demo.py media/bbb_20s.mp4 screenshots

Needs `docker compose up` (frontend at 127.0.0.1:8080) and `pip install websockets`.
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

from record_player import PORT, Browser, find_browser

FRONTEND = "http://127.0.0.1:8080"
WIDTH, HEIGHT = 1100, 900


class Page(Browser):
    async def screenshot(self, path):
        result = await self.call("Page.captureScreenshot", format="png",
                                 captureBeyondViewport=True)
        with open(path, "wb") as f:
            f.write(base64.b64decode(result["data"]))
        print("  screenshot:", path)

    async def until(self, expression, seconds=120):
        """Wait until the JavaScript expression is true. Returns its value."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = await self.evaluate(expression)
            if value:
                return value
            await asyncio.sleep(0.25)
        raise TimeoutError(expression)

    async def text(self, element_id):
        return await self.evaluate(f"document.getElementById('{element_id}').textContent")

    async def choose_file(self, path):
        document = await self.call("DOM.getDocument")
        node = await self.call("DOM.querySelector", nodeId=document["root"]["nodeId"],
                               selector="#file")
        await self.call("DOM.setFileInputFiles", nodeId=node["nodeId"],
                        files=[os.path.abspath(path)])

    async def play(self, path, mode, bitrate=None):
        """Fill the first screen and press start."""
        await self.evaluate("document.getElementById('again').click()")
        await self.choose_file(path)
        await self.evaluate(f"document.querySelector('input[value=\"{mode}\"]').click()")
        if bitrate:
            await self.evaluate(f"(b => {{ b.value = {bitrate}; b.dispatchEvent(new Event("
                                f"'input')) }})(document.getElementById('bitrate'))")

    async def start(self):
        await self.evaluate("document.getElementById('start').click()")


async def run(socket_url, video, folder):
    async with websockets.connect(socket_url, max_size=None) as socket:
        page = Page(socket)
        await page.call("Page.enable")
        await page.call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT,
                        deviceScaleFactor=1, mobile=False)
        await page.call("Page.navigate", url=FRONTEND)
        await page.wait_for("Page.loadEventFired")
        await page.evaluate("document.fonts.ready.then(() => true)")

        print("1. AV1")
        await page.play(video, "av1", bitrate=1000)
        await page.screenshot(os.path.join(folder, "ex6_setup.png"))
        await page.start()
        # A moment in the middle of the encode, for the screenshot of the progress bar
        await page.until("!document.getElementById('fight').hidden && "
                         "parseInt(document.getElementById('percent').textContent) >= 40 && "
                         "document.getElementById('phase').textContent.includes('encoding')")
        await page.screenshot(os.path.join(folder, "ex6_progress.png"))
        await page.until("!document.getElementById('result').hidden")
        print("  ", await page.text("result-title"), "-", await page.text("result-summary"))
        size = await page.until("(v => { v.play(); return v.currentTime > 1 && "
                                "[v.videoWidth, v.videoHeight] })(document.getElementById('video'))",
                                seconds=20)
        print("   the video plays:", size, "| error shown:", repr(await page.text("play-error")))
        await page.evaluate("document.getElementById('video').pause()")
        await page.screenshot(os.path.join(folder, "ex6_result_av1.png"))

        print("2. Ladder")
        await page.play(video, "ladder")
        await page.start()
        await page.until("!document.getElementById('result').hidden", seconds=180)
        print("  ", await page.text("result-title"), "-", await page.text("result-summary"))
        player = "document.getElementById('player').contentDocument"
        level = await page.until(f"{player} && {player}.getElementById('video') && "
                                 f"{player}.getElementById('video').currentTime > 2 && "
                                 f"{player}.getElementById('level').textContent")
        rows = await page.evaluate("document.querySelectorAll('#renditions tbody tr').length")
        print(f"   the player plays {level}; {rows} renditions in the table")
        await page.screenshot(os.path.join(folder, "ex6_result_ladder.png"))

        print("3. Not a video")
        not_video = os.path.join(tempfile.mkdtemp(), "notes.txt")
        with open(not_video, "w") as f:
            f.write("this is not a video\n")
        await page.play(not_video, "vp8")
        await page.start()
        await page.until("!document.getElementById('result').hidden")
        print("  ", await page.text("result-title"), "-", await page.text("result-summary"))

        print("4. H.265")
        await page.play(video, "h265", bitrate=1000)
        await page.start()
        await page.until("!document.getElementById('result').hidden", seconds=180)
        print("  ", await page.text("result-title"), "-", await page.text("result-summary"))
        print("   can this browser play it:", await page.evaluate(
            "document.getElementById('video').canPlayType('video/mp4; codecs=\"hvc1.1.6.L120.90\"')"
            " || 'no'"), "| message:", repr(await page.text("play-error")))
        await page.evaluate("HTMLMediaElement.prototype.canPlayType = () => ''")
        await page.play(video, "h265", bitrate=1000)
        await page.start()
        await page.until("!document.getElementById('result').hidden", seconds=180)
        print("   pretending that it cannot:", repr(await page.text("play-error")))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video")
    parser.add_argument("folder", help="where to save the screenshots")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    profile = tempfile.mkdtemp(prefix="frontend_profile_")
    browser = subprocess.Popen([
        find_browser(), "--headless=new", f"--remote-debugging-port={PORT}",
        f"--user-data-dir={profile}", f"--window-size={WIDTH},{HEIGHT}", "--hide-scrollbars",
        "--autoplay-policy=no-user-gesture-required", "--no-first-run", "--mute-audio",
        "about:blank"])
    try:
        for _ in range(50):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.2)
        socket_url = next(tab for tab in tabs if tab["type"] == "page")["webSocketDebuggerUrl"]
        asyncio.run(run(socket_url, args.video, args.folder))
    finally:
        browser.terminate()
        browser.wait()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
