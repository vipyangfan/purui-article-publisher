# -*- coding: utf-8 -*-
"""import_facts.py —— 把院方内部整理的《广州普瑞眼科医院知识库.xlsx》导入 data/hospital-facts.json

与 refresh_kb.py 的分工：
  refresh_kb.py   抓官网，产出「官网公示」名单，用于医生/设备准入校验（check.py 依赖它）
  import_facts.py 读院方内部资料，产出「事实底稿」，补充官网没有的深度信息（教育背景、学会任职、
                  禁忌症、复查节奏、诊疗项目适用范围）

清洗原则（重要）：
  1. 「运营可用话术」「患者信任|口碑」列一律丢弃——那是话术，不是事实，进正文就是软文。
  2. 价格数字只写入 pricing 段，build.py 不为它提供占位符，正文写不到（运营查阅用）。
  3. 含「第一 / 唯一 / 最大 / 顶级 / 国家级 / 世界级」的荣誉标记 usable=false，不进正文。
  4. 「官方未公开××」当作空值，不写进 JSON，避免污染正文。
  5. 患者案例按风险分级，只有无姓名、无疗效数字的标 public=true。

用法：
    python scripts/import_facts.py "C:/Users/xxx/Downloads/广州普瑞眼科医院知识库.xlsx"
    python scripts/import_facts.py <xlsx> --dry-run      # 只打印统计，不写文件
"""

import json
import os
import re
import sys

try:
    import openpyxl
except ImportError:
    sys.exit("需要 openpyxl：pip install openpyxl")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "hospital-facts.json")
DEPT_OUT = os.path.join(ROOT, "data", "dept-map.json")

# 绝对化用语：荣誉/资质里出现即不进正文（广告法 + AI 判宣传稿）
ABSOLUTE = ["第一", "唯一", "最大", "最好", "最强", "顶级", "国家级", "世界级",
            "独家", "首创", "之最", "领先水平", "行业标杆"]
# 话术特征：这些列整列丢弃
DROP_COLS = ["运营可用话术", "患者信任|口碑", "运营参考话术"]

# 科室名归一：key = 统一简称，value = 两站正式名 + 各种别名
DEPT_MAP = {
    "屈光手术": {"purui": "屈光手术科", "pr": "屈光手术专科",
              "alias": ["屈光手术", "屈光手术科", "屈光手术专科", "屈光"]},
    "白内障": {"purui": "白内障科", "pr": "白内障专科",
             "alias": ["白内障", "白内障科", "白内障专科"]},
    "眼底病": {"purui": "眼底病科", "pr": "眼底病专科",
             "alias": ["眼底病", "眼底病科", "眼底病专科", "眼底"]},
    "青光眼": {"purui": "青光眼科", "pr": "青光眼专科",
             "alias": ["青光眼", "青光眼科", "青光眼专科"]},
    "视光及儿童眼病": {"purui": "视光及儿童眼病科", "pr": "视光及儿童眼病专科",
                 "alias": ["视光及儿童眼病", "视光及儿童眼病科", "视光及儿童眼病专科",
                           "视光及小儿眼科", "视光", "小儿眼科"]},
    "斜视与儿童眼病": {"purui": "视光及儿童眼病科", "pr": "斜弱视专科",
                 "alias": ["斜视与儿童眼病", "斜弱视专科", "斜弱视", "斜视"]},
    "角膜及眼表": {"purui": "角膜及眼表疾病科", "pr": "角膜病专科",
               "alias": ["角膜及眼表", "角膜及眼表疾病科", "角膜病专科", "角膜病", "眼表疾病"]},
    "眼整形与泪道": {"purui": "眼整形与泪道疾病科", "pr": "综合眼病专科",
                "alias": ["眼整形与泪道", "眼整形与泪道疾病科", "眼整形与泪道病", "泪道疾病", "眼整形"]},
    "眼眶病": {"purui": "眼眶病与眼肿瘤科", "pr": "综合眼病专科",
             "alias": ["眼眶病", "眼眶病与眼肿瘤科", "眼眶病与眼肿瘤"]},
    "低视力与视觉康复": {"purui": "视光及儿童眼病科", "pr": "视光及儿童眼病专科",
                  "alias": ["低视力与视觉康复", "低视力"]},
    "综合眼病": {"purui": "综合眼病专科", "pr": "综合眼病专科",
              "alias": ["综合眼病", "综合眼病专科"]},
}

