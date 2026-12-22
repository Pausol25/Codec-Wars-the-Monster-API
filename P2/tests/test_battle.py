
"""Tests for the target-size search in services/battle.py."""

import pytest

from services import battle, ffmpeg


class TestCompressToTarget:
    @pytest.mark.parametrize("codec", ["jpeg", "jpeg2000"])
    def test_selects_closest_file_size(self, monkeypatch, codec):
        # Simulated file sizes for the quality values tested.
        sizes = {
            16: 7000,
            24: 4500,
            20: 5100,
            22: 4800,
            21: 4990,
        }

        tested_qualities = []

        def fake_run_job(files, args, output, timeout=None, data_dir=None):
            quality = int(args[args.index("-q:v") + 1])
            tested_qualities.append(quality)
            return b"x" * sizes[quality]

        monkeypatch.setattr(ffmpeg, "run_job", fake_run_job)

        result = battle.compress_to_target(
            b"fake image", codec, target_size=5000
        )

        assert len(result) == 4990
        assert tested_qualities == [16, 24, 20, 22, 21]
