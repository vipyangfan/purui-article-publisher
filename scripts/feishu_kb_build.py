# -*- coding: utf-8 -*-
"""
feishu_kb_build.py —— 把抓取的原始 JSON 落成 data/feishu-kb 的离线镜像。

输入（node scripts/feishu_kb_sync.js 产出）：
    data/feishu-kb/_raw/tree.json      目录树（含 113 个附件链接）
    data/feishu-kb/_raw/<token>.json   每篇 docx 的抽取结果 {path,name,url,token,md,stats}

输出：
    data/feishu-kb/docs/<原目录>/<文档名>.md   每篇带 front-matter（kind/site/url/captured）
    data/feishu-kb/index.json                  文档清单 + 附件清单
    （随后再跑 python scripts/feishu_kb_rosters.py 生成 rosters.json）
"""
import glob
import io
import json
import os
import re
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KB = os.path.join(ROOT, "data", "feishu-kb")
RAW = os.path.join(KB, "_raw")
DOCS = os.path.join(KB, "docs")
ROOT_URL = "https://dqqslxaq2y.feishu.cn/drive/folder/ODCWfX6vAlyCCUdXQIXcXEg3nYf"
SKIP_FOLDERS = {"价格表"}   # 院方口径：价格表不抓不引


def kind_of(name, path):
    if name.startswith("索引"):
        return "index", "both"
    m = re.match(r"^(01|02|03|04|05)-", name)
    if not m:
        return "other", ""
    code = m.group(1)
    k = {"01": "hospital", "02": "dept", "03": "dept", "04": "doctor", "05": "doctor"}[code]
    if code == "01":
        site = "广州" if "广州" in name else "番禺"
    else:
        site = {"02": "广州", "03": "番禺", "04": "广州", "05": "番禺"}[code]
    return k, site


def main():
    if not os.path.exists(os.path.join(RAW, "tree.json")):
        raise SystemExit("[x] 没有 data/feishu-kb/_raw/tree.json：先跑 node scripts/feishu_kb_sync.js")
    tree = json.load(io.open(os.path.join(RAW, "tree.json"), encoding="utf-8"))
    today = datetime.date.today().isoformat()

    shutil.rmtree(DOCS, ignore_errors=True)
    os.makedirs(DOCS, exist_ok=True)

    docs = []
    for f in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        if os.path.basename(f) == "tree.json":
            continue
        d = json.load(io.open(f, encoding="utf-8"))
        path = d["path"]
        rel = path.split("/", 1)[1] if "/" in path else path
        segs = [re.sub(r'[\\/:*?"<>|]', "_", x) for x in rel.split("/")]
        out = os.path.join(DOCS, *segs[:-1], segs[-1] + ".md")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        k, site = kind_of(d["name"], path)
        fm = (
            "<!-- feishu-kb\n"
            f"name: {d['name']}\n"
            f"kind: {k}\n"
            f"site: {site}\n"
            f"path: {path}\n"
            f"url: {d['url']}\n"
            f"token: {d['token']}\n"
            f"captured: {today}\n"
            "-->\n\n"
        )
        body = f"# {d['name']}\n\n{d['md'].strip()}\n"
        io.open(out, "w", encoding="utf-8", newline="\n").write(fm + body)
        docs.append({
            "name": d["name"], "kind": k, "site": site, "path": rel,
            "file": os.path.relpath(out, KB).replace("\\", "/"),
            "url": d["url"], "token": d["token"], "chars": len(d["md"]),
            "captured": today,
        })

    atts = []
    for x in tree:
        if x.get("type") != "file":
            continue
        if any(seg in SKIP_FOLDERS for seg in x.get("path", "").split("/")):
            continue
        ext = os.path.splitext(x["name"])[1].lower().lstrip(".")
        atts.append({"name": x["name"], "folder": os.path.dirname(x["path"]),
                     "ext": ext, "url": x["url"], "token": x["token"]})

    index = {
        "_meta": {
            "purpose": "院内事实唯一来源：飞书「广州普瑞内容知识库」（AI 语料库-医院科室医生）50 篇 docx 的离线镜像。"
                       "写稿涉及医院/科室/医生/设备/资质时先读这里；价格表不在本库范围。",
            "source": ROOT_URL,
            "captured": today,
            "docs": len(docs),
            "attachments": len(atts),
            "rules": [
                "每条事实带来源级别：A=院方原件、B=院内知识库页、C=公开媒体报道；标「待补」「待核」的不得用于对外稿",
                "两院独立执业（越秀=广州普瑞眼科医院，番禺=广州番禺普瑞眼科医院），不写「总院」「分院」「院区」",
                "红线：不编造数据、病例、门诊场景、患者评价；不写竞品机构；不承诺疗效、不用绝对化表述",
                "价格表（飞书「价格表」目录）不抓不引",
            ],
            "refresh": "node scripts/feishu_kb_sync.js → python scripts/feishu_kb_build.py → python scripts/feishu_kb_rosters.py",
        },
        "docs": docs,
        "attachments": atts,
    }
    io.open(os.path.join(KB, "index.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(index, ensure_ascii=False, indent=1) + "\n")
    print(f"docs {len(docs)}  attachments {len(atts)}  -> {KB}")
    print("下一步：python scripts/feishu_kb_rosters.py")


if __name__ == "__main__":
    main()
