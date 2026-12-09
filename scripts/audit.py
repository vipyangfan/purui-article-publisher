#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SEO / GEO 审计：照 AITDK 那两份报告的口径，对一篇文章逐项打分。

用法：
    python scripts/audit.py "<成品>.html"                # 审稿（离线，正文可控项）
    python scripts/audit.py <工作目录>/fields.json        # 字段一起读
    python scripts/audit.py https://www.pr020.com/ophthalmologyknowledge/1406   # 审已发布页面

离线模式只评「写稿能控制」的项；canonical / robots / sitemap / JSON-LD / og 这些
属于 CMS 模板，单列为「模板层」，不计分但会给出当前状态与整改路径。
"""
import argparse
import io
import json
import os
import re
import ssl
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

OWN = ("pr020.com", "purui020.com")
# 与 check.py 的 AUTH_DOMAINS 保持同步：国家官方发布 + 国际同行评审
AUTH = ("pubmed.ncbi.nlm.nih.gov", "ncbi.nlm.nih.gov", "cochranelibrary.com", "who.int",
        "nhc.gov.cn", "gov.cn", "nhsa.gov.cn", "nmpa.gov.cn", "chinacdc.cn",
        "cma.org.cn", "yiigle.com", "medjournals.cn", "gzzoc.org.cn",
        "news.cn", "xinhuanet.com", "people.com.cn", "cctv.com",
        "aao.org", "bmj.com", "nejm.org", "thelancet.com", "sciencedirect.com",
        "link.springer.com", "nature.com", "jamanetwork.com")

GENERIC_LINK = re.compile(r"^(点击这里|点击此处|这里|了解更多|more|read more|详情|查看)$", re.I)
PLACEHOLDER = re.compile(r"(lorem ipsum|待补充|待完善|TODO|xxxx|\{\{)", re.I)
PROMO_HEAD = re.compile(r"(一文读懂|必看|揭秘|超全|干货|收藏|速看)")


def text_of(html):
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", "", html)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def cjk_count(s):
    return len(re.findall(r"[\u4e00-\u9fa5]", s))


def sections(html):
    """按 h2 切段，返回 [(标题, 段内文字)]。"""
    parts = re.split(r"<h2[^>]*>", html, flags=re.I)
    out = []
    for p in parts[1:]:
        m = re.match(r"([\s\S]*?)</h2>([\s\S]*)", p, re.I)
        if not m:
            continue
        out.append((text_of(m.group(1)), m.group(2)))
    return out


class Audit:
    def __init__(self, title=""):
        self.title = title
        self.items = []          # (group, status, name, detail, weight)

    def add(self, group, status, name, detail, weight=1):
        self.items.append((group, status, name, detail, weight))

    def score(self, group):
        rows = [i for i in self.items if i[0] == group and i[1] != "skip"]
        if not rows:
            return None, 0, 0
        got = sum(r[4] * (1 if r[1] == "pass" else 0.5 if r[1] == "warn" else 0) for r in rows)
        full = sum(r[4] for r in rows)
        return round(100 * got / full), len([r for r in rows if r[1] == "pass"]), len(rows)


def grade(s):
    return "A 级（无已知障碍）" if s >= 90 else "B 级（有可改进项）" if s >= 75 else "C 级（需先修）" if s >= 60 else "D 级"


def audit_offline(html, fields):
    a = Audit(fields.get("title", ""))
    plain = text_of(html)
    cjk = cjk_count(plain)
    h2s = [text_of(m) for m in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", html, re.I)]
    h3s = [text_of(m) for m in re.findall(r"<h3[^>]*>([\s\S]*?)</h3>", html, re.I)]
    secs = sections(html)
    seo_title = (fields.get("seotitle") or fields.get("title") or "").strip()
    desc = (fields.get("description") or "").strip()
    kws = [k for k in re.split(r"[,，、\s]+", fields.get("keywords") or "") if k]
    # 体裁：介绍页（dept）的简介块与医生段天然比科普小节长，
    # 其余项口径不变——可核验性两套一样。
    genre = str(fields.get("genre") or "article").strip().lower()
    dept = genre in ("dept", "intro", "介绍页", "科室介绍")

    # ---------------- SEO：可抓取与外观
    n = len(seo_title)
    a.add("seo", "pass" if n <= 30 else "warn", "标题长度",
          f"{n} 字（建议 ≤30，超出会被截断）"
          + ("" if not seo_title else "：" + seo_title[:34]))
    nd = len(desc)
    a.add("seo", "pass" if 60 <= nd <= 120 else "warn", "Meta 描述",
          f"{nd} 字（建议 60—120，写清结论 + 一个数字）" if desc else "未填 description")
    a.add("seo", "pass" if 3 <= len(kws) <= 8 else "warn", "关键词",
          f"{len(kws)} 个（建议 3—8，主词 + 近义词 + 地域词）")
    a.add("seo", "pass" if not re.search(r"<h1[\s>]", html, re.I) else "fail", "H1 唯一",
          "正文无 H1（标题由后台字段输出，避免重复）" if not re.search(r"<h1[\s>]", html, re.I)
          else "正文里出现了 H1，会和后台标题重复")
    a.add("seo", "pass" if not PROMO_HEAD.search(seo_title) else "warn", "标题不营销化",
          "无「一文读懂/必看/揭秘」" if not PROMO_HEAD.search(seo_title) else "标题含营销词，改掉")

    # 层级顺序
    levels = [int(m) for m in re.findall(r"<h([1-6])[\s>]", html, re.I)]
    jump = any(b - a2 > 1 for a2, b in zip(levels, levels[1:]))
    a.add("seo", "warn" if jump else "pass", "标题层级",
          "层级连续，无跳级" if not jump else "有跳级（如 H2 直接到 H4），中间补 H3")

    # 图片
    imgs = re.findall(r"<img[^>]*>", html, re.I)
    no_alt = [i for i in imgs if not re.search(r'alt\s*=', i, re.I)]
    empty_alt = [i for i in imgs if re.search(r'alt\s*=\s*["\']\s*["\']', i, re.I)]
    if not imgs:
        a.add("seo", "skip", "图片与 alt", "正文无图，缩略图在后台单独上传（不计分）")
    else:
        a.add("seo", "fail" if no_alt else ("warn" if empty_alt else "pass"), "图片与 alt",
              f"{len(imgs)} 张 / 缺 alt {len(no_alt)} 张 / 空 alt {len(empty_alt)} 张")
    sized = [i for i in imgs if re.search(r'(width|height|style)\s*[:=]', i, re.I)]
    if imgs:
        a.add("seo", "pass" if len(sized) == len(imgs) else "warn", "图片尺寸",
              f"{len(sized)}/{len(imgs)} 张带宽高或样式（防布局抖动）", 0.6)

    # 链接
    anchors = re.findall(r"<a\b([^>]*)>([\s\S]*?)</a>", html, re.I)
    bad_href = [x for x in anchors if "javascript:" in x[0].lower() or not re.search(r"href\s*=", x[0], re.I)]
    generic = [x for x in anchors if GENERIC_LINK.match(text_of(x[1]))]
    links = re.findall(r'href="(https?://[^"]+)"', html)
    inner = [u for u in links if any(d in u for d in OWN)]
    outer = [u for u in links if not any(d in u for d in OWN)]
    auth = [u for u in outer if any(d in u for d in AUTH)]
    a.add("seo", "pass" if not bad_href else "fail", "链接可抓取",
          f"{len(anchors)} 个 <a> 全部可跟随" if not bad_href else f"{len(bad_href)} 个链接不可抓取")
    a.add("seo", "pass" if not generic else "warn", "链接文字",
          "无「点击这里」这类泛化文字" if not generic else f"{len(generic)} 处链接文字泛化")
    a.add("seo", "pass" if len(set(inner)) >= 3 else "warn", "站内链接",
          f"{len(set(inner))} 条（建议 ≥3，指向医生页/设备页/相关科室）")
    a.add("seo", "pass" if len(set(auth)) >= 2 else "fail", "权威外链",
          f"{len(set(auth))} 条（≥2，PubMed / 指南 / 卫健委 / 学会）")

    # 内容
    a.add("seo", "pass" if cjk >= 2200 else "fail", "内容深度",
          f"{cjk} 汉字（下限 2200）")
    a.add("seo", "pass" if not PLACEHOLDER.search(plain) else "fail", "无占位内容",
          "无 Lorem / 待补充 / TODO")
    a.add("seo", "pass" if html.count("<table") + html.count("<ul") >= 2 else "warn",
          "结构化内容", f"表格 {html.count('<table')} 个 / 列表 {html.count('<ul')} 个")
    a.add("seo", "pass" if len(html.encode("utf-8")) < 2 * 1024 * 1024 else "warn",
          "HTML 体积", f"{len(html.encode('utf-8')) // 1024} KB（Googlebot 上限 2 MB）", 0.5)

    # ---------------- GEO：可被 AI 摘录与归属
    head300 = plain[:300]
    ent = [x for x in ("普瑞", "番禺", "越秀") if x in head300]
    a.add("geo", "pass" if ent else "warn", "开头实体",
          f"前 300 字出现：{'、'.join(ent)}" if ent else "开头 300 字没点院区/院名")

    q = [h for h in h2s if h.rstrip().endswith(("？", "?"))]
    ratio = len(q) / max(len(h2s), 1)
    a.add("geo", "pass" if ratio >= 0.5 else "warn", "问句式标题",
          f"{len(q)}/{len(h2s)} 个 H2 是问句（{ratio:.0%}，建议 ≥50%；成品范例 11/14）")

    # 答案前置：H2 下第一个段落是否 ≤150 字、且不是「随着…」这类铺垫
    lead = 0
    for _, body in secs:
        m = re.search(r"<p[^>]*>([\s\S]*?)</p>", body, re.I)
        first = text_of(m.group(1)) if m else text_of(body)[:160]
        if first and len(first) <= 150 and not re.match(r"(随着|近年来|众所周知|在临床|很多人认为)", first):
            lead += 1
    a.add("geo", "pass" if secs and lead / len(secs) >= 0.7 else "warn", "答案前置",
          f"{lead}/{len(secs)} 节以 ≤150 字短答开头（建议 ≥70%，成品范例 14/14）")

    nums = len(re.findall(r"\d+(?:\.\d+)?", plain))
    dens = nums / max(cjk, 1) * 500
    a.add("geo", "pass" if dens >= 8 else "warn", "数字密度",
          f"每 500 字 {dens:.1f} 个数字（建议 ≥8，成品范例约 12.6）")

    cite = len(re.findall(r"(据|依据|引自|来源|指南|共识|系统综述|RCT|研究)", plain))
    a.add("geo", "pass" if len(set(auth)) >= 2 and cite >= 3 else "warn", "引用与归属",
          f"权威外链 {len(set(auth))} 条 / 归属表述 {cite} 处")

    sizes = [cjk_count(text_of(b)) for _, b in secs]
    avg = sum(sizes) / max(len(sizes), 1)
    cap = 700 if dept else 400          # 介绍页的简介块／医生段本来就更长
    a.add("geo", "pass" if 80 <= avg <= cap else "warn", "章节大小",
          f"平均每节 {avg:.0f} 字（建议 100—{300 if not dept else 600}）")

    has_evid = bool(re.search(r"证据(?:等级|强度|有多硬)", plain))
    a.add("geo", "pass" if has_evid else "fail", "证据强度段",
          "有专节说明哪条结论证据强、哪条弱" if has_evid else "缺证据强度段")

    has_edit = "本文由" in plain and ("不能替代" in plain or "不构成" in plain)
    a.add("geo", "pass" if has_edit else "fail", "编辑声明",
          "有「本文由××科整理…不能替代面诊」" if has_edit else "缺编辑声明")

    has_verify = bool(re.search(r"(资质怎么核实|执业登记|执业医师|医保定点)", plain))
    a.add("geo", "pass" if has_verify else "warn", "资质核验入口",
          "给出卫健委/医保查询路径" if has_verify else "没有可核验入口")

    faq = max(html.count("<h3"), plain.count("Q："))
    a.add("geo", "pass" if faq >= 6 else "warn", "FAQ 组数", f"{faq} 组（建议 ≥6）")

    # 医生页 URL 两站都形如 /Refractive-Surgery/18、/Cataract-Specialist/22，
    # 只认 Specialist 会把「-Surgery/18」这类医生页漏掉（介绍页的医生卡全中这一条）。
    docs = len([u for u in links if any(d in u for d in OWN)
                and re.search(r"(?:Specialist|doctor|physician|Surgery|zhuanjia)/\d+", u, re.I)])
    eq = len([u for u in links if any(d in u for d in OWN) and "/equipment/" in u])
    a.add("geo", "pass" if docs or eq else "warn", "实体内链",
          f"医生页 {docs} 条 / 设备页 {eq} 条")

    brand = [x for x in ("普瑞", "番禺", "越秀") if x in seo_title + desc + plain]
    a.add("geo", "pass" if len(brand) >= 1 else "warn", "品牌一致性",
          f"标题/描述/正文均出现：{'、'.join(brand)}" if brand else "三处都没出现院名")

    updated = fields.get("updated") or fields.get("publishtime") or ""
    a.add("geo", "pass" if updated else "warn", "更新时间",
          f"有可读时间：{updated}" if updated else "字段里没有更新时间（AI 偏好近期可验证的稿）", 0.5)

    # ---------------- 模板层：写稿改不了，发布后再验
    for name, detail in [
        ("canonical", "是否自引用绝对地址"),
        ("robots / noindex", "是否允许索引与被摘录"),
        ("XML sitemap", "robots.txt 是否声明 sitemap"),
        ("结构化数据", "Article / MedicalWebPage / FAQPage / Organization"),
        ("og / twitter", "分享卡片的标题与图"),
        ("hreflang", "医院站做单语即可，可忽略"),
        ("llms.txt", "可选，站级文件"),
        ("about / contact", "页脚是否有关于我们与联系方式"),
    ]:
        a.add("tpl", "skip", name, detail)
    return a


def audit_url(url):
    """已发布页面的整页审计：抓 HTML，看 head 与 schema。"""
    a = Audit()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
            code = r.status
            html = r.read().decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        a.add("seo", "fail", "HTTP 状态", f"打不开：{type(e).__name__}")
        return a, ""

    def meta(name):
        m = re.search(rf'<meta[^>]+name=["\']{name}["\'][^>]+content=["\']([^"\']*)', html, re.I)
        return m.group(1).strip() if m else ""

    t = re.search(r"<title[^>]*>([\s\S]*?)</title>", html, re.I)
    title = re.sub(r"\s+", " ", t.group(1)).strip() if t else ""
    a.title = title
    desc = meta("description")
    can = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', html, re.I)
    jsonld = re.findall(r"<script[^>]*application/ld\+json[^>]*>([\s\S]*?)</script>", html, re.I)
    types = sorted({x for b in jsonld for x in re.findall(r'"@type"\s*:\s*"([^"]+)"', b)})
    h1 = re.findall(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)

    plain = text_of(html)
    h2s = [text_of(x) for x in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", html, re.I)]
    h3s = [text_of(x) for x in re.findall(r"<h3[^>]*>([\s\S]*?)</h3>", html, re.I)]
    q = [h for h in h2s if h.rstrip().endswith(("？", "?"))]
    imgs = re.findall(r"<img[^>]*>", html, re.I)
    no_alt = [i for i in imgs if not re.search(r'alt\s*=', i, re.I)]
    inner = ([u for u in re.findall(r'href="(https?://[^"]+)"', html) if any(d in u for d in OWN)]
             + re.findall(r'href="(/[^"#?]+)"', html))
    ld = "\n".join(jsonld)
    author = bool(re.search(r'"author"\s*:', ld))
    dates = re.findall(r'"date(?:Published|Modified)"\s*:\s*"([^"]+)"', ld)
    lang = re.search(r"<html[^>]+lang=[\"']([^\"']+)", html, re.I)
    og_t = bool(re.search(r'property=["\']og:title["\']', html, re.I))
    og_i = bool(re.search(r'property=["\']og:image["\']', html, re.I))

    a.add("seo", "pass" if code == 200 else "fail", "HTTP 状态", f"{code}（爬虫可达）")
    a.add("seo", "pass" if not re.search(r"noindex", html, re.I) else "fail", "可索引",
          "无 noindex" if not re.search(r"noindex", html, re.I) else "有 noindex，AI 与搜索都抓不到")
    a.add("seo", "pass" if can and url.split("?")[0] in can.group(1) else "warn", "canonical",
          f"自引用：{can.group(1)}" if can else "没有 canonical")
    a.add("seo", "pass" if len(h1) == 1 else "warn", "H1 唯一", f"{len(h1)} 个")
    a.add("seo", "pass" if desc else "warn", "Meta 描述", f"{len(desc)} 字")
    main_title = re.split(r"\s+[-|–—]\s+|_", title)[0].strip()
    a.add("seo", "pass" if len(main_title) <= 60 else "warn", "主标题长度",
          f"{len(main_title)} 字（另加站点后缀 {len(title) - len(main_title)} 字）", 0.5)
    a.add("seo", "pass" if not no_alt else "warn", "图片 alt",
          f"{len(imgs)} 张 / 缺 alt {len(no_alt)} 张" if imgs else "页面无图", 0.7)
    a.add("seo", "pass" if len(set(inner)) >= 10 else "warn", "站内链接", f"{len(set(inner))} 条", 0.6)
    a.add("seo", "pass" if cjk_count(plain) >= 800 else "warn", "正文字数", f"{cjk_count(plain)} 汉字", 0.6)
    a.add("seo", "pass" if og_t and og_i else "warn", "og 分享信息",
          f"og:title {'有' if og_t else '缺'} / og:image {'有' if og_i else '缺'}", 0.6)
    a.add("seo", "pass" if lang else "warn", "语言声明", f'lang="{lang.group(1)}"' if lang else "html 没写 lang", 0.4)
    a.add("seo", "pass" if re.search(r"<main[\s>]", html, re.I) else "warn", "main 地标",
          "有 <main>" if re.search(r"<main[\s>]", html, re.I) else "无 <main>（模板层）", 0.4)

    a.add("geo", "pass" if {"Article", "MedicalWebPage"} & set(types) else "fail", "内容 schema",
          "、".join(types[:6]) or "没有 JSON-LD")
    a.add("geo", "pass" if "FAQPage" in types else "warn", "FAQ schema",
          "有 FAQPage" if "FAQPage" in types else "缺 FAQPage（FAQ 段拿不到富结果）")
    a.add("geo", "pass" if {"Organization", "MedicalOrganization", "Hospital"} & set(types) else "warn",
          "实体 schema", "有 Organization/Hospital" if {"Organization", "MedicalOrganization", "Hospital"} & set(types) else "缺实体 schema")
    a.add("geo", "pass" if re.search(r"sameAs", html) else "warn", "sameAs",
          "有外部档案互链" if re.search(r"sameAs", html) else "无 sameAs（AI 难确认实体身份）", 0.6)
    a.add("geo", "pass" if author else "warn", "作者署名", "schema 里有 author" if author else "schema 缺 author")
    a.add("geo", "pass" if dates else "warn", "新鲜度信号",
          f"datePublished/Modified：{dates[0][:10]}" if dates else "schema 缺日期（AI 偏好近期稿）", 0.7)
    a.add("geo", "pass" if q else "warn", "问句式标题", f"{len(q)}/{len(h2s)} 个 H2 是问句", 0.6)
    a.add("geo", "pass" if re.search(r"(about|guanyu|关于我们)", html, re.I) else "warn",
          "关于我们", "页脚有关于/联系入口" if re.search(r"(about|guanyu|关于我们)", html, re.I) else "没找到关于页面链接", 0.5)

    # 站级：robots.txt 是否声明 sitemap
    base = re.match(r"(https?://[^/]+)", url)
    if base:
        try:
            rq = urllib.request.Request(base.group(1) + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(rq, timeout=10, context=CTX) as r2:
                rb = r2.read(20000).decode("utf-8", "ignore")
            sm = re.search(r"(?im)^sitemap://s*(//S+)", rb)
            a.add("geo", "pass" if sm else "warn", "sitemap 声明",
                  f"sitemap：{sm.group(1)}" if sm else "robots.txt 未声明 sitemap", 0.5)
        except Exception:  # noqa: BLE001
            a.add("geo", "skip", "sitemap 声明", "robots.txt 取不到，跳过")

    return a, html


def report(a, target, out_path=None):
    seo, seo_pass, seo_n = a.score("seo")
    geo, geo_pass, geo_n = a.score("geo")
    lines = [f"# 文章审计 — {a.title or target}", "",
             f"- 对象：{target}",
             f"- SEO：{seo}/100 · {grade(seo)}（{seo_pass}/{seo_n} 项通过）",
             f"- GEO：{geo}/100 · {grade(geo)}（{geo_pass}/{geo_n} 项通过）", ""]
    icon = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "skip": "SKIP"}
    for g, label_ in (("seo", "SEO"), ("geo", "GEO"), ("tpl", "模板层（发布后确认，不计分）")):
        rows = [i for i in a.items if i[0] == g]
        if not rows:
            continue
        sc = a.score(g)[0]
        head = f"## {label_}" + (f" — {sc}/100" if sc is not None else "")
        lines += [head, ""]
        for _, st, name, detail, _w in rows:
            lines.append(f"- [{icon[st]}] {name}：{detail}")
        lines.append("")
    text = "\n".join(lines)
    if out_path:
        io.open(out_path, "w", encoding="utf-8").write(text + "\n")
    return text, seo, geo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-file", action="store_true", help="只打分数，不写 audit.md")
    args = ap.parse_args()

    t = args.target
    if t.startswith("http"):
        a, _ = audit_url(t)
    else:
        html = io.open(t, encoding="utf-8").read()
        fields = {}
        cand = os.path.join(os.path.dirname(os.path.abspath(t)), "fields.json")
        if os.path.exists(cand):
            fields = json.load(io.open(cand, encoding="utf-8"))
        else:
            # 单文件成品：字段藏在 head 的 <title>/<meta>，正文只取 ART 段
            def _m(n):
                mm = re.search(r'<meta name="%s" content="([^"]*)"' % n, html, re.I)
                return mm.group(1) if mm else ""
            tt = re.search(r"<title>([\s\S]*?)</title>", html, re.I)
            if tt or _m("description"):
                fields = {"title": tt.group(1).strip() if tt else "", "seotitle": _m("seotitle"),
                          "description": _m("description"), "keywords": _m("keywords"),
                          "site": _m("site"), "genre": _m("genre"),
                          "updated": _m("updated")}
                art = re.search(r"<!--ART:BEGIN-->([\s\S]*?)<!--ART:END-->", html)
                if art:
                    html = art.group(1)
        a = audit_offline(html, fields)
        if not a.title:
            a.title = fields.get("title", os.path.basename(t))

    out = args.out
    if args.no_file:
        out = ""
    elif not out and not t.startswith("http"):
        out = os.path.join(os.path.dirname(os.path.abspath(t)), "audit.md")
    text, seo, geo = report(a, t, out)

    # 终端摘要：只打非 PASS，避免刷屏
    print(f"SEO {seo}/100 ({grade(seo)}) · GEO {geo}/100 ({grade(geo)})")
    for _, st, name, detail, _w in a.items:
        if st in ("fail", "warn"):
            print(f"  [{'x' if st == 'fail' else '!'}] {name}：{detail}")
    hard = [i for i in a.items if i[1] == "fail"]
    print(f"\n明细：{out}" if out else "")
    print(f"阻塞 {len(hard)} 项")
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