# 医生职级：用户口径「只写比较出名的主任教授」→ 默认只放副主任医师及以上
RANK_TITLE = [("主任医师", 3), ("副主任医师", 2), ("主治医师", 1), ("住院医师", 0), ("医师", 0)]
NOT_DOCTOR = ["验光师", "技师", "视光师"]  # 非医师职称，不参与点名


def clean(v):
    """去空白、「官方未公开××」转空。保留单元格内换行——条目分隔全靠它。"""
    if v is None:
        return ""
    s = str(v).replace("\u3000", " ").strip()
    s = re.sub(r"[ \t]+", " ", s)          # 压空格，但不动 \n
    s = re.sub(r"\n{2,}", "\n", s)
    s = re.sub(r"(?<=[\u4e00-\u9fa5]),\s*", "，", s)   # 中文里的半角逗号→全角
    s = re.sub(r"(?<=[\u4e00-\u9fa5])\s*;\s*", "；", s)
    if not s or s.startswith("官方未公开") or s in ("-", "—", "/", "无"):
        return ""
    return s


def is_public_honor(name):
    return not any(w in name for w in ABSOLUTE)


def read_sheet(wb, name):
    """读成 [{列名: 值}]，表头取第 1 行，跳过全空行。"""
    if name not in wb.sheetnames:
        print(f"[!] 缺少工作表：{name}", file=sys.stderr)
        return []
    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    head = [clean(c) for c in rows[0]]
    out = []
    for r in rows[1:]:
        if not any(clean(c) for c in r):
            continue
        d = {}
        for i, h in enumerate(head):
            if h and i < len(r):
                d[h] = clean(r[i])
        out.append(d)
    return out


def col(d, *names):
    """按候选列名取值（列名里的 | 与 / 常被改写）。"""
    for n in names:
        if n in d and d[n]:
            return d[n]
    for k, v in d.items():
        if any(n == k.replace(" ", "") for n in names) and v:
            return v
    return ""


def norm_dept(raw):
    """科室名 → 统一 key。命中不了就原样返回。"""
    t = (raw or "").strip()
    if not t:
        return ""
    for key, m in DEPT_MAP.items():
        if t in m["alias"] or t == key:
            return key
    for key, m in DEPT_MAP.items():
        if any(a and a in t for a in m["alias"]):
            return key
    return t


def doctor_rank(title):
    """职级。必须先判「副主任医师」——它含「主任医师」子串，顺序错了全变正高。"""
    t = title or ""
    if "副主任医师" in t:
        return 2
    if "主任医师" in t:
        return 3
    if "主治医师" in t:
        return 1
    if "住院医师" in t or "医师" in t:
        return 0
    return 0


# 职务词：出现在「科室|职务」列里，但不是科室名
_DUTY = ["院长", "副院长", "主任", "副主任", "学科带头人", "负责人", "带教专家",
         "集团专家", "专家", "住院部", "医务", "护理"]


def parse_dept(raw):
    """「科室|职务」列 → 统一科室 key。

    这一列混着科室与职务（「院长/白内障学科带头人」「集团带教专家/副主任医师/屈光科主任」），
    逐段剥掉职务词，取第一个能对上科室表的分段；都对不上就返回去噪后的原值。
    """
    t = (raw or "").strip()
    if not t:
        return ""
    segs = [s.strip() for s in re.split(r"[/、，,]", t) if s.strip()]
    for s in segs:
        key = norm_dept(s)
        if key in DEPT_MAP:
            return key
    for s in segs:
        s2 = s
        for w in _DUTY:
            s2 = s2.replace(w, "")
        s2 = s2.strip()
        if s2:
            key = norm_dept(s2)
            if key in DEPT_MAP:
                return key
    return ""


