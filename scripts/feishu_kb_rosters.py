"""从 data/feishu-kb/docs 的 md 派生 rosters.json（两院站点事实 / 医生名单 / 设备 / 科室）。
给 check.py 与 build.py 做准入校验用；不新增任何知识，只把飞书文档里已写的字段提出来。
"""
import json, os, re, io, glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KB = os.path.join(ROOT, "data", "feishu-kb")
DOCS = os.path.join(KB, "docs")
OUT = os.path.join(KB, "rosters.json")

SITE_BY_CN = {"广州": "purui", "番禺": "pr"}


def read_doc(p):
    s = io.open(p, encoding="utf-8").read()
    m = re.match(r"<!-- feishu-kb\n(.*?)\n-->\n*", s, re.S)
    meta = {}
    if m:
        for ln in m.group(1).split("\n"):
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()
        s = s[m.end():]
    return meta, s


def tables_in(section):
    """返回 section 内所有 markdown 表：[[cell,...], ...]"""
    rows = []
    for ln in section.split("\n"):
        t = ln.strip()
        if not t.startswith("|"):
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    # 分表：遇到新表头（首行）时无法判断，简化成逐行返回
    return rows


def section_of(s, key):
    """按 '## 标题' 取一节；返回 (title, body) 列表（可能有多个）"""
    out = []
    parts = re.split(r"\n##\s+", "\n" + s)
    for p in parts:
        if not p.strip():
            continue
        head, _, body = p.partition("\n")
        if key in head:
            out.append((head.strip(), body))
    return out


def parse_equipment(section_body, site, src, col_hint=("设备", "平台")):
    eqs = []
    lines = [l.strip() for l in section_body.split("\n") if l.strip().startswith("|")]
    i = 0
    while i < len(lines):
        # 找表头
        if i + 1 < len(lines) and re.fullmatch(r"\|[\s\-:|]+\|", lines[i + 1].strip()):
            header = [c.strip() for c in lines[i].strip("|").split("|")]
            ci = None
            for idx, h in enumerate(header):
                if any(k in h for k in col_hint):
                    ci = idx
                    break
            j = i + 2
            while j < len(lines):
                cells = [c.strip() for c in lines[j].strip("|").split("|")]
                if ci is not None and ci < len(cells):
                    nm = cells[ci].strip("「」* ")
                    if nm and nm not in ("—", "-", "待补", "待核") and len(nm) >= 3:
                        for part in re.split(r"[、；;]", nm):
                            part = part.strip("「」* ")
                            if len(part) >= 3:
                                eqs.append({"name": part, "site": site, "src": src})
                j += 1
            i = j
        else:
            i += 1
    return eqs


def main():
    sites = {}
    doctors = []
    equipment = []
    depts = []
    warnings = []

    for p in sorted(glob.glob(os.path.join(DOCS, "**", "*.md"), recursive=True)):
        meta, body = read_doc(p)
        rel_doc = os.path.relpath(p, DOCS).replace("\\", "/")
        kind = meta.get("kind", "")
        site = SITE_BY_CN.get(meta.get("site", ""), "")
        name = meta.get("name", "")

        if kind == "hospital":
            rows = tables_in(section_of(body, "基本信息")[0][1] if section_of(body, "基本信息") else body)
            d = {}
            for r in rows:
                if len(r) >= 2:
                    d[r[0]] = r[1]
            sites[site] = {
                "full_name": d.get("机构全称", ""),
                "addr": d.get("院址", ""),
                "tel": "" if d.get("咨询电话", "").strip() in ("待补", "待核", "—", "") else re.sub(r"\s+", "", d.get("咨询电话", "")),
                "hours": d.get("营业时间", ""),
                "note": d.get("对外统一称谓", ""),
                "doc": rel_doc,
            }
            for sec_title, sec_body in section_of(body, "设备"):
                equipment += parse_equipment(sec_body, site, name)

        elif kind == "dept":
            dept = re.sub(r"^0[23]-[^-]+-", "", name)
            depts.append({"name": dept, "site": site, "doc": meta.get("file", "")})
            for sec_title, sec_body in section_of(body, "设备"):
                equipment += parse_equipment(sec_body, site, name)

        elif kind == "doctor":
            rows = tables_in(section_of(body, "基本信息")[0][1] if section_of(body, "基本信息") else "")
            d = {}
            for r in rows:
                if len(r) >= 2:
                    d[r[0]] = r[1]
            title = d.get("职称", "")
            post = d.get("职务", "")
            if "副主任医师" in title:
                rank = "副高"
            elif "主任医师" in title:
                rank = "正高"
            elif "医师" in title:
                rank = "中级及以下"
            else:
                rank = "未知"
            _post = re.sub(r"(广州普瑞眼科医院|广州番禺普瑞眼科医院|普瑞眼科(?!医院)|广州院区|番禺院区)", "|", post or "")
            dept_hit = re.findall(r"([\u4e00-\u9fa5A-Za-z]{2,12}?(?:科|中心))", _post)
            doctors.append({
                "name": re.sub(r"^0[45]-[^-]+-", "", name),
                "site": site,
                "title": title,
                "rank": rank,
                "post": post,
                "dept": "、".join(dict.fromkeys(dept_hit)) if dept_hit else "",
                "doc": rel_doc,
            })

    # 去重设备
    seen = set()
    eq2 = []
    for e in equipment:
        key = (e["site"], e["name"])
        if key in seen:
            continue
        seen.add(key)
        eq2.append(e)

    for s in ("purui", "pr"):
        if s not in sites:
            warnings.append(f"缺 {s} 医院介绍文档，站点事实为空")

    out = {
        "_meta": {
            "purpose": "从 data/feishu-kb 的文档派生出的结构化名单，供 check.py / build.py 做准入与跨院校验；手工改会被重建覆盖。",
            "generated_from": "data/feishu-kb/docs",
            "rules": [
                "医生准入以 04/05 医生介绍文档在册为准；职称照文档原文，rank 只做提示不替代人工判断",
                "设备取自科室/医院文档的「设备」小节表格",
                "站点电话/地址/营业时间取自医院介绍文档；标「待补」的留空",
            ],
            "warnings": warnings,
        },
        "sites": sites,
        "doctors": doctors,
        "depts": depts,
        "equipment": eq2,
    }
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("sites", list(sites), "doctors", len(doctors), "depts", len(depts), "equipment", len(eq2), "warn", len(warnings))


if __name__ == "__main__":
    main()
