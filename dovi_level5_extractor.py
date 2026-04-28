#!/usr/bin/env python3
"""
dolby_level5_aspect_tc.py

Parse a Dolby Vision XML, extract shot-based Level5 (level="5") metadata,
collect AspectRatio + Record/In + Record/Duration, convert to 24 fps timecode,
compute Out (In + Duration), keep only rows with AspectRatio, and save CSV.

Usage:
  python dolby_level5_aspect_tc.py /path/to/file.xml -o output.csv --fps 24
"""

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
from typing import Optional, List

def localname(tag: str) -> str:
    """Drop XML namespace from a tag name."""
    return tag.split('}', 1)[-1] if '}' in tag else tag

def parse_tc_or_frames(val: Optional[str], fps: float) -> Optional[int]:
    """
    Turn a value into total frames.
    - If it looks like integer frames, return int.
    - If it looks like HH:MM:SS:FF, convert using fps.
    Returns None if not parseable.
    """
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None

    # Frames as integer
    if re.fullmatch(r"[+-]?\d+", s):
        try:
            return int(s)
        except ValueError:
            return None

    # Timecode HH:MM:SS:FF
    if re.fullmatch(r"\d{1,2}:\d{2}:\d{2}:\d{2}", s):
        hh, mm, ss, ff = [int(x) for x in s.split(":")]
        return int((((hh * 60) + mm) * 60 + ss) * int(fps) + ff)

    # Lenient H:M:S:F (hours can be more digits)
    m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2}):(\d{1,2})", s)
    if m:
        hh, mm, ss, ff = [int(x) for x in m.groups()]
        return int((((hh * 60) + mm) * 60 + ss) * int(fps) + ff)

    # Try stripping commas/spaces, then parse as frames
    s2 = re.sub(r"[,\s]", "", s)
    if re.fullmatch(r"[+-]?\d+", s2):
        try:
            return int(s2)
        except ValueError:
            return None

    return None

def frames_to_tc(frames: Optional[int], fps: float) -> Optional[str]:
    """Convert total frames to HH:MM:SS:FF at given fps."""
    if frames is None:
        return None
    sign = "-" if frames < 0 else ""
    f = abs(int(frames))
    fps_int = int(fps)
    ss_total, ff = divmod(f, fps_int)
    mm_total, ss = divmod(ss_total, 60)
    hh, mm = divmod(mm_total, 60)
    return f"{sign}{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"

def find_level5(node: ET.Element) -> Optional[ET.Element]:
    """
    Find a descendant <Level5> element whose 'level' attribute is '5' (or missing).
    """
    for e in node.iter():
        if localname(e.tag).lower() == "level5":
            lvl = e.attrib.get("level")
            if lvl is None or str(lvl).strip() == "5":
                return e
    return None

def extract_record_in_duration(shot: ET.Element) -> (Optional[str], Optional[str]):
    """
    Look for:
      <Record>
        <In>...</In>
        <Duration>...</Duration>
      </Record>
    under the shot node.
    """
    rec_in = None
    rec_dur = None
    for c in shot:
        if localname(c.tag).lower() == "record":
            for d in c:
                ln = localname(d.tag).lower()
                if ln == "in":
                    rec_in = (d.text or "").strip()
                elif ln == "duration":
                    rec_dur = (d.text or "").strip()
    return rec_in, rec_dur

def get_aspect_ratio(level5: Optional[ET.Element]) -> Optional[str]:
    """
    Try common tag names for aspect ratio inside the Level5 block.
    """
    if level5 is None:
        return None
    names = {"aspectratio", "aspectratios", "imageaspectratio", "canvasaspectratio"}
    for e in level5.iter():
        ln = localname(e.tag).lower()
        if ln in names:
            txt = (e.text or "").strip() if e.text else ""
            if txt:
                return txt
    # Some files might store aspect as an attribute somewhere; scan attributes
    for e in level5.iter():
        for k, v in e.attrib.items():
            if re.sub(r"[^a-z0-9]", "", k.lower()) in names:
                vv = str(v).strip()
                if vv:
                    return vv
    return None

def parse_edit_rate(xml_path: str) -> float:
    """Parse <EditRate> from XML (format: 'numerator denominator'). Returns fps rounded to 2 decimals. Defaults to 24.0."""
    try:
        tree = ET.parse(xml_path)
        for e in tree.getroot().iter():
            if localname(e.tag).lower() == "editrate":
                parts = (e.text or "").strip().split()
                if len(parts) == 2:
                    num, den = int(parts[0]), int(parts[1])
                    if den != 0:
                        return round(num / den, 2)
    except Exception:
        pass
    return 24.0

def find_shot_nodes(root: ET.Element) -> List[ET.Element]:
    """
    Most files use <Shot>. We also fall back to any node that contains
    a <Record> child and a Level5 block.
    """
    shots = [e for e in root.iter() if localname(e.tag).lower() == "shot"]
    if shots:
        return shots

    # Fallback: find any node with both <Record> and Level5
    candidates = []
    for e in root.iter():
        has_record = any(localname(c.tag).lower() == "record" for c in e)
        if has_record and find_level5(e) is not None:
            candidates.append(e)
    return candidates

def process(xml_path: str, out_csv: str, fps: float = 24.0) -> int:
    tree = ET.parse(xml_path)
    root = tree.getroot()

    rows = []
    for shot in find_shot_nodes(root):
        level5 = find_level5(shot)
        aspect = get_aspect_ratio(level5)
        rec_in_raw, rec_dur_raw = extract_record_in_duration(shot)

        # Need In and Duration to compute Out
        if rec_in_raw is None or rec_dur_raw is None:
            continue

        in_frames = parse_tc_or_frames(rec_in_raw, fps)
        dur_frames = parse_tc_or_frames(rec_dur_raw, fps)
        if in_frames is None or dur_frames is None:
            continue

        out_frames = in_frames + dur_frames

        # Keep ONLY rows that have AspectRatio
        if aspect and str(aspect).strip():
            rows.append({
                "record_in_raw": rec_in_raw,
                "duration_raw": rec_dur_raw,
                "in_tc_24": frames_to_tc(in_frames, fps),
                "duration_tc_24": frames_to_tc(dur_frames, fps),
                "out_tc_24": frames_to_tc(out_frames, fps),
                "aspect_ratio": aspect
            })

    # Write CSV
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "record_in_raw",
                "duration_raw",
                "in_tc_24",
                "duration_tc_24",
                "out_tc_24",
                "aspect_ratio"
            ]
        )
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    return len(rows)

def main():
    ap = argparse.ArgumentParser(description="Extract Level5 AspectRatio + 24fps timecodes from Dolby Vision XML.")
    ap.add_argument("xml", help="Path to Dolby Vision XML file")
    ap.add_argument("-o", "--out", default="level5_aspect_tc24.csv", help="Output CSV file (default: level5_aspect_tc24.csv)")
    ap.add_argument("--fps", type=float, default=24.0, help="Frames per second for timecode math (default: 24)")
    args = ap.parse_args()

    try:
        count = process(args.xml, args.out, fps=args.fps)
        print(f"Done. Wrote {count} rows to {args.out}")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
