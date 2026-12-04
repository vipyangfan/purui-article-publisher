# -*- coding: utf-8 -*-
"""
refresh_kb.py —— 抓取两官网「医生团队 / 眼科设备」公开页，生成 data/hospital-kb.json。

只读公开前台页面（sitemap + 医生详情页结构化数据），不登录后台、不改任何线上内容。

数据来源：
    1) /sitemap.xml 里的医生详情页 URL（科室由 URL 段决定）
    2) 每个医生页的 schema.org Physician：name / jobTitle / knowsAbout
    3) /equipment 列表页的设备名与一句话说明

用法：
    python scripts/refresh_kb.py            # 抓取并写入 data/hospital-kb.json
    python scripts/refresh_kb.py --dry-run  # 只打印，不写文件
"""

import argparse
import json
import os
import re
import ssl
import sys
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# 官网简介里混着"更安心/开启新时代"这类营销语，入库前洗掉（清洗规则只在 build.py 维护一份）
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from build import clean_slogan  # noqa: E402
OUT = os.path.join(ROOT, "data", "hospital-kb.json")

SITES = {
    "pr": {"base": "https://www.pr020.com", "name": "广州番禺普瑞眼科医院", "label": "番禺院区"},
    "purui": {"base": "https://www.purui020.com", "name": "广州普瑞眼科医院", "label": "越秀院区"},
}

# 医生详情页 URL 段 → 科室（两站一致）
DEPT = {
    "Refractive-Surgery": "屈光手术专科",
    "Cataract-Specialist": "白内障专科",
    "Retinal-Specialist": "眼底病专科",
    "Glaucoma-Specialist": "青光眼专科",
    "Corneal-Specialist": "角膜病专科",
    "Ocular-Surface-Specialist": "眼表专科",
    "Specialist-in-Strabismus-and-Amblyopia": "斜视与小儿眼科",
    "Medical-Refraction": "视光及小儿眼科",
    "General-Ophthalmologist": "综合眼病专科",
    "Lacrimal-System-Specialist": "泪道专科",
}

# 术式/病种关键词 → 给医生与设备打标签
TAGS = {
    "全飞秒": ["全飞秒", "smile", "visumax"],
    "半飞秒": ["半飞秒", "lasik", "个性化切削", "地形图引导", "准分子", "激光治疗近视"],
    "ICL": ["icl", "晶体植入", "龙晶"],
    "老视": ["老视", "老花"],
    "白内障": ["白内障", "超声乳化", "人工晶体", "lensx", "飞秒激光辅助"],
    "眼底病": ["眼底", "视网膜", "黄斑", "糖网", "糖尿病视网膜", "玻璃体"],
    "青光眼": ["青光眼", "视野", "眼压", "ubm"],
    "角膜病": ["角膜", "圆锥角膜", "角膜移植", "交联"],
    "干眼": ["干眼", "眼表", "泪膜", "睑板腺"],
    "斜弱视": ["斜视", "弱视"],
    "近视防控": ["近视防控", "角膜塑形镜", "ok镜", "ok 镜", "离焦", "屈光发育档案"],
    "泪道": ["泪道", "流泪", "泪囊"],
    "验光配镜": ["验光", "配镜"],
}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def get(url, tries=2):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=30, context=CTX).read().decode("utf-8", "ignore")
        except Exception:
            pass
    return None


def plain(s):
    return re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", s or "")).strip()


def tags_of(text):
    low = (text or "").lower()
    return [k for k, kws in TAGS.items() if any(w in low for w in kws)]


def plain_sp(s):
    """保留英文/数字之间的空格（设备名常是「德国Zeiss IOL-Master 700」），
    只去掉中文之间的多余空白。"""
    t = re.sub(r"<[^>]+>", "", s or "")
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"(?<=[\u4e00-\u9fa5，。、；：（）])\s+(?=[\u4e00-\u9fa5，。、；：（）])", "", t)


