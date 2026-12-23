# -*- coding: utf-8 -*-
"""
feishu_kb_find.py —— 在飞书知识库离线镜像里搜人 / 科室 / 设备 / 关键词。

用法：
    python scripts/feishu_kb_find.py "沙翔垠"
    python scripts/feishu_kb_find.py "白内障" --kind dept
    python scripts/feishu_kb_find.py "LenSx" --site 广州 --full
    python scripts/feishu_kb_find.py --list            # 列出全部 51 篇
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KB = os.path.join(ROOT, "data", "feishu-kb")
INDEX = os.path.join(KB, "index.json")


def load_index():
    if not os.path.exists(INDEX):
        sys.exit("[x] 找不到 data/feishu-kb/index.json：先跑 node scripts/feishu_kb_sync.js 抓取，再 python scripts/feishu_kb_build.py")
    with io.open(INDEX, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?", default="")
    ap.add_argument("--kind", choices=["hospital", "dept", "doctor", "index"], help="只看某类文档")
    ap.add_argument("--site", choices=["广州", "番禺"], help="只看某院区")
    ap.add_argument("--full", action="store_true", help="打印命中文档全文（而不是只列命中行）")
    ap.add_argument("--limit", type=int, default=5, help="每篇最多列几行命中（默认 5）")
    ap.add_argument("--list", action="store_true", help="列出全部文档")
    args = ap.parse_args()

    idx = load_index()
    docs = idx.get("docs") or []
    meta = idx.get("_meta") or {}

    if args.list or not args.query:
        print(f"飞书知识库 · {meta.get('docs', len(docs))} 篇 · 抓取于 {meta.get('captured', '?')} · 来源 {meta.get('source', '')}\n")
        for d in docs:
            print(f"  {d['kind']:<8} {d['site'] or '-':<3} {d['name']:<22} {d['chars']:>5} 字  {d['file']}")
        return

    q = args.query
    ql = q.lower()
    hits = 0
    for d in docs:
        if args.kind and d["kind"] != args.kind:
            continue
        if args.site and d["site"] != args.site:
            continue
        p = os.path.join(KB, d["file"])
        if not os.path.exists(p):
            continue
        body = io.open(p, encoding="utf-8").read()
        name_hit = ql in d["name"].lower()
        lines = [ln for ln in body.split("\n") if ql in ln.lower()]
        if not (name_hit or lines):
            continue
        hits += 1
        print("=" * 78)
        print(f"{d['name']}  [{d['kind']} · {d['site'] or '两院'}]  {d['file']}")
        print(f"飞书原文：{d['url']}")
        if args.full:
            print("-" * 78)
            print(body)
            continue
        if name_hit:
            print("  （文档名命中）")
        for ln in lines[: args.limit]:
            t = ln.strip()
            if len(t) > 220:
                t = t[:220] + "…"
            print("  " + t)
        if len(lines) > args.limit:
            print(f"  …… 另有 {len(lines) - args.limit} 行命中（--full 看全文）")
    if not hits:
        print(f"没有找到「{q}」：确认写法（人名用全名、设备用型号关键词），或用 --list 看全部文档名。")


if __name__ == "__main__":
    main()
