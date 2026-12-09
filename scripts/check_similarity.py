#!/usr/bin/env python3
"""check_similarity.py —— 同质化体检：把新稿与稿件库里已有稿件横向比对。

用法：
    python scripts/check_similarity.py "<成品>.html"
    python scripts/check_similarity.py "<成品>.html" --corpus <稿件根目录>
    python scripts/check_similarity.py "<成品>.html" --verbose

默认对照范围：稿件所在目录的上一级（即「普瑞稿件」），只看两层内的 article*.html；
第一篇没有旧稿可比，会直接放行。

判据（任一触发即提示）：
  1. 12 字片段覆盖率 >15%（warn）/ >30%（error）—— 文字层面撞车
  2. 连续 ≥30 字完全相同 —— 直接列出片段，多半是 boilerplate 或整段搬运
  3. H2 标题（去编号、去标点）与其他稿重复 —— 站内小节撞名
  4. 编辑声明 / 免责声明逐字相同 —— 全站模板指纹
  5. 同一外链或 PMID 已出现在 ≥3 篇 —— 素材复用过度
  6. H2 数、表格数、FAQ 数三项全同 —— 结构指纹一致，建议换题材变体
"""
import argparse
import glob
import os
import re
import sys
from collections import defaultdict

PUNCT = re.compile(r"""[\s，。、；：""''（）()《》！？?!,;:"'—…·\[\]【】<>.-]""")


def plain(html):
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S)
    text = re.sub(r"<[^>]+>", "\n", html)
    return re.sub(r"\s+", "", text)


def h2s(html):
    out = []
    for m in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.S):
        t = PUNCT.sub("", re.sub(r"<[^>]+>", "", m))
        t = re.sub(r"^[一二三四五六七八九十百\d]+[、.．]?", "", t)
        if t:
            out.append(t)
    return out


def paragraphs(html):
    ps = []
    for m in re.findall(r"<p[^>]*>(.*?)</p>", html, re.S):
        t = re.sub(r"<[^>]+>", "", m).strip()
        if len(t) >= 20:
            ps.append(t)
    return ps


def grams(s, n=12):
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def coverage(a, b):
    A, B = grams(a), grams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def longest_common(a, b, floor=30):
    """最长公共子串（后缀自动机太重，这里用渐进式滑窗，够用）。"""
    best, best_i = "", -1
    for i in range(len(a)):
        # 二分长度，快速跳过
        lo, hi = floor, min(len(a) - i, 400)
        found = 0
        while lo <= hi:
            mid = (lo + hi) // 2
            if a[i:i + mid] in b:
                found = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if found > len(best):
            best, best_i = a[i:i + found], i
    return best, best_i