def site_key(raw):
    """院区写法归一。注意「越秀院区（番禺院区亦以其领衔）」这类要判成两站都有。"""
    t = raw or ""
    if "两院" in t or "通用" in t:
        return "both"
    has_py, has_yx = "番禺" in t, "越秀" in t
    if has_py and has_yx:
        return "both"
    if has_py:
        return "pr"
    if has_yx:
        return "purui"
    if "集团" in t:
        return "group"
    return "both"


def case_level(text):
    """患者案例分级，返回 (级别, 理由列表)。

    public    无姓名、无任何数字，可直接写进正文（描述现象，不点人）
    alias     化名或仅有称谓，须院方确认授权后使用
    restricted 真实姓名 / 精确视力 / 度数 / 年龄+籍贯，一律不进正文
    """
    risks = []
    if re.search(r"(容锦|碧月|志华|阿姨|大叔|女士|先生|小[陈姚杨张李王刘黄杜苏])", text):
        risks.append("含称谓或姓名")
    if re.search(r"\d+\.\d", text):
        risks.append("含精确视力数值")
    if re.search(r"\d{3,4}\s*度", text):
        risks.append("含具体度数")
    if re.search(r"\d{2}\s*岁", text):
        risks.append("含年龄")
    if re.search(r"(聋哑|残障|残疾|低保|特困|摆摊)", text):
        risks.append("含可识别弱势特征")

    hard = {"含精确视力数值", "含具体度数", "含可识别弱势特征"}
    if not risks:
        return "public", []
    if hard & set(risks) or ("含称谓或姓名" in risks and "含年龄" in risks):
        return "restricted", risks
    if "含称谓或姓名" in risks or "含年龄" in risks:
        return "alias", risks
    return "alias", risks


