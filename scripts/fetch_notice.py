#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取黔东南州政府「节假日安排」通知，更新 holidays.json。

抓取策略：优先直连 qdn.gov.cn；失败（境外 IP 常被拒）时改用 r.jina.ai 代理。
退出码：0=已处理（可能无变化），2=今年尚未发布，3=找到了但解析失败。
"""

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

BASE = "https://www.qdn.gov.cn/xwzx_5871605/tzgg_5871613/gstg_5871614/"
PROXY = "https://r.jina.ai/"
PROXY_HEADERS = {"User-Agent": "qdn-calendar/1.0", "Accept": "text/plain"}
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"),
    "Accept-Language": "zh-CN,zh;q=0.9",
}
TIMEOUT = 20
DATE_RE = re.compile(r"(?:(?P<y>20\d{2})年)?(?P<m>\d{1,2})月(?P<d>\d{1,2})日")
KEYS = (("zhouqing", "州庆"), ("miaonian", "苗年"), ("dongnian", "侗年"))


def decode(resp: requests.Response) -> str:
    m = re.search(r"charset=([\w-]+)", resp.headers.get("Content-Type", ""), re.I)
    if m:
        return resp.content.decode(m.group(1), "ignore")
    return resp.content.decode("utf-8", "ignore")


def fetch_text(url: str, retries: int = 2):
    """返回 (正文, 是否为 markdown)。直连失败时走 r.jina.ai。"""
    import os
    for i in range(0 if os.environ.get("QDN_FORCE_PROXY") else retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 200:
                return decode(r), False
        except requests.RequestException:
            pass
        time.sleep(1.5 * (i + 1))

    print(f"[proxy] 直连失败，改用 r.jina.ai：{url}")
    last = None
    for i in range(3):
        r = requests.get(PROXY + url, headers=PROXY_HEADERS, timeout=90)
        if r.status_code == 200 and "Markdown Content" in r.text[:3000]:
            return r.text, True
        last = RuntimeError(f"代理返回 HTTP {r.status_code}")
        time.sleep(3 * (i + 1))
    raise last  # type: ignore[misc]


def strip_md(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    return text


def find_notice(year: int, pages: int):
    """在公示通告列表里找标题含「{year}年节假日安排」的条目。"""
    for p in range(pages):
        url = BASE + ("index.html" if p == 0 else f"index_{p}.html")
        text, is_md = fetch_text(url)
        if is_md:
            for m in re.finditer(r"\[([^\]]+)\]\((https?://[^)\s]+)", text):
                title = re.sub(r"\s+", "", strip_md(m.group(1)))
                if f"{year}年节假日安排" in title:
                    link = m.group(2).replace("\\_", "_").replace("\\", "")
                    return strip_md(m.group(1)).strip(), link.replace("http://", "https://", 1)
        else:
            soup = BeautifulSoup(text, "html.parser")
            for a in soup.find_all("a", href=True):
                title = re.sub(r"\s+", "", a.get_text(" ", strip=True))
                if f"{year}年节假日安排" in title:
                    link = urllib.parse.urljoin(url, a["href"])
                    return title, link.replace("http://", "https://", 1)
    return None, None


def split_items(text: str):
    """把正文压成一行后，按「一、元旦」「九、苗年」这类条目标题切分。

    注意不能只按「X、」切分：正文里的「星期六、星期日」也会命中。
    """
    text = re.sub(r"\s+", "", text)
    heads = ("元旦|春节|清明节|劳动节|端午节|州庆|中秋节|国庆节|苗年|侗年")
    text = re.sub(
        rf"(?=(?:十一|十二|[一二三四五六七八九十])、(?:{heads}))", "\n", text)
    return [p for p in text.split("\n") if p.strip()]


def pick(items, kw: str):
    for it in items:
        if (kw + "：") in it or (kw + ":") in it:
            if "放假" in it:
                return it
    return None


def w(d: dt.date) -> str:
    return "一二三四五六日"[d.weekday()]


def fmt(d: dt.date) -> str:
    return f"{d.month}月{d.day}日"


def build_record(key: str, item: str, year: int):
    days = []
    for mt in DATE_RE.finditer(item):
        if mt.group("y"):  # 跳过「2025年12月1日」这类署名日期
            continue
        try:
            days.append(dt.date(year, int(mt.group("m")), int(mt.group("d"))))
        except ValueError:
            continue
    if not days:
        return None

    start, end = days[0], (days[1] if len(days) > 1 else days[0])
    if (end - start).days > 7:
        return None

    if key == "zhouqing":
        if start == end:
            end = start + dt.timedelta(days=1)  # 条例：放假 2 天
        return {
            "name": "州庆（放假）",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "source": "official",
            "desc": ("自治州成立纪念日：7月23日，放假2天。\n"
                     f"{fmt(start)}（周{w(start)}）至{fmt(end)}（周{w(end)}）放假。"),
        }

    # 苗年 / 侗年：遇周末在工作日补假
    festival = start
    if start == end and start.weekday() >= 5:
        end = start + dt.timedelta(days=(7 - start.weekday()))  # 下周一
    makeup = end > start
    if makeup and (end - start).days > 1:
        start = end  # 跨了整个周末时，只展示实际放假日（补假日）

    lunar = "十月初七" if key == "miaonian" else "十一月初一"
    label = "苗年" if key == "miaonian" else "侗年"
    name = f"{label}（放假·补假）" if makeup else f"{label}（放假）"
    if makeup:
        desc = (f"农历{lunar}（{fmt(festival)}，周{w(festival)}）为{label}。\n"
                f"按《自治条例》第六十八条补假规定，{fmt(end)}（周{w(end)}）补假，共1天。")
    else:
        desc = (f"农历{lunar}（{fmt(start)}，周{w(start)}），全州放假1天。\n"
                "依据《黔东南苗族侗族自治州自治条例》第六十八条。")
    return {
        "name": name,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "source": "official",
        "desc": desc,
    }


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def maybe_heartbeat(status, path: pathlib.Path, enabled: bool) -> None:
    """没有新通知时，最多每 20 天写一次时间戳，避免 GitHub 因 60 天无活动停用定时任务。"""
    if not enabled:
        return
    last = status.get("last_check") or ""
    if last:
        try:
            delta = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last.replace("Z", "+00:00"))
            if delta.days < 20:
                return
        except ValueError:
            pass
    status["last_check"] = now_iso()
    path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[heartbeat] 已更新时间戳")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=None, help="目标年份，默认明年")
    ap.add_argument("--pages", type=int, default=4, help="最多翻几页列表")
    ap.add_argument("--heartbeat", action="store_true", help="超过 20 天未检查时写一次时间戳")
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    args = ap.parse_args()

    root = pathlib.Path(args.root)
    year = args.year or (dt.date.today().year + 1)

    data = json.loads((root / "holidays.json").read_text(encoding="utf-8"))
    status_path = root / "status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    status.setdefault("processed_years", [])

    print(f"[check] 目标年份 {year}")
    title, url = find_notice(year, args.pages)
    if not url:
        print(f"[miss] {year} 年节假日安排尚未发布")
        maybe_heartbeat(status, status_path, args.heartbeat)
        return 2

    print(f"[hit] {title}\n      {url}")
    text, is_md = fetch_text(url)
    body = strip_md(text) if is_md else BeautifulSoup(text, "html.parser").get_text("\n")
    body = re.split(r"节假日期间", body)[0]  # 去掉落款与结尾套话
    items = split_items(body)

    records, missing = {}, []
    for key, kw in KEYS:
        item = pick(items, kw)
        rec = build_record(key, item, year) if item else None
        if rec is None:
            missing.append(kw)
            continue
        rec["notice"] = url
        records[key] = rec

    if missing:
        print(f"[error] 解析失败，缺少：{'、'.join(missing)}")
        return 3

    old = data["years"].get(str(year), {})
    changed = any(
        not old.get(k)
        or old[k]["start"] != v["start"]
        or old[k]["end"] != v["end"]
        or old[k].get("source") != "official"
        for k, v in records.items()
    )

    for k, v in records.items():
        print(f"  {v['name']}: {v['start']} -> {v['end']}")

    if changed:
        data["years"][str(year)] = {**records, "festivals": old.get("festivals", [])}
        data["meta"]["updated"] = now_iso()
        (root / "holidays.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        status["last_change"] = now_iso()
        print(f"[update] {year} 年数据已更新")
    else:
        print(f"[same] {year} 年数据无变化")

    status["last_check"] = now_iso()
    status["notice_url"] = url
    status["processed_years"] = sorted(set(status["processed_years"]) | {year})
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
