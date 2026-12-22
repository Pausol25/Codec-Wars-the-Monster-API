| Codec | Encoder | Preset | Passes | Bitrate | Time | Size | VMAF |
|---|---|---|---|---|---|---|---|
| VP8 | `libvpx` | `-deadline good -cpu-used 4` | 2 | 1080 kb/s | 29.89 ± 1.47 s | 2.70 MB | 72.00 |
| VP9 | `libvpx-vp9` | `-deadline good -cpu-used 4` | 2 | 927 kb/s | 62.23 ± 4.12 s | 2.32 MB | 89.61 |
| H.265 | `libx265` | `-preset medium` | 1 | 1279 kb/s | 16.83 ± 1.36 s | 3.20 MB | 89.39 |
| AV1 | `libsvtav1` | `-preset 8` | 1 | 1012 kb/s | 10.87 ± 0.73 s | 2.53 MB | 91.49 |
