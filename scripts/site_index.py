#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""site_index.py —— 站内（线上官网）题材查重：写稿前先看两站已经写过什么。

为什么需要它：
    `check_similarity.py` 只比本地稿件库，而两站线上已有 1,200+ 篇问答与科普。
    本地库干净、官网却早就写过同一题，是最常见的「白写一篇」。

用法：
    python scripts/site_index.py --refresh                 # 重抓两站文章，重建索引
    python scripts/site_index.py "白内障术后多久能洗脸"        # 用标题查重
    python scripts/site_index.py "<成品>.html"               # 用成品稿查重（取 title + H2）

判读：
    [x] ≥60%  站内已有同题，换角度 / 换人群 / 换决策场景，否则发上去是重复内容
    [!] 30—60% 有部分重叠，确认新稿的差异点写在哪一段
    [ok] <30%  题材干净

索引来源：两站 sitemap → /faq/<id>、/ophthalmologyknowledge/<id> 全部文章页。
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "data", "site-index.json")
SITEMAPS = {
    "purui020": "https://www.purui020.com/sitemap.xml",
    "pr020": "https://www.pr020.com/sitemap.xml",
}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

# 标题里不承载主题的词：院区、自称、疑问尾巴，查重前先剥掉
NOISE = re.compile(r"(广州普瑞眼科医院|广州普瑞|普瑞眼科|越秀院区|番禺院区|越秀|番禺|该院|本院|贵院|医院|专科|科室|门诊)")
PUNCT = re.compile(r"""[\s，。、；：""''（）()《》！？?!,;:"'—…·\[\]【】<>.]""")


def norm(s):
    return PUNCT.sub("", NOISE.sub("", s or ""))


def grams(s, n=2):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def ratio(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def totext(s):
    s = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s.replace("&nbsp;", " ").strip())


def drop_div(h, marker):
    i = h.find(marker)
    if i < 0:
        return h
    depth = 0
    for m in re.finditer(r"<div\b|</div>", h[i:], re.I):
        if m.group(0).lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return h[:i] + h[i + m.end():]
        else:
            depth += 1
    return h[:i]


def page(item):
    site, url = item
    for attempt in range(3):
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")
            break
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    else:
        return None
    m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", h)
    title = totext(m.group(1)) if m else ""
    sub = h[re.search(r'<div class="content">', h).start():] if re.search(r'<div class="content">', h) else h
    end = sub.find("上一篇")
    if end < 0:
        end = sub.find('class="show-news-page"')
    if end > 0:
        sub = sub[:end]
    sub = drop_div(sub, '<div class="a1-xt-vt')
    d = re.search(r"日期：\s*([\d-]+)", h)
    return {
        "site": site,
        "path": "/" + url.split("/", 3)[3],
        "url": url,
        "title": title,
        "date": d.group(1) if d else "",
        "h2": [totext(x) for x in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", sub, re.I)],
        "chars": len(re.findall(r"[\u4e00-\u9fa5]", totext(sub))),
    }


def refresh():
    urls = []
    for site, sm in SITEMAPS.items():
        s = urllib.request.urlopen(urllib.request.Request(sm, headers=UA), timeout=30).read().decode("utf-8", "ignore")
        for loc in re.findall(r"<loc>(.*?)</loc>", s):
            if re.search(r"/(?:faq|ophthalmologyknowledge)/\d+", loc):
                urls.append((site, loc.strip()))
    print(f"抓取 {len(urls)} 个页面……", flush=True)
    rows, done = [], 0
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(page, urls):
            done += 1
            if r and r["title"]:
                rows.append(r)
            if done % 200 == 0:
                print(f"  {done}/{len(urls)}", flush=True)
    rows.sort(key=lambda x: (x["site"], x["date"]), reverse=True)
    data = {
        "_meta": {
            "purpose": "线上两站已有文章索引，写稿前查重，避免和官网撞题。",
            "sites": list(SITEMAPS),
            "channels": ["/faq", "/ophthalmologyknowledge"],
            "count": len(rows),
            "updated": time.strftime("%Y-%m-%d"),
            "refresh": "python scripts/site_index.py --refresh",
        },
        "pages": rows,
    }
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    json.dump(data, open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[ok] {INDEX}：{len(rows)} 篇")


def load():
    if not os.path.isfile(INDEX):
        sys.exit("[x] 没有索引，先跑 python scripts/site_index.py --refresh")
    return json.load(open(INDEX, encoding="utf-8"))


def query(title, h2, top=8):
    data = load()
    pages = data["pages"]
    mine = grams(title)
    mine_h2 = {norm(x) for x in h2 if len(norm(x)) >= 4}
    scored = []
    for p in pages:
        r = ratio(mine, grams(p["title"]))
        shared = [x for x in p.get("h2", []) if norm(x) in mine_h2]
        score = r + 0.15 * len(shared)
        if r >= 0.18 or shared:
            scored.append((score, r, len(shared), p))
    scored.sort(key=lambda x: -x[0])

    print(f"索引：{data['_meta']['count']} 篇线上文章（更新 {data['_meta']['updated']}）")
    print(f"待查：{title}\n")
    if not scored:
        print("[ok] 站内没有相近题材，可以写")
        return 0
    bad = 0
    for score, r, sh, p in scored[:top]:
        mark = "[x]" if r >= 0.6 else ("[!]" if r >= 0.3 else "[ok]")
        if r >= 0.6:
            bad += 1
        print(f"{mark} 标题相似 {r*100:4.0f}%" + (f" · 共享 H2 {sh} 个" if sh else "")
              + f"  {p['date']}  {p['site']}{p['path']}")
        print(f"      {p['title']}")
    print()
    if bad:
        print("[x] 站内已有同题：换角度（人群 / 决策场景 / 时间线 / 手术方式差异），或改成对比、清单、辟谣")
    elif any(r >= 0.3 for _, r, _, _ in scored[:top]):
        print("[!] 有部分重叠：确认差异点写在哪一段，README 与正文都要能说出区别")
    else:
        print("[ok] 题材干净")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?", default="", help="标题文字，或成品 .html 路径")
    ap.add_argument("--refresh", action="store_true", help="重抓两站文章，重建索引")
    a = ap.parse_args()
    if a.refresh:
        return refresh()
    if not a.target:
        ap.error("给一个标题或成品路径，或用 --refresh")
    t, h2 = a.target, []
    if a.target.lower().endswith(".html"):
        s = open(a.target, encoding="utf-8").read()
        m = re.search(r"<title>(.*?)</title>", s, re.I)
        t = m.group(1).strip() if m else a.target
        h2 = [totext(x) for x in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", s, re.I)]
    return query(t, h2)


if __name__ == "__main__":
    sys.exit(main())