def clean_name(name):
    """'朱斯平-白内障专家' → ('朱斯平', '白内障专家')"""
    n = (name or "").strip()
    m = re.match(r"^([\u4e00-\u9fa5·]{2,5})\s*[-—－_]\s*(.+)$", n)
    return (m.group(1), m.group(2).strip()) if m else (n, "")


def ld(html, want):
    out = []
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>([\s\S]*?)</script>', html):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        for item in (d if isinstance(d, list) else [d]):
            if isinstance(item, dict) and item.get("@type") == want:
                out.append(item)
    return out


def scrape_doctors(base):
    sm = get(base + "/sitemap.xml") or ""
    urls, seen = [], set()
    for loc in re.findall(r"<loc>([^<]+)</loc>", sm):
        m = re.search(r"/([A-Za-z-]+)/(\d+)$", loc)
        if not m or m.group(1) not in DEPT:
            continue
        if loc in seen:
            continue
        seen.add(loc)
        urls.append(loc)

    docs = []
    for url in urls:
        seg = re.search(r"/([A-Za-z-]+)/\d+$", url).group(1)
        dept = DEPT[seg]
        html = get(url)
        if not html:
            print("  [warn] 抓取失败", url)
            continue
        phys = ld(html, "Physician")
        if not phys:
            print("  [warn] 无 Physician 结构化数据", url)
            continue
        p = phys[0]
        name, note = clean_name(plain(p.get("name", "")))
        title = plain(p.get("jobTitle", ""))
        knows = plain(p.get("knowsAbout", ""))
        docs.append({
            "name": name,
            "title": title,
            "note": note,
            "dept": dept,
            "dept_page": f"{base}/{seg}",
            "url": url,
            "knows": knows[:200],
            "tags": tags_of(" ".join([name, title, note, knows])),
        })
    return docs


def scrape_equipment(base):
    html = get(base + "/equipment")
    out = []
    if not html:
        return out
    for block in re.split(r"<li[ >]", html):
        a = re.search(r'<a href="(/equipment/\d+)"', block)
        nm = re.search(r'<div class="tit">([\s\S]{1,60}?)</div>', block)
        ds = re.search(r'<div class="ftit">([\s\S]{1,150}?)(?:</div>|<a )', block)
        if not (a and nm):
            continue
        url = base + a.group(1)
        if any(e["url"] == url for e in out):
            continue
        name = plain_sp(nm.group(1))
        desc = plain_sp(ds.group(1))[:80] if ds else ""
        out.append({"name": name, "desc": clean_slogan(desc, name), "url": url,
                    "tags": tags_of(name + " " + desc)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    kb = {"_meta": {
        "scraped_at": date.today().isoformat(),
        "source": "官网 sitemap + 医生页 schema.org Physician + /equipment 列表，只读抓取",
        "note": "职称与擅长照抄官网，不改写、不补官网未公示的信息；名单随官网更新，定期 refresh",
    }}
    for key, s in SITES.items():
        doctors = scrape_doctors(s["base"])
        equips = scrape_equipment(s["base"])
        kb[key] = {
            "name": s["name"], "label": s["label"], "base": s["base"],
            "doctors": doctors, "equipment": equips,
            "dept_pages": {d: f"{s['base']}/{seg}" for seg, d in DEPT.items()},
        }
        print(f"[{key}] 医生 {len(doctors)} 人 / 设备 {len(equips)} 台")

    if a.dry_run:
        for key in SITES:
            print(f"\n== {key}  {kb[key]['name']}")
            for d in kb[key]["doctors"]:
                print(f"   {d['dept']:8s} {d['name']:4s} {d['title'][:30]:30s} {'/'.join(d['tags'])}")
            for e in kb[key]["equipment"]:
                print(f"   [设备] {e['name']} | {'/'.join(e['tags'])}")
        return

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(kb, f, ensure_ascii=False, indent=2)
    print(f"\n[ok] 写入 {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
