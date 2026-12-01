#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""根据 holidays.json 生成 holidays.ics（确定性的输出，便于 Git 提交）。

用法：python scripts/build_calendar.py
"""

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORDER = ["zhouqing", "miaonian", "dongnian"]


def esc(text: str) -> str:
    return (text.replace("\\", "\\\\")
                .replace(";", "\\;")
                .replace(",", "\\,")
                .replace("\n", "\\n"))


def fold(line: str) -> str:
    """RFC 5545 折行：首行 75 字节，续行（含前导空格）最多 74 字节。"""
    if len(line.encode("utf-8")) <= 75:
        return line
    parts, current, cur_len, limit = [], [], 0, 75
    for ch in line:
        b = len(ch.encode("utf-8"))
        if cur_len + b > limit:
            parts.append("".join(current))
            current, cur_len, limit = [ch], b, 74
        else:
            current.append(ch)
            cur_len += b
    if current:
        parts.append("".join(current))
    return ("\r\n ").join(parts)


def parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def build(data: dict) -> str:
    meta = data["meta"]
    updated = meta["updated"].replace("-", "").replace(":", "")
    updated = re.sub(r"\.\d+", "", updated)  # 去掉毫秒
    if updated.endswith("Z"):
        stamp = updated
    else:
        stamp = updated + "Z"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//qdn-holidays//Qiandongnan Local Holidays//CN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{esc(meta['calendar_name'])}",
        f"X-WR-CALDESC:{esc(meta['calendar_desc'])}",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]

    for year in sorted(data["years"]):
        entry_year = data["years"][year]
        for key in ORDER:
            ev = entry_year.get(key)
            if not ev:
                continue
            start, end = parse_date(ev["start"]), parse_date(ev["end"])
            if end < start:
                raise ValueError(f"{year}/{key}: end before start")
            desc = ev["desc"]
            if ev.get("notice"):
                desc += f"\n来源：{ev['notice']}"
            lines += [
                "BEGIN:VEVENT",
                f"UID:qdn-{year}-{key}@qdn-calendar",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
                f"DTEND;VALUE=DATE:{(end + dt.timedelta(days=1)):%Y%m%d}",
                f"SUMMARY:{esc(ev['name'])}",
                f"DESCRIPTION:{esc(desc)}",
                f"CATEGORIES:{esc('民族假日')}",
                "TRANSP:TRANSPARENT",
                "STATUS:CONFIRMED",
                "SEQUENCE:0",
                "END:VEVENT",
            ]

        # 非放假的民族节庆：随日历一起展示，但类别和标题都标明“非放假”
        for ev in entry_year.get("festivals", []):
            start = parse_date(ev["start"])
            end = parse_date(ev["end"])
            lines += [
                "BEGIN:VEVENT",
                f"UID:qdn-{year}-fest-{ev['key']}@qdn-calendar",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
                f"DTEND;VALUE=DATE:{(end + dt.timedelta(days=1)):%Y%m%d}",
                f"SUMMARY:{esc(ev['summary'])}",
                f"DESCRIPTION:{esc(ev['desc'])}",
                f"CATEGORIES:{esc('民族节庆')}",
                "TRANSP:TRANSPARENT",
                "STATUS:CONFIRMED",
                "SEQUENCE:0",
                "END:VEVENT",
            ]

    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(x) for x in lines) + "\r\n"


def validate(raw: bytes) -> None:
    if not raw.endswith(b"\r\n"):
        raise ValueError("文件缺少结尾 CRLF")
    if b"\n\n" in raw.replace(b"\r\n", b"\n"):
        raise ValueError("存在空行")
    head = raw.count(b"BEGIN:VCALENDAR")
    tail = raw.count(b"END:VCALENDAR")
    if head != 1 or tail != 1:
        raise ValueError("VCALENDAR 未正确闭合")
    if raw.count(b"BEGIN:VEVENT") != raw.count(b"END:VEVENT"):
        raise ValueError("VEVENT 未正确闭合")
    for line in raw.split(b"\r\n"):
        if len(line) > 75:
            raise ValueError(f"行超长({len(line)}): {line[:60]!r}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    data = json.loads((root / "holidays.json").read_text(encoding="utf-8"))
    raw = build(data).encode("utf-8")
    validate(raw)
    (root / "holidays.ics").write_bytes(raw)
    hol = sum(1 for v in data["years"].values() for k in ORDER if k in v)
    fes = sum(len(v.get("festivals", [])) for v in data["years"].values())
    print(f"holidays.ics 已生成：{hol} 个假日 + {fes} 个节庆，{len(data['years'])} 个年份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