def body_of(path):
    """取正文：单文件成品只比 ART 段，免得把工具条上的「复制正文」当内容。"""
    s = open(path, encoding="utf-8").read()
    m = re.search(r"<!--ART:BEGIN-->([\s\S]*?)<!--ART:END-->", s)
    return m.group(1) if m else s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--corpus", default="",
                    help="对照的稿件根目录，默认取稿件所在目录的上一级")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.target):
        sys.exit(f"[x] 找不到 {a.target}")
    html = body_of(a.target)
    me = plain(html)
    my_h2 = h2s(html)
    my_paras = paragraphs(html)

    corpus = os.path.abspath(a.corpus) if a.corpus else \
        os.path.dirname(os.path.dirname(os.path.abspath(a.target)))
    # 新形态：普瑞稿件/<日期>/<标题>.html；旧形态：普瑞稿件/<slug>/article.html
    pats = [os.path.join(corpus, "*", "*.html"),
            os.path.join(corpus, "*", "*", "article*.html")]
    others = sorted({p for pat in pats for p in glob.glob(pat)
                     if os.path.abspath(p) != os.path.abspath(a.target)})
    if not others:
        print("[ok] corpus 里没有其他稿件，无从比对（第一篇不构成同质化）")
        return 0

    warns, errs, infos = [], [], []
    pairs = []
    for p in others:
        other = body_of(p)
        name = os.path.relpath(os.path.dirname(p), corpus)
        cov = coverage(me, plain(other))
        pairs.append((cov, name, p))

    pairs.sort(reverse=True)
    print(f"对照 {len(pairs)} 篇已有稿件（12 字片段覆盖率）：")

    # 两站同稿：文字高度重合且 H2 序列完全一致，属正常，不计阻塞
    def h2_overlap(a, b):
        A, B = set(a), set(b)
        return len(A & B) / max(1, len(A | B))

    twins = set()
    for cov, name, path in pairs:
        if cov > 0.80 and h2_overlap(h2s(open(path, encoding="utf-8").read()), my_h2) >= 0.6:
            twins.add(os.path.abspath(path))

    for cov, name, path in pairs[:6]:
        tag = "  [两站同稿]" if os.path.abspath(path) in twins else ""
        print(f"  {cov:5.1%}  {name}{tag}")
        if os.path.abspath(path) in twins:
            continue
        if cov > 0.30:
            errs.append(f"与《{name}》文字重合 {cov:.0%}，超过 30%：换个写法，别复用同一批句子")
        elif cov > 0.15:
            warns.append(f"与《{name}》文字重合 {cov:.0%}，偏高（建议 <15%）")

    # 同稿两站版本不算同质化
    if twins:
        infos.append(f"{len(twins)} 篇与本稿文字重合 >80% 且 H2 一致，判为同一稿的两站版本，不计同质化")
    near = [x for x in pairs if x[0] > 0.80 and os.path.abspath(x[2]) not in twins]
    if near:
        errs.append(f"与 {len(near)} 篇重合 >80% 但 H2 不同：疑似整段搬运，必须重写正文")

    # 逐段查公共长片段
    shared = []
    for cov, name, path in pairs[:4]:
        if cov < 0.05 or os.path.abspath(path) in twins:
            continue
        blob = plain(open(path, encoding="utf-8").read())
        for para in my_paras:
            seg, _ = longest_common(para, blob, floor=30)
            if len(seg) >= 30:
                shared.append((len(seg), name, seg))
    shared.sort(reverse=True)
    seen = set()
    uniq = []
    for n, name, seg in shared:
        if seg[:16] in seen:
            continue
        seen.add(seg[:16])
        uniq.append((n, name, seg))
    if uniq:
        warns.append(f"有 {len(uniq)} 段与旧稿连续重合 ≥30 字，逐字相同的段落会形成全站模板指纹")
        print("\n重复片段（前 5 条）：")
        for n, name, seg in uniq[:5]:
            print(f"  [{n} 字] 《{name}》：{seg[:60]}…")

    # H2 撞名
    other_h2 = defaultdict(list)
    for p in others:
        if os.path.abspath(p) in twins:
            continue
        name = os.path.relpath(os.path.dirname(p), corpus)
        for t in h2s(open(p, encoding="utf-8").read()):
            other_h2[t].append(name)
    dup = [(t, v) for t, v in other_h2.items() if t in my_h2]
    if dup:
        warns.append(f"{len(dup)} 个 H2 与旧稿同名：{('、'.join(t for t,_ in dup[:4]))}")
        if a.verbose:
            for t, v in dup:
                print(f"  H2 重复：{t}（也出现在 {', '.join(v)}）")

    # boilerplate 逐字相同
    def boiler(ps):
        out = []
        for t in ps:
            if any(k in t for k in ("本文由", "不能替代", "免责", "仅供参考", "个体差异", "整理，依据")):
                out.append(t)
        return out

    mine = set(boiler(my_paras))
    hit = 0
    for p in others:
        if os.path.abspath(p) in twins:
            continue
        if mine & set(boiler(paragraphs(open(p, encoding="utf-8").read()))):
            hit += 1
    if mine and hit >= max(1, len(others) // 2):
        warns.append(f"编辑声明/免责声明与 {hit} 篇旧稿逐字相同：这两段最容易暴露模板，每篇换说法")

    # 素材复用
    def refs(html):
        urls = set(re.findall(r'href="(https?://[^"]+)"', html))
        return {u for u in urls if any(d in u for d in ("pubmed", "ncbi", "doi.org"))}

    myr = refs(html)
    if myr:
        cnt = defaultdict(int)
        for p in others:
            for u in refs(open(p, encoding="utf-8").read()) & myr:
                cnt[u] += 1
        reused = [u for u, c in cnt.items() if c >= 2]
        if reused:
            infos.append(f"{len(reused)} 条文献此前已用过两次以上：同站多篇引同一篇，AI 会认为是同一份材料改写的")

    # 结构指纹
    def shape(html):
        return (len(re.findall(r"<h2", html)),
                len(re.findall(r"<table", html)),
                len(re.findall(r"<h3", html)))

    my_shape = shape(html)
    same = [os.path.relpath(os.path.dirname(p), corpus) for p in others
            if os.path.abspath(p) not in twins and shape(open(p, encoding="utf-8").read()) == my_shape]
    if same and my_shape[0] >= 8:
        infos.append(f"结构与 {len(same)} 篇完全相同（H2 {my_shape[0]} / 表 {my_shape[1]} / H3 {my_shape[2]}）：同题材无妨，跨题材就该换骨架变体")

    print()
    for e in errs:
        print(f"[x] {e}")
    for w in warns:
        print(f"[!] {w}")
    for i in infos:
        print(f"[i] {i}")
    if not (errs or warns or infos):
        print("[ok] 没有发现同质化迹象")
    print(f"\n结论：{'有阻塞项' if errs else ('有提醒' if warns else '通过')}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
