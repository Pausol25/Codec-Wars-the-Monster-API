"""Exercise 3: run the codec comparison on Big Buck Bunny and save the results.

The API must be running (docker compose up). The encodes and the VMAF happen in the
FFmpeg container; this script only asks for them and writes results/codec_wars.csv
and results/codec_wars.json. Then, scripts/plot_codec_wars.py draws the chart.

    python scripts/codec_wars.py                      # 1000 kb/s, 20 s, 3 runs
    python scripts/codec_wars.py --bitrate 500 --runs 1
"""
import argparse
import csv
import json
import time
from pathlib import Path

import httpx

P2 = Path(__file__).resolve().parent.parent
RESULTS = P2 / "results"


def run_benchmark(api, video, **settings):
    """Start the job, show its steps and return the report."""
    # 127.0.0.1 and not localhost: see "How to run it" in the README
    with httpx.Client(base_url=api, timeout=60) as client:
        with open(video, "rb") as f:
            response = client.post("/video/codec-wars", files={"file": f}, data=settings)
        response.raise_for_status()
        job, step = response.json(), None
        while job["status"] in ("queued", "running"):
            time.sleep(1)
            job = client.get(f"/jobs/{job['id']}").json()
            if job["step"] != step:
                step = job["step"]
                print(step, flush=True)
        if job["status"] == "error":
            raise SystemExit(f"The benchmark failed: {job['error']}")
        return client.get(job["result_url"]).json()


def save(report):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "codec_wars.json").write_text(json.dumps(report, indent=2) + "\n")
    # The CSV has one row per codec. Settings and environment are in the JSON.
    columns = [name for name in report["results"][0] if name != "all_seconds"]
    with open(RESULTS / "codec_wars.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(report["results"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", default=P2 / "media" / "bbb.mp4")
    parser.add_argument("--bitrate", type=int, default=1000, help="kb/s")
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    options = parser.parse_args()

    report = run_benchmark(options.api, options.video, bitrate_kbps=options.bitrate,
                           seconds=options.seconds, runs=options.runs)
    save(report)
    for row in report["results"]:
        print(f"{row['codec']:5} {row['mean_seconds']:7.2f} s  {row['size_bytes'] / 1e6:5.2f} MB  "
              f"{row['real_kbps']:5} kb/s  VMAF {row['vmaf_mean']:.2f}")


if __name__ == "__main__":
    main()
