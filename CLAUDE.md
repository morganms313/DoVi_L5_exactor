# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this does

Single-script Python tool that parses a Dolby Vision XML file, extracts shot-based Level 5 metadata (aspect ratio + timecodes), and outputs a CSV.

## Usage

```bash
python dovi_level5_extractor.py /path/to/file.xml -o output.csv --fps 24
```

- `xml` (positional): path to Dolby Vision XML
- `-o` / `--out`: output CSV path (default: `level5_aspect_tc24.csv`)
- `--fps`: frame rate for timecode math (default: 24)

## Output CSV columns

| Column | Description |
|---|---|
| `record_in_raw` | Raw In value from XML |
| `duration_raw` | Raw Duration value from XML |
| `in_tc_24` | In as HH:MM:SS:FF at specified fps |
| `duration_tc_24` | Duration as HH:MM:SS:FF |
| `out_tc_24` | Out (In + Duration) as HH:MM:SS:FF |
| `aspect_ratio` | AspectRatio from Level5 block |

Only shots with a non-empty AspectRatio are included.

## Architecture

All logic is in `dovi_level5_extractor.py`. Key functions:

- `find_shot_nodes` — locates `<Shot>` elements (or fallback nodes with `<Record>` + Level5)
- `find_level5` — finds `<Level5 level="5">` descendants within a shot
- `get_aspect_ratio` — checks multiple tag names (`AspectRatio`, `AspectRatios`, `ImageAspectRatio`, `CanvasAspectRatio`) and attributes
- `extract_record_in_duration` — pulls `<Record><In>` and `<Record><Duration>` values
- `parse_tc_or_frames` — accepts either integer frames or `HH:MM:SS:FF` timecode strings
- `frames_to_tc` — converts frame count to `HH:MM:SS:FF`
- `process` — orchestrates parsing and CSV writing

The XML parsing strips namespaces via `localname()` so it works regardless of namespace declarations in the source file.
