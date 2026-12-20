# Vertical stretching and cropping of 4K HEVC and AV1 in Kodi video windows

On the Homatics Box R 4K Plus, switching 4K HEVC or AV1 playback from fullscreen to a 1280×720 `videowindow` stretches the picture vertically and cuts off the bottom of the frame. The driver reports the full 3840×2160 source area and the requested output rectangle (`axis = 240 192 1519 911`).

**Tested on** [CoreELEC 22.0-Piers_nightly_20261220](https://github.com/CoreELEC/CoreELEC/tree/1d673186281d678f65f2d98f098e53904faa9650) · Amlogic-no · Linux 5.15.196 · Amlogic hardware decoding

## Codec comparison

All six clips use the same grid (24 fps, 8-bit SDR). With default driver settings, Kodi displayed the 1080p clips in a 640×360 window at 1080p24 and the 4K clips in a 1280×720 window at 2160p24.

| Source | Codec | AFBC | Vertical skip | Picture |
|---|---|---|---|---|
| 1080p | H.264 | Off | 1 | Correct |
| 1080p | HEVC | On | 1 | Correct |
| 1080p | AV1 | On | 1 | Correct |
| 2160p | H.264 | Off | 2 | Correct |
| 2160p | HEVC | On | 2 | Vertical stretch, bottom cropped |
| 2160p | AV1 | On | 2 | Vertical stretch, bottom cropped |

## Reproduction

[Download the ZIP](https://github.com/GR3ee3N/coreelec-pip/archive/refs/heads/main.zip) and extract it under `/tmp` on the box. Rename `coreelec-pip-main` to `afbc-grid`. With playback stopped, run either test.

```sh
# Quick test (24 seconds, 4K HEVC)
kodi-send --action='RunScript(/tmp/afbc-grid/grid.py)'
```

```sh
# Comparison (all six clips in table order)
kodi-send --action='RunScript(/tmp/afbc-grid/grid.py,compare)'
```

Each clip starts fullscreen and switches to a labeled `videowindow` after 3 seconds. The script samples the decoder and scaler at 8 and 14 seconds per clip, writing `quick.txt` or `compare.txt` next to `grid.py`. See the [recorded comparison](homatics-codecs.txt).

## HEVC driver comparison on VD1

During a separate 72-second 4K HEVC run, changing both parameters together restored the full frame. The distortion returned when both reverted to their defaults. The window geometry and `afbc:1 double_write:0` stayed constant.

| Parameter or reading | Default | Temporary override |
|---|---|---|
| `min_skip_ratio` | 1250 | 1500 |
| `force_skip_count` | `0 255` | `0 257` |
| Vertical / horizontal skip | 2 / 0 | 1 / 1 |
| Reported scaler input | 3840×720 | 1920×1080 |
| AFBC mode (`0x4841`) | `0x330880cc` | `0x330880ff` |
| Phase step (H / V) | `0x1800000 / 0x1000000` | `0x1800000 / 0x1800000` |
| Picture | Vertically stretched, bottom cropped | Full frame, correct aspect ratio |

The [driver readings](readings.txt) include samples before, during and after the override. In a separate quick test, the [Kodi log](kodi.log) at 12:13:29.496 shows `CAMLCodec::SetVideoRect:dst_rect(240,192,1280,720)`.

## Possible line count mismatch

Only the two clips with AFBC enabled and vertical skip 2 showed distortion. For AV1, register `0x4841` read `0x330880cc` at both 1080p and 2160p despite the change in skip count.

[video_hw.c](https://github.com/CoreELEC/common_drivers/blob/7f7cb7267dd38530b16430d29ceee92614b3b4af/drivers/media/video_sink/video_hw.c#L2282-L2292) sets the same AFBC vertical mode bits for skip counts 1 and 2. At skip 2, [vpp.c](https://github.com/CoreELEC/common_drivers/blob/7f7cb7267dd38530b16430d29ceee92614b3b4af/drivers/media/video_sink/vpp.c#L2267-L2272) calculates 2160 / 3 = 720 input lines. If AFBC halves the 2160-line frame to 1080 lines, the mismatch would predict a 1.5× vertical stretch. The actual AFBC output height remains unverified.

[SWPL-118311](https://github.com/CoreELEC/common_drivers/commit/673f85f1da72020db788e93fad015d13e2952703) addresses double-write selection for small windows under pre-link when vertical skip exceeds 1. [SWPL-193019](https://github.com/CoreELEC/common_drivers/commit/0fea2af427ba131c2e4bce4daf41bcb37ab2d2a1) adjusts the switch to double-write for flicker on SC2 VD2.

Should the [double-write fallback](https://github.com/CoreELEC/common_drivers/blob/7f7cb7267dd38530b16430d29ceee92614b3b4af/drivers/media/video_sink/vpp.c#L2602-L2618) engage on VD1 in this case? If unavailable, would skipping on both axes meet the scaler’s bandwidth and timing limits?