def build(xlsx, dry=False):
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    facts = {
        "_meta": {
            "source": os.path.basename(xlsx),
            "purpose": "院方内部整理的事实底稿，用于补充官网没有的深度信息；不作为对外引用依据",
            "policy": "已剔除运营话术、患者口碑、绝对化荣誉；价格仅内部参考，正文不可写",
            "sheets": len(wb.sheetnames),
        }
    }
    stat = {}

    # ---- 医院概况
    rows = read_sheet(wb, "医院概况")
    facts["overview"] = [{"id": col(r, "编号"), "category": col(r, "分类"),
                          "item": col(r, "项目"), "value": col(r, "内容")} for r in rows]
    stat["overview"] = len(rows)

    # ---- 发展历程
    rows = read_sheet(wb, "发展历程")
    facts["timeline"] = [{"date": col(r, "时间"), "event": col(r, "事件")} for r in rows]
    stat["timeline"] = len(rows)

    # ---- 院区与就诊（按院区分组，通用项单独放）
    rows = read_sheet(wb, "院区与就诊")
    sites = {"purui": {}, "pr": {}, "common": []}
    for r in rows:
        sk = site_key(col(r, "院区"))
        item, val = col(r, "项目"), col(r, "内容")
        if not item or not val:
            continue
        if sk in ("purui", "pr"):
            sites[sk][item] = val
        else:
            sites["common"].append({"item": item, "value": val})
    facts["sites"] = sites
    stat["sites"] = f"{len(sites['purui'])}/{len(sites['pr'])}/{len(sites['common'])}"

    # ---- 专家团队（丢「患者信任|口碑」列）
    rows = read_sheet(wb, "专家团队")
    docs = []
    for r in rows:
        name = col(r, "姓名")
        if not name:
            continue
        title = col(r, "职称")
        dept_raw = col(r, "科室|职务", "科室/职务")
        docs.append({
            "id": col(r, "编号"),
            "name": name,
            "level": col(r, "层级"),
            "dept_raw": dept_raw,
            "dept": parse_dept(dept_raw),
            "title": title,
            "site": site_key(col(r, "院区")),
            "site_raw": col(r, "院区"),
            "rank": doctor_rank(title),
            "is_doctor": not any(w in title for w in NOT_DOCTOR),
            "edu": col(r, "教育背景"),
            "former": col(r, "原单位任职"),
            "career": col(r, "从医经历"),
            "society": col(r, "学会|社会任职", "学会/社会任职"),
            "honors": col(r, "荣誉奖项"),
            "academic": col(r, "学术成果"),
            "volume": col(r, "手术量|诊疗量", "手术量/诊疗量"),
            "cert": col(r, "认证资质"),
            "charity": col(r, "公益援外"),
            "specialty": col(r, "擅长领域"),
        })
    facts["doctors"] = docs
    stat["doctors"] = f"{len(docs)}（可点名 {sum(1 for d in docs if d['rank'] >= 2 and d['is_doctor'])}）"

    # ---- 科室与诊疗
    rows = read_sheet(wb, "科室与诊疗")
    facts["departments"] = [{
        "name": col(r, "科室"), "dept": norm_dept(col(r, "科室")),
        "site": site_key(col(r, "院区")), "lead": col(r, "领衔专家"),
        "scope": col(r, "诊疗范围"), "tech": col(r, "技术|设备", "技术/设备"),
    } for r in rows]
    stat["departments"] = len(rows)

    # ---- 诊疗项目
    rows = read_sheet(wb, "诊疗项目")
    facts["services"] = [{
        "id": col(r, "编号"), "dept": norm_dept(col(r, "专科")), "dept_raw": col(r, "专科"),
        "site": site_key(col(r, "院区")), "item": col(r, "诊疗项目"),
        "audience": col(r, "适用人群|病种", "适用人群/病种"),
        "tech": col(r, "关键技术与设备"), "note": col(r, "说明"),
    } for r in rows]
    stat["services"] = f"{len(rows)}（两院区 {sum(1 for x in facts['services'] if x['site'] == 'both')}）"

    # ---- 设备与技术
    rows = read_sheet(wb, "设备与技术")
    facts["equipment"] = [{
        "id": col(r, "编号"), "name": col(r, "设备|技术", "设备/技术"),
        "category": col(r, "类别"), "site": site_key(col(r, "院区")),
        "desc": col(r, "说明"),
    } for r in rows]
    stat["equipment"] = len(rows)

    # ---- 检查与流程
    rows = read_sheet(wb, "检查与流程")
    facts["workflow"] = [{
        "id": col(r, "编号"), "type": col(r, "类型"), "item": col(r, "项目"),
        "site": site_key(col(r, "院区")), "detail": col(r, "内容"),
    } for r in rows]
    stat["workflow"] = len(rows)

    # ---- 服务与公益（案例单独分级）
    rows = read_sheet(wb, "服务与公益")
    facts["charity"] = []
    cases = []
    for r in rows:
        cat = col(r, "分类")
        item, detail = col(r, "项目"), col(r, "内容")
        if not item:
            continue
        if cat == "患者心声":
            level, risks = case_level(detail)
            cases.append({
                "id": col(r, "编号"), "item": item, "summary": detail,
                "level": level, "public": level == "public", "risk": risks,
            })
        elif cat in ("公益项目", "公益荣誉", "公益活动", "服务承诺", "服务模式"):
            facts["charity"].append({"id": col(r, "编号"), "category": cat,
                                     "item": item, "value": detail})
    facts["cases"] = cases
    stat["cases"] = f"{len(cases)} 条（可直接引用 {sum(1 for c in cases if c['public'])}）"

    # ---- 资质荣誉（绝对化标记不可用）
    rows = read_sheet(wb, "资质荣誉")
    facts["honors"] = []
    for r in rows:
        name = col(r, "名称")
        if not name:
            continue
        ok = is_public_honor(name)
        facts["honors"].append({
            "name": name, "site": site_key(col(r, "院区")),
            "usable": ok, "reason": "" if ok else "含绝对化用语，正文不写",
        })
    stat["honors"] = f"{len(facts['honors'])}（可用 {sum(1 for h in facts['honors'] if h['usable'])}）"

    # ---- 合作·学术·科研
    rows = read_sheet(wb, "合作·学术·科研")
    facts["academic"] = [{
        "id": col(r, "编号"), "owner": site_key(col(r, "归属")),
        "owner_raw": col(r, "归属"), "category": col(r, "分类"),
        "expert": col(r, "相关专家"), "event": col(r, "事项"), "detail": col(r, "内容"),
    } for r in rows]
    stat["academic"] = len(rows)

    # ---- 疾病与术式（宽表取有料的列）
    rows = read_sheet(wb, "疾病与术式(子模块)") or read_sheet(wb, "疾病与术式")
    facts["diseases"] = [{
        "id": col(r, "编号"), "name": col(r, "名称"),
        "dept": norm_dept(col(r, "所属科室")), "type": col(r, "类型"),
        "definition": col(r, "定义"), "symptoms": col(r, "症状"),
        "exam": col(r, "检查"), "diagnosis": col(r, "诊断"),
        "treatment": col(r, "治疗"), "prevention": col(r, "预防"),
        "cautions": col(r, "注意事项"), "indication": col(r, "适应症"),
        "contraindication": col(r, "禁忌症"), "surgery": col(r, "手术方式"),
        "preop": col(r, "术前准备"), "postop": col(r, "术后注意"),
        "key": col(r, "重要信息"), "source": col(r, "来源"),
    } for r in rows]
    stat["diseases"] = (f"{len(rows)}（有禁忌症 "
                        f"{sum(1 for x in facts['diseases'] if x['contraindication'])}）")

    # ---- 优势与信任：只留「事实依据」，话术整列丢弃
    rows = read_sheet(wb, "优势与信任(运营)") or read_sheet(wb, "优势与信任")
    facts["trust"] = [{
        "id": col(r, "编号"), "dimension": col(r, "维度"),
        "point": col(r, "优势|信任点", "优势/信任点"), "fact": col(r, "事实依据"),
    } for r in rows if col(r, "事实依据")]
    stat["trust"] = len(facts["trust"])

    # ---- FAQ：只留「事实依据」，话术整列丢弃
    rows = read_sheet(wb, "FAQ运营话术库") or read_sheet(wb, "FAQ")
    facts["faq"] = [{
        "id": col(r, "编号"), "topic": col(r, "主题"),
        "question": col(r, "患者常问"), "fact": col(r, "事实依据"),
    } for r in rows if col(r, "事实依据")]
    stat["faq"] = len(facts["faq"])

    # ---- 价格：仅运营参考，build.py 不提供占位符
    rows = read_sheet(wb, "价格与医保")
    facts["pricing_internal_only"] = [{
        "id": col(r, "编号"), "category": col(r, "分类"), "item": col(r, "项目"),
        "value": col(r, "内容"), "scope": col(r, "口径说明"),
    } for r in rows]
    stat["pricing"] = f"{len(rows)}（不进正文）"
    facts["_meta"]["warning"] = "pricing_internal_only 仅供运营查阅；正文写价格会被 check.py 拦截"

    if dry:
        print("=== 导入统计（dry-run，未写文件）===")
        for k, v in stat.items():
            print(f"  {k:14} {v}")
        return facts

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=1)
    with open(DEPT_OUT, "w", encoding="utf-8") as f:
        json.dump(DEPT_MAP, f, ensure_ascii=False, indent=1)

    # 回填 imported_at（用文件系统时间，避免手写日期过期）
    import datetime
    facts["_meta"]["imported_at"] = datetime.date.today().isoformat()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=1)

    print("=== 导入完成 ===")
    for k, v in stat.items():
        print(f"  {k:14} {v}")
    print(f"\n  → {OUT}\n  → {DEPT_OUT}")
    return facts


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    build(args[0], dry="--dry-run" in sys.argv)


if __name__ == "__main__":
    main()
