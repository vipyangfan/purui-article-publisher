#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""链接体检：把成品、模板、引用池里的 URL 全部真访问一遍。

用法：
    python scripts/check_links.py "<成品>.html"
    python scripts/check_links.py --all          # 成品 + 模板 + citations.json + kb.json
    python scripts/check_links.py --all --kb     # 再加两站官网全部医生页/设备页

判定：
    2xx/3xx 且标题不含「404/页面不存在」字样 → OK
    PubMed 网页对脚本返回 203 挑战页，改用 E-utilities 核对 PMID 与标题
    404/410 → 死链（必须修）
    403/429 → 站点拒绝脚本访问（PubMed 常见），改用 --lenient 视为可达，但要在浏览器里再看一眼
    超时/连接失败 → 需人工确认（网络或站点问题，不代表链接错）
"""
import argparse
import concurrent.futures as cf
import glob
import io
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

DEAD_PAT = re.compile(r"(404|页面不存在|您访问的页面|not\s*found|找不到)", re.I)
PUBMED_PAT = re.compile(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)")


def pubmed_verify(pmid, timeout=20):
    """PubMed 网页对脚本返回 203 挑战页，改用 E-utilities 确认 PMID 真实。"""
    api = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
           f"?db=pubmed&id={pmid}&retmode=json")
    try:
        req = urllib.request.Request(api, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
        rec = (d.get("result") or {}).get(pmid)
        if not rec or rec.get("error"):
            return False, "PMID 不存在"
        title = re.sub(r"\s+", " ", rec.get("title") or "")[:70]
        year = (rec.get("pubdate") or "")[:4]
        src = rec.get("source") or ""
        return True, f"{year} {src} · {title}"
    except Exception as e:  # noqa: BLE001
        return None, "接口校验失败：" + type(e).__name__


def probe(url, timeout=20):
    """返回 (状态码, 最终 URL, 说明)。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/pdf,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            code = r.status
            final = r.geturl()
            ctype = r.headers.get("Content-Type", "")
            body = b""
            if "html" in ctype.lower():
                body = r.read(60000)
            txt = body.decode("utf-8", "ignore")
            if "html" in ctype.lower() and DEAD_PAT.search(txt):
                # 标题级判断，避免正文里提到「404」误伤
                t = re.search(r"<title[^>]*>([\s\S]{0,120}?)</title>", txt, re.I)
                if t and DEAD_PAT.search(t.group(1)):
                    return code, final, "页面显示不存在：" + re.sub(r"\s+", " ", t.group(1)).strip()[:60]
            return code, final, ctype.split(";")[0]
    except urllib.error.HTTPError as e:
        return e.code, url, e.reason or ""
    except Exception as e:  # noqa: BLE001
        return None, url, type(e).__name__ + ": " + str(e)[:80]


def urls_from_file(path):
    s = io.open(path, encoding="utf-8").read()
    out = re.findall(r'href="(https?://[^"]+)"', s)
    # Markdown 里的裸链接
    out += re.findall(r"\((https?://[^)\s]+)\)", s)
    return out


def urls_from_json(path, keys=("url", "link")):
    d = json.load(io.open(path, encoding="utf-8"))
    out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in keys and isinstance(v, str) and v.startswith("http"):
                    out.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(d)
    return out


PLACEHOLDER = re.compile(r"(xxx|\.\.\.|…|example\.com|your-?domain)", re.I)


def short_name(p):
    """稿件可能在别的盘符（如 C:\\Users\\...\\Doubao），relpath 会抛 ValueError，退回绝对路径。"""
    try:
        return os.path.relpath(p, ROOT)
    except ValueError:
        return os.path.abspath(p)


def collect(args):
    urls = {}

    def add(u, src):
        u = u.rstrip(".,;）)")
        if PLACEHOLDER.search(u):
            return  # 文档里的格式示例，不是真链接
        urls.setdefault(u, set()).add(src)

    if args.files:
        for f in args.files:
            for u in urls_from_file(f):
                add(u, short_name(f))
    if args.all:
        for f in (glob.glob(os.path.join(ROOT, "output", "*", "article*.html"))
                  + glob.glob(os.path.join(ROOT, "templates", "**", "*.html"), recursive=True)
                  + glob.glob(os.path.join(ROOT, "templates", "*.md"))
                  + glob.glob(os.path.join(ROOT, "references", "*.md"))):
            for u in urls_from_file(f):
                add(u, short_name(f))
    if args.all or args.citations:
        for f in [os.path.join(ROOT, "data", "citations.json")]:
            if os.path.exists(f):
                for u in urls_from_json(f):
                    add(u, "data/citations.json")
    if args.kb:
        # 旧 data/hospital-kb.json 已随飞书知识库替换退役；飞书文档不带官网页 URL，
        # 这里改读新名单，取不到 URL 就是空集（保留参数只为不破坏老命令）。
        for f in [os.path.join(ROOT, "data", "feishu-kb", "rosters.json")]:
            if os.path.exists(f):
                for u in urls_from_json(f):
                    add(u, "data/feishu-kb/rosters.json")
    return urls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true", help="成品 + 模板 + 引用池")
    ap.add_argument("--citations", action="store_true", help="只查 data/citations.json")
    ap.add_argument("--kb", action="store_true", help="(兼容保留) 读 data/feishu-kb/rosters.json 里的 URL")
    ap.add_argument("--lenient", action="store_true", help="403/429 视为可达（站点反爬）")
    ap.add_argument("--timeout", type=int, default=20)
    args = ap.parse_args()

    urls = collect(args)
    if not urls:
        print("没有找到链接。给个文件路径，或用 --all。")
        return 1

    print(f"待检 {len(urls)} 条链接\n")
    results = []

    pm, other = [], []
    for u in urls:
        (pm if PUBMED_PAT.search(u) else other).append(u)

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for u, res in zip(other, ex.map(lambda x: probe(x, args.timeout), other)):
            results.append((u,) + res)

    # E-utilities 有速率限制，PubMed 串行 + 间隔，失败重试一次
    import time
    for u in pm:
        pmid = PUBMED_PAT.search(u).group(1)
        alive, info = pubmed_verify(pmid, args.timeout)
        if alive is None:
            time.sleep(1.2)
            alive, info = pubmed_verify(pmid, args.timeout)
        results.append((u, 200 if alive else (None if alive is None else 404), u, info))
        time.sleep(0.4)

    bad, soft = [], []
    for u, code, final, note in sorted(results, key=lambda x: (x[1] or 999)):
        ok = code is not None and 200 <= code < 400 and "不存在" not in note
        if code in (403, 429) and args.lenient:
            ok = True
        tag = "[ok]  " if ok else ("[!]   " if code in (403, 429, None) else "[x]   ")
        line = f"{tag}{code if code else 'ERR':<5} {u}"
        if final and final.rstrip("/") != u.rstrip("/"):
            line += f"\n         → 跳到 {final}"
        if note and not note.startswith(("text/", "application/")):
            line += f"  （{note}）"
        print(line)
        if not ok:
            (soft if code in (403, 429, None) else bad).append((u, code, note))

    print()
    print(f"汇总：{len(urls)} 条 / 死链 {len(bad)} 条 / 待确认 {len(soft)} 条")
    for u, code, note in bad:
        print(f"  [x] {code} {u}  {note}")
    for u, code, note in soft:
        print(f"  [!] {code or 'ERR'} {u}  {note}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
