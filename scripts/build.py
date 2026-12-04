# -*- coding: utf-8 -*-
"""
build.py —— 把「一篇 Markdown 文章」编译成普瑞两站后台可直接粘贴 / 可直发的成品包。

用法：
    python build.py article.md                 # 输出到 output/<slug>/
    python build.py article.md --out dist      # 指定输出根目录
    python build.py article.md --fragment-only # 只输出正文片段 article.html

产物（默认 output/<slug>/）：
    article.html   纯正文 HTML 片段：后台编辑器里「源码模式」粘贴，或整段复制
    preview.html   带站点 CSS 的预览页 + 一键复制正文按钮
    fields.json    后台表单字段（标题/栏目/SEO/摘要/缩略图/正文），发布时逐项照着填
    copy.txt       同 article.html，方便命令行 copy / 微信传稿

设计约束（普瑞两站实测）：
    1) 站点全局 reset 会清掉 ul 的圆点和 blockquote 样式 → 所有样式必须内联
    2) 正文容器只有 h3 / img 有站内样式，h2/p/table/li 全是浏览器默认 → 内联覆盖
    3) 后台 content 字段原样存储、原样输出，不做过滤 → 只允许白名单标签，禁 script/iframe/style 标签
"""

import argparse
import html as _html
import json
import os
import re
import sys

# ---------------------------------------------------------------- 站点/栏目

SITES = {
    "pr": {
        "name": "广州番禺普瑞眼科医院",
        "short": "番禺普瑞",
        "label": "番禺院区",
        "city": "广州市",
        "base": "https://www.pr020.com",
        "tel": "020-22880539",
        "addr": "广东省广州市番禺区东环街东艺路137号（金山谷意库南门）",
        "hours": "上午 08:00-12:00 / 下午 13:30-17:30（无节假日）",
        "dept": "屈光手术、白内障、眼底病、青光眼、角膜病、斜弱视、泪道、视光、眼表、综合眼病",
        "grade": "",                        # 官网未公示医院等级，留空不写（不臆造）
        "insurance": "广州医保定点医院",
        "channel_prefix": {
            44: "ophthalmologyknowledge",
            43: "faq",
            46: "company-news",
            45: "academicexchange",
            50: "tzgg",
        },
    },
    "purui": {
        "name": "广州普瑞眼科医院",
        "short": "广州普瑞",
        "label": "越秀院区",
        "city": "广州市",
        "base": "https://www.purui020.com",
        "tel": "020-83299988",
        "addr": "广州市越秀区侨光路8号B座（地铁2/6号线海珠广场站F口50米）",
        "hours": "上午 08:30-12:00 / 下午 14:00-17:30（无节假日）",
        "dept": "屈光手术、白内障、眼底病、青光眼、视光及小儿眼科、角膜及眼表疾病、眼整形与泪道、眼眶病与眼肿瘤、综合眼病",
        "grade": "国家三级专科医院",
        "insurance": "广州医保定点医院",
        "channel_prefix": {
            44: "ophthalmologyknowledge",
            43: "faq",
            46: "company-news",
            45: "academicexchange",
            50: "tzgg",
        },
    },
}

# 栏目名 → channel_id（两站主内容栏目 ID 一致）
CHANNELS = {
    "眼科知识": 44,
    "常见问答": 43,
    "公司新闻": 46,
    "院区新闻": 46,
    "学术交流": 45,
    "通知公告": 50,
}

# ---------------------------------------------------------------- 样式表
# 调样式只改这里。颜色取站点主题色：#0081CC 主蓝 / #6FBA2C 辅绿 / #F39800 橙

C = {
    "main": "#0081CC",
    "main_dark": "#0B5C93",
    "accent": "#6FBA2C",
    "ink": "#1B2733",
    "body": "#3D3D3D",
    "muted": "#8A8A8A",
    "line": "#DDE7F0",
    "bg_soft": "#F4F9FF",
}

S = {
    "p": f"margin:0 0 18px;font-size:16px;line-height:1.9;color:{C['body']};text-align:justify;",
    "lead": (
        f"margin:0 0 20px;padding:14px 16px;background:{C['bg_soft']};"
        f"border-left:4px solid {C['main']};border-radius:6px;"
        f"font-size:16px;line-height:1.9;color:{C['ink']};text-align:justify;"
    ),
    "h2": (
        f"margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid {C['main']};"
        f"font-size:20px;line-height:1.5;font-weight:700;color:{C['ink']};"
    ),
    "h3": (
        f"margin:26px 0 12px;font-size:17px;line-height:1.6;font-weight:700;"
        f"color:{C['main_dark']};"
    ),
    "h4": f"margin:20px 0 10px;font-size:16px;line-height:1.6;font-weight:700;color:{C['ink']};",
    # 列表：站点全局 reset 会清掉默认圆点，这里用内联 list-style 强制恢复
    "ul": "margin:0 0 18px;padding:0 0 0 22px;list-style:disc outside;",
    "li": (
        f"margin:0 0 10px;list-style:disc outside;"
        f"font-size:16px;line-height:1.9;color:{C['body']};text-align:justify;"
    ),
    "ol": "margin:0 0 18px;padding:0 0 0 24px;list-style:decimal outside;",
    "ol_li": (
        f"margin:0 0 10px;list-style:decimal outside;"
        f"font-size:16px;line-height:1.9;color:{C['body']};text-align:justify;"
    ),
    "table_wrap": "margin:0 0 22px;overflow-x:auto;",
    "table": (
        f"width:100%;border-collapse:collapse;font-size:15px;line-height:1.6;"
        f"border:1px solid {C['line']};background:#fff;"
    ),
    "th": (
        f"padding:10px 12px;background:#EAF4FC;color:{C['main_dark']};font-weight:700;"
        f"text-align:left;border:1px solid {C['line']};white-space:nowrap;"
    ),
    "td": f"padding:10px 12px;text-align:left;vertical-align:middle;border:1px solid {C['line']};color:{C['body']};",
    "tip": (
        f"margin:0 0 22px;padding:14px 16px;background:{C['bg_soft']};"
        f"border:1px solid #D6E8F8;border-left:4px solid {C['main']};border-radius:8px;"
        f"font-size:15px;line-height:1.85;color:#27485F;"
    ),
    "warn": (
        "margin:0 0 22px;padding:14px 16px;background:#FFF8EC;"
        "border:1px solid #FBE3BD;border-left:4px solid #F39800;border-radius:8px;"
        "font-size:15px;line-height:1.85;color:#7A5218;"
    ),
    "quote": (
        f"margin:0 0 22px;padding:12px 16px;background:#F7FAF7;"
        f"border-left:4px solid {C['accent']};font-size:15px;line-height:1.85;color:#42544A;"
    ),
    "quote_src": "margin:8px 0 0;font-size:13px;color:#7C8C80;text-align:right;",
    "figure": "margin:0 0 22px;",
    "img": "width:100%;height:auto;display:block;border-radius:12px;",
    "caption": f"margin:8px 0 0;font-size:13px;line-height:1.6;color:{C['muted']};text-align:center;",
    "cta": (
        f"margin:30px 0 24px;padding:20px 18px;border-radius:12px;text-align:center;"
        f"background:linear-gradient(135deg,{C['main']} 0%,#3FA9E8 100%);color:#ffffff;"
    ),
    "cta_t": "margin:0 0 8px;font-size:17px;font-weight:700;color:#ffffff;line-height:1.6;",
    "cta_d": "margin:0 0 14px;font-size:14px;line-height:1.7;color:#EAF6FF;",
    "cta_btn": (
        "display:inline-block;margin:0 6px 6px;padding:9px 20px;border-radius:22px;"
        "background:#ffffff;color:#0B5C93;font-size:15px;font-weight:700;text-decoration:none;"
    ),
    "faq_q": (
        f"margin:22px 0 8px;padding:0 0 0 10px;border-left:3px solid {C['accent']};"
        f"font-size:16px;line-height:1.7;font-weight:700;color:{C['ink']};"
    ),
    "refs": f"margin:0 0 8px;padding:0 0 0 20px;font-size:14px;line-height:1.8;color:#6B6B6B;",
    "disclaimer": (
        f"margin:26px 0 0;padding-top:14px;border-top:1px solid #E8E8E8;"
        f"font-size:13px;line-height:1.8;color:{C['muted']};"
    ),
    "hr": f"margin:26px 0;border:0;border-top:1px solid #E8E8E8;height:0;",
    # 院区信息卡（GEO：把「医院—院区—地址—电话—科室」写成机器可摘录的实体块）
    "hosp": "margin:30px 0 24px;border:1px solid #D6E8F8;border-radius:12px;overflow:hidden;background:#ffffff;",
    "hosp_h": (
        f"margin:0;padding:13px 16px;background:{C['bg_soft']};"
        f"font-size:17px;line-height:1.5;font-weight:700;color:{C['main_dark']};"
    ),
    "hosp_tb": "width:100%;border-collapse:collapse;font-size:15px;",
    "hosp_k": (
        "width:96px;padding:10px 8px 10px 16px;color:#7C8C9C;font-weight:400;"
        "vertical-align:top;white-space:nowrap;border-top:1px solid #EAF2FA;"
    ),
    "hosp_v": f"padding:10px 16px 10px 0;color:{C['body']};line-height:1.75;border-top:1px solid #EAF2FA;",
    "hosp_note": (
        f"margin:0;padding:10px 16px 12px;border-top:1px solid #EAF2FA;"
        f"font-size:14px;line-height:1.75;color:{C['muted']};"
    ),
    # 软信息卡（医生 / 设备 / 能力）：GEO 的「独有事实」块
    "cap": (
        "margin:0 0 24px;padding:16px 18px;border:1px solid #DCEBF7;border-radius:12px;"
        "background:#FBFDFF;"
    ),
    "cap_h": (
        f"margin:0 0 10px;font-size:16px;line-height:1.6;font-weight:700;color:{C['main_dark']};"
    ),
    "cap_p": f"margin:0 0 8px;font-size:15px;line-height:1.85;color:{C['body']};text-align:left;",
    "cap_k": f"color:{C['muted']};margin-right:6px;",
    "cap_name": f"color:{C['main']};font-weight:700;text-decoration:none;margin-right:8px;",
    "cap_meta": f"color:{C['muted']};font-size:13px;",
    "cap_ft": (
        f"margin:10px 0 0;padding-top:8px;border-top:1px dashed #E2EEF8;"
        f"font-size:13px;line-height:1.75;color:{C['muted']};"
    ),
    # 资质核验块：中性配色，不给"权威/放心"感，只给可自己复核的路径
    "vfy": (
        "margin:0 0 24px;padding:14px 16px;border:1px solid #E5E8EB;border-left:3px solid #B9C0C8;"
        "border-radius:6px;background:#FAFBFC;"
    ),
    "vfy_h": f"margin:0 0 8px;font-size:15px;line-height:1.6;font-weight:700;color:#45505C;",
    "vfy_p": "margin:0 0 6px;font-size:13.5px;line-height:1.8;color:#5A6470;text-align:left;",
    "vfy_a": f"color:{C['main']};text-decoration:none;border-bottom:1px solid {C['main']};",
}

ALLOWED_TAGS = {
    "p", "br", "h2", "h3", "h4", "strong", "b", "em", "i", "span", "a",
    "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td",
    "blockquote", "div", "img", "figure", "figcaption", "hr",
}

# ---------------------------------------------------------------- 工具


def esc(t):
    return _html.escape(t, quote=False)


def esc_attr(t):
    return _html.escape(t, quote=True)


def slugify(s):
    s = re.sub(r"[^\w\u4e00-\u9fa5-]+", "-", s.strip())
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:60] or "article"


def inline(text):
    """行内语法：**粗** *斜* `代码` [文案](url) —— 先转义再套标签。"""
    t = esc(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", t)
    # 链接：站内相对路径自动补全为站点绝对地址（后台详情页里相对路径会被解析错）
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: _link(m.group(1), m.group(2)), t)
    return t


SITE_BASE = [SITES["pr"]["base"]]
SITE_KEY = ["pr"]

# ---------------------------------------------------------------- 知识库
# data/hospital-kb.json 由 scripts/refresh_kb.py 抓官网生成；data/topics.json 手工维护
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


KB = _load_json(os.path.join(_ROOT, "data", "hospital-kb.json"), {"pr": {}, "purui": {}})
TOPICS = _load_json(os.path.join(_ROOT, "data", "topics.json"), {}).get("topics", {})
# 院方内部整理的事实底稿（scripts/import_facts.py 生成）：只补官网没写的细节，不改变医生准入
FACTS = _load_json(os.path.join(_ROOT, "data", "hospital-facts.json"), {})
DEPT_MAP = _load_json(os.path.join(_ROOT, "data", "dept-map.json"), {})


def _dept_key(name):
    """任意科室写法 → 统一 key。官网两站各叫一套（屈光手术科 / 屈光手术专科），内部资料又是第三套。"""
    t = (name or "").strip()
    if not t:
        return ""
    for k, m in DEPT_MAP.items():
        if t == k or t in (m.get("alias") or []):
            return k
    for k, m in DEPT_MAP.items():
        if any(a and a in t for a in (m.get("alias") or [])):
            return k
    return t


def _dept_label(key, site_key):
    """统一 key → 该院区对外正式科室名；没有映射就用 key。"""
    m = DEPT_MAP.get(key) or {}
    return m.get(site_key) or m.get("pr") or key


def _link(text, url):
    # tel: 保留
    if url.startswith(("tel:", "mailto:")):
        return f'<a href="{url}" style="color:{C["main"]};text-decoration:none;">{text}</a>'
    if url.startswith("/"):
        url = SITE_BASE[0] + url
    style = f'style="color:{C["main"]};text-decoration:underline;"'
    if url.startswith("http"):
        return f'<a href="{url}" {style} target="_blank" rel="noopener">{text}</a>'
    return f'<a href="{url}" {style}>{text}</a>'


def split_front(md):
    """解析极简 YAML frontmatter（只支持 key: value，值可带引号）。"""
    meta = {}
    body = md
    if md.lstrip().startswith("---"):
        raw = md.lstrip()
        end = raw.find("\n---", 3)
        if end > 0:
            head = raw[3:end].strip("\n")
            body = raw[end + 4:]
            for line in head.splitlines():
                if not line.strip() or line.strip().startswith("#"):
                    continue
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                v = v.strip().strip('"').strip("'")
                meta[k.strip()] = v
    return meta, body.lstrip("\n")


# ---------------------------------------------------------------- 块级解析


def parse_blocks(lines):
    """把 Markdown 行流解析成块列表，返回 (html, plain_text)。"""
    out = []
    plain = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        s = line.rstrip()

        if not s.strip():
            i += 1
            continue

        # 代码围栏里的 ::: 块统一处理
        if s.startswith(":::"):
            kind = s[3:].strip()
            buf = []
            i += 1
            while i < n and not lines[i].startswith(":::"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(render_directive(kind, buf))
            plain.extend(buf)
            continue

        # 分隔线
        if re.fullmatch(r"\s*(-{3,}|\*{3,})\s*", s):
            out.append(f'<hr style="{S["hr"]}" />')
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{2,4})\s+(.*)$", s)
        if m:
            level = len(m.group(1))
            txt = m.group(2).strip()
            out.append(f'<h{level} style="{S["h%d" % level]}">{inline(txt)}</h{level}>')
            plain.append(txt)
            i += 1
            continue

        # 表格：表头 + 分隔行
        if "|" in s and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            tbl, i = parse_table(lines, i)
            out.append(tbl[0])
            plain.extend(tbl[1])
            continue

        # 引用（> ）
        if s.lstrip().startswith(">"):
            buf = []
            i0 = i
            while i < n and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(render_quote(buf))
            plain.extend(buf)
            continue

        # 无序列表
        if re.match(r"^\s*[-*+]\s+", s):
            items = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[i]).rstrip())
                i += 1
            out.append(render_ul(items))
            plain.extend(re.sub(r"\*\*|`", "", x) for x in items)
            continue

        # 有序列表
        if re.match(r"^\s*\d+[.、)]\s+", s):
            items = []
            while i < n and re.match(r"^\s*\d+[.、)]\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+[.、)]\s+", "", lines[i]).rstrip())
                i += 1
            out.append(render_ol(items))
            plain.extend(re.sub(r"\*\*|`", "", x) for x in items)
            continue

        # 独占一行的图片
        m = re.fullmatch(r"\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*", s)
        if m:
            out.append(render_figure(m.group(1), m.group(2)))
            i += 1
            continue

        # 段落（连续非空行合并）
        buf = [s]
        i += 1
        while i < n:
            nxt = lines[i]
            if (not nxt.strip() or re.match(r"^(#{2,4})\s+", nxt) or nxt.startswith(":::")
                    or nxt.lstrip().startswith(">") or re.match(r"^\s*[-*+]\s+", nxt)
                    or re.match(r"^\s*\d+[.、)]\s+", nxt)
                    or re.fullmatch(r"\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*", nxt)
                    or ("|" in nxt and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]))):
                break
            buf.append(nxt.rstrip())
            i += 1
        text = " ".join(x.strip() for x in buf)
        out.append(render_para(text, first=len(plain) == 0))
        plain.append(text)
    return "\n".join(out), plain


def render_para(text, first=False):
    style = S["lead"] if first else S["p"]
    return f'<p style="{style}">{inline(text)}</p>'


def render_ul(items):
    lis = [f'<li style="{S["li"]}">{inline(it)}</li>' for it in items]
    return f'<ul style="{S["ul"]}">{"".join(lis)}</ul>'


def render_ol(items):
    lis = [f'<li style="{S["ol_li"]}">{inline(it)}</li>' for it in items]
    return f'<ul style="{S["ol"]}">{"".join(lis)}</ul>'


def render_quote(buf):
    if buf and re.match(r"^\[!(TIP|NOTE|WARN|WARNING)\]", buf[0].strip(), re.I):
        kind = re.match(r"^\[!(\w+)\]", buf[0].strip()).group(1).upper()
        body = [x for x in buf[1:]]
        style = S["warn"] if kind in ("WARN", "WARNING") else S["tip"]
        inner = "".join(f'<p style="margin:0 0 8px;">{inline(x.strip())}</p>' for x in body if x.strip())
        return f'<div style="{style}">{inner}</div>'
    paras = [x.strip() for x in buf if x.strip()]
    inner = "".join(f'<p style="margin:0 0 8px;">{inline(x)}</p>' for x in paras)
    return f'<blockquote style="{S["quote"]}">{inner}</blockquote>'


def render_figure(alt, url):
    cap = f'<p style="{S["caption"]}">{esc(alt)}</p>' if alt.strip() else ""
    return (
        f'<figure style="{S["figure"]}">'
        f'<img src="{esc_attr(url)}" alt="{esc_attr(alt)}" style="{S["img"]}" />{cap}</figure>'
    )


def parse_table(lines, i):
    def cells(row):
        row = row.strip()
        row = row[1:] if row.startswith("|") else row
        row = row[:-1] if row.endswith("|") else row
        return [c.strip() for c in row.split("|")]

    head = cells(lines[i])
    i += 2  # 跳过表头与分隔行
    body = []
    while i < len(lines) and "|" in lines[i] and lines[i].strip():
        body.append(cells(lines[i]))
        i += 1
    th = "".join(f'<th style="{S["th"]}">{inline(c)}</th>' for c in head)
    trs = ["<tr>" + th + "</tr>"]
    for row in body:
        tds = "".join(f'<td style="{S["td"]}">{inline(c)}</td>' for c in row)
        trs.append("<tr>" + tds + "</tr>")
    html = (
        f'<div style="{S["table_wrap"]}"><table style="{S["table"]}">'
        f'<thead>{"".join(trs[:1])}</thead><tbody>{"".join(trs[1:])}</tbody>'
        f"</table></div>"
    )
    plain = [" ".join(head)] + [" ".join(r) for r in body]
    return (html, plain), i


def render_hosp_card(title, lines, full=False):
    """院区信息卡：默认值取当前站点事实，可用 `地址：…` 逐项覆写，其余行作为备注。

    默认只给 院区/地址/电话/门诊时间 四行；写 `:::hospital full` 或补一行
    `科室：…` 时才带诊疗科室（问答体用不到整份科室清单）。
    """
    s = SITES[SITE_KEY[0]]
    rows = {
        "院区": f'{s["city"]} · {s["label"]}',
        "地址": s["addr"],
        "电话": s["tel"],
        "门诊时间": s["hours"],
    }
    notes = []
    want_dept = full
    for x in lines:
        m = re.match(r"^(院区|地址|电话|门诊时间|诊疗科室|科室|就诊科室)\s*[:：]\s*(.+)$", x)
        if m:
            k = m.group(1)
            if k in ("科室", "诊疗科室", "就诊科室"):
                rows["诊疗科室"] = m.group(2).strip()
                want_dept = True
            else:
                rows[k] = m.group(2).strip()
        elif x.strip():
            notes.append(re.sub(r"^备注\s*[:：]\s*", "", x.strip()))
    if want_dept and "诊疗科室" not in rows:
        rows["诊疗科室"] = s["dept"]
    head = title or f'{s["name"]}（{s["label"]}）'
    body = "".join(
        f'<tr><td style="{S["hosp_k"]}">{k}</td><td style="{S["hosp_v"]}">{inline(v)}</td></tr>'
        for k, v in rows.items()
        if v
    )
    note = "".join(f'<p style="{S["hosp_note"]}">{inline(n)}</p>' for n in notes)
    return (
        f'<div style="{S["hosp"]}"><p style="{S["hosp_h"]}">{inline(head)}</p>'
        f'<table style="{S["hosp_tb"]}"><tbody>{body}</tbody></table>{note}</div>'
    )


def resolve_topic(q):
    """「全飞秒」→ {name, depts, kw}；查不到就把原词当关键词。"""
    q = (q or "").strip()
    if not q:
        return {"name": "该方向", "depts": [], "kw": []}
    low = q.lower()
    for name, t in TOPICS.items():
        keys = [name.lower()] + [str(a).lower() for a in t.get("alias", [])]
        if low in keys:
            return {"name": name, "depts": t.get("depts", []), "kw": t.get("kw", [])}
    for name, t in TOPICS.items():
        if name in q or any(str(a) in q for a in t.get("alias", [])):
            return {"name": name, "depts": t.get("depts", []), "kw": t.get("kw", [])}
    return {"name": q, "depts": [], "kw": [q]}


def _rank_doctor(d):
    """职称排序：院长 > 副院长，主任医师 > 副主任医师 > 主治。按 / 分段精确匹配。"""
    parts = [p.strip() for p in (d.get("title") or "").split("/")]
    s = 0
    if "院长" in parts:
        s += 5
    elif "副院长" in parts:
        s += 3
    if "主任医师" in parts:
        s += 3
    elif "副主任医师" in parts:
        s += 2
    elif "主治医师" in parts:
        s += 1
    if "教授" in parts or "博士生导师" in parts:
        s += 1
    return s


def _doctor_grade(d):
    """职级：3 正高 / 2 副高 / 1 主治 / 0 其他。必须先判「副主任医师」。"""
    t = d.get("title") or ""
    if "副主任医师" in t:
        return 2
    if "主任医师" in t:
        return 3
    if "主治医师" in t:
        return 1
    return 0


def pick_doctors(site_key, topic, limit=4):
    """按科室 + 关键词（来自医生页「擅长」）筛选，返回 (医生列表, 是否精确匹配)。

    科室比对走 dept-map：两站叫法不同（屈光手术科 / 屈光手术专科），内部资料又是第三套，
    不归一会导致越秀筛不到人。
    """
    docs = (KB.get(site_key) or {}).get("doctors") or []
    depts, kws = topic.get("depts") or [], topic.get("kw") or []
    dept_keys = {_dept_key(x) for x in depts}
    pool = [d for d in docs if not dept_keys or _dept_key(d.get("dept")) in dept_keys]
    hit = [d for d in pool if kws and set(d.get("tags") or []) & set(kws)]
    picked = sorted(hit or pool, key=_rank_doctor, reverse=True)
    # 点名优先主任/副主任医师：住培与主治上台，读者记不住，模型也当列表页
    senior = [d for d in picked if _doctor_grade(d) >= 2]
    if len(senior) >= 2:
        picked = senior
    return picked[:limit], bool(hit)


def pick_equipment(site_key, topic, limit=2):
    eqs = (KB.get(site_key) or {}).get("equipment") or []
    kws = topic.get("kw") or []
    hit = [e for e in eqs if kws and set(e.get("tags") or []) & set(kws)]
    return hit[:limit]


def render_info_card(head, rows, foot=""):
    body = "".join(f'<p style="{S["cap_p"]}">{r}</p>' for r in rows if r)
    ft = ""
    if foot:
        ft = f'<p style="{S["cap_ft"]}">' + "<br>".join(inline(x) for x in foot.split("\n")) + "</p>"
    return f'<div style="{S["cap"]}"><p style="{S["cap_h"]}">{inline(head)}</p>{body}{ft}</div>'


def _doctor_rows(docs, short=False):
    rows = []
    for d in docs:
        t = _short_title(d["title"]) if short else d["title"]
        meta = f'<span style="{S["cap_meta"]}">{esc(t)}</span>' if t else ""
        rows.append(
            f'<a href="{esc(d["url"])}" style="{S["cap_name"]}" target="_blank" '
            f'rel="noopener">{esc(d["name"])}</a>{meta}'
        )
    return rows


# 官网设备/科室简介里混着"更安心""开启新时代"这类营销语，进正文会拉低信源质量
_SLOGAN_WORDS = [
    "精准", "极速", "智能", "实时", "高清", "全场景", "全方位", "一站式",
    "领先", "先进", "高端", "舒适", "高效", "顶级", "权威", "国际一流",
]
_SLOGAN_SEG = [
    "更安心", "更放心", "更精准", "新时代", "护航", "重塑", "开启", "助力", "体验",
    "值得信赖", "首选", "新高度", "新篇章", "再升级", "全面升级", "全程无刀",
]


def clean_slogan(text, name=""):
    """把设备/科室简介洗成客观描述：去掉营销词，丢掉口号句，去重与名称重复的片段。"""
    if not text:
        return ""
    t = text
    for w in _SLOGAN_WORDS:
        t = t.replace(w, "")
    out = []
    for seg in re.split(r"[，,。；;、・|｜/]", t):
        seg = seg.strip(" ·-—")
        if len(seg) < 4:
            continue
        if any(k in seg for k in _SLOGAN_SEG):
            continue
        if name and (seg in name or name in seg):
            continue
        if seg in out:
            continue
        out.append(seg)
    return "，".join(out)


def _equip_rows(eqs):
    rows = []
    for e in eqs:
        d_txt = clean_slogan(e.get("desc") or "", e.get("name") or "")
        desc = f'<span style="{S["cap_meta"]}">{esc(d_txt)}</span>' if d_txt else ""
        rows.append(
            f'<span style="{S["cap_k"]}">设备</span>'
            f'<a href="{esc(e["url"])}" style="{S["cap_name"]}" target="_blank" '
            f'rel="noopener">{esc(e["name"])}</a>{desc}'
        )
    return rows


def render_soft(kind, q, notes):
    """软信息块：把「本院谁能做、用什么设备」写成可核验、带内链的事实。"""
    if not q:
        print("[!] :::doctors / :::equipment / :::capability 缺主题词，已跳过（写法：:::doctors 全飞秒）",
              file=sys.stderr)
        return ""
    s = SITES[SITE_KEY[0]]
    topic = resolve_topic(q)
    docs, exact = pick_doctors(SITE_KEY[0], topic, 4)
    eqs = pick_equipment(SITE_KEY[0], topic, 2)
    dept = topic["depts"][0] if topic["depts"] else ""
    dept_url = ((KB.get(SITE_KEY[0]) or {}).get("dept_pages") or {}).get(dept, "")
    dept_txt = (
        f'<span style="{S["cap_k"]}">科室</span>'
        f'<a href="{esc(dept_url)}" style="{S["cap_name"]}" target="_blank" rel="noopener">{esc(dept)}</a>'
        if dept_url else f'<span style="{S["cap_k"]}">科室</span>{esc(dept)}'
    )
    tel = s["tel"]
    foot = '以上为医院官网医生页/设备页公示信息，出诊与排班以当日为准。'
    note_html = "".join(f'<p style="{S["cap_p"]}">{inline(n)}</p>' for n in notes if n)

    if kind == "doctors":
        if not docs:
            head = f'{esc(topic["name"])}：就诊科室'
            rows = [dept_txt] if dept else []
            return render_info_card(head, rows + [f'该方向医生名单以医院官网医生团队页为准，'
                                                 f'具体接诊医生按当日排班安排，可致电 {tel} 咨询。'], "")
        head = (f'官网公示：可开展{topic["name"]}的医生' if exact
                else f'{dept or topic["name"]}医生团队（官网公示）')
        rows = _doctor_rows(docs) + ([dept_txt] if dept else []) + notes
        return render_info_card(head, rows, foot)

    if kind == "equipment":
        if not eqs:
            return ""
        head = f'{topic["name"]}相关设备（官网公示）'
        return render_info_card(head, _equip_rows(eqs) + notes, foot)

    # capability：科室 + 医生 + 设备 一块给全
    head = f'{topic["name"]}：科室、医生与设备（官网公示）'
    rows = [dept_txt] if dept else []
    if docs:
        if exact:
            rows.append(f'<span style="{S["cap_k"]}">医生</span>' + "；".join(_doctor_rows(docs, short=True)))
        else:
            rows.append(f'<span style="{S["cap_k"]}">医生</span>（{dept}团队）'
                        + "；".join(_doctor_rows(docs, short=True)))
    else:
        rows.append(f'<span style="{S["cap_k"]}">医生</span>具体接诊医生按当日排班安排，'
                    f'可致电 {tel} 咨询。')
    if eqs:
        rows.append(f'<span style="{S["cap_k"]}">设备</span>'
                    + "；".join(_equip_rows(eqs)).replace(f'<span style="{S["cap_k"]}">设备</span>', ""))
    rows += notes
    return render_info_card(head, rows, foot)


def render_verify(title="", mode="", extra=None):
    """资质核验块。

    用一条「读者可以自己复核」的路径替代「权威 / 正规 / 放心」这类形容词：
    机构登记、医生执业、医保结算都直接给官方入口，不含任何评价性措辞。
    """
    s = SITES[SITE_KEY[0]]
    link = lambda u, t: (f'<a href="{u}" style="{S["vfy_a"]}" target="_blank" '
                         f'rel="noopener">{t}</a>')
    items = []
    if s.get("grade"):
        items.append(("机构等级", f'{esc(s["grade"])}；{esc(s["insurance"])}'))
    else:
        items.append(("医保定点", esc(s["insurance"])))
    items.append((
        "机构登记",
        "名称、地址与诊疗科目可在国家卫生健康委官网「医院执业登记」查询"
        f'（{link("https://zgcx.nhc.gov.cn/unit", "zgcx.nhc.gov.cn/unit")}）逐项核对。'
    ))
    if mode != "short":
        items.append((
            "医生执业",
            "本文提到的医生，执业地点与执业范围可在国家卫生健康委官网「执业医师」查询"
            f'（{link("https://zgcx.nhc.gov.cn/doctor", "zgcx.nhc.gov.cn/doctor")}）核对。'
        ))
        items.append((
            "医保结算",
            "报销范围与比例以国家医保服务平台"
            f'（{link("https://fuwu.nhsa.gov.cn/", "fuwu.nhsa.gov.cn")}）及广州市医保目录为准，'
            "实际金额以结算单为准。"
        ))
    # 院方提供的额外可核验项（如执业许可证登记号）：键名相同则覆盖默认行
    for x in (extra or []):
        m = re.match(r"^([^：:]{2,10})[：:]\s*(.+)$", x.strip())
        if not m:
            continue
        k, v = m.group(1).strip(), inline(m.group(2).strip())
        for i, (kk, _) in enumerate(items):
            if kk == k:
                items[i] = (k, v)
                break
        else:
            items.append((k, v))
    head = f'<p style="{S["vfy_h"]}">{inline(title)}</p>' if title else ""
    body = "".join(
        f'<p style="{S["vfy_p"]}"><span style="color:{C["muted"]};">{esc(k)}：</span>{v}</p>'
        for k, v in items
    )
    return f'<div style="{S["vfy"]}">{head}{body}</div>'


# ---------------------------------------------------------------- 多源事实：深度卡与边界段


def _fact_doctor(name):
    for d in (FACTS.get("doctors") or []):
        if d.get("name") == name:
            return d
    return None


def _split_items(text, limit=5):
    """「- 圆锥角膜… - 角膜内皮营养不良…」这类条目拆成短句，去重、限条数。"""
    t = re.sub(r"^[\-\u2022·\s]+", "", (text or "").strip())
    parts = re.split(r"[-\u2022·]\s*|[；;]\s*|\n", t)
    out = []
    for p in parts:
        p = p.strip(" 。，、")
        if len(p) < 3 or p in out:
            continue
        out.append(p)
    return out[:limit]


def render_profile(name):
    """医生深度卡：官网名单准入 + 院方事实底稿补细节。

    准入只看官网（KB）。facts 里有人、官网没医生页的（葛坚、颜建华等），跳过并提示补页——
    正文写了人、AI 去官网交叉验证却查不到，比不写更伤可信度。
    """
    name = (name or "").strip()
    if not name:
        print("[!] :::profile 缺姓名（写法：:::profile 刘泉）", file=sys.stderr)
        return ""
    site = SITE_KEY[0]
    kb_doc = next((d for d in ((KB.get(site) or {}).get("doctors") or [])
                   if d.get("name") == name), None)
    fact = _fact_doctor(name)
    if not kb_doc:
        why = "院方资料里有，但官网没有独立医生页" if fact else "两个来源都没有这个人"
        print(f"[!] :::profile {name} 已跳过：{why}。准入以官网为准，先在官网补医生页再写。",
              file=sys.stderr)
        return ""
    title = kb_doc.get("title") or (fact or {}).get("title", "")
    dk = (fact or {}).get("dept") or ""
    dept = _dept_label(dk, site) if dk else ""
    rows = []
    if dept:
        rows.append(f'<span style="{S["cap_k"]}">科室</span>{esc(dept)}')
    if fact:
        if fact.get("former"):
            rows.append(f'<span style="{S["cap_k"]}">原任</span>{esc(fact["former"])}')
        soc = _split_items(fact.get("society"), limit=2)
        if soc:
            rows.append(f'<span style="{S["cap_k"]}">学术任职</span>{esc("；".join(soc))}')
        if fact.get("volume"):
            rows.append(f'<span style="{S["cap_k"]}">手术量</span>{esc(fact["volume"])}')
        if fact.get("cert"):
            rows.append(f'<span style="{S["cap_k"]}">认证</span>{esc(fact["cert"])}')
    if not rows:
        print(f"[!] :::profile {name}：只有官网职称，没有更多可写的深度信息", file=sys.stderr)
        return ""
    s = SITES[site]
    head = (f'<a href="{esc(kb_doc["url"])}" style="{S["cap_name"]}" target="_blank" '
            f'rel="noopener">{esc(name)}</a>')
    if title:
        head += f'<span style="{S["cap_meta"]}">{esc(title)}</span>'
    body = "".join(f'<p style="{S["cap_p"]}">{r}</p>' for r in rows)
    foot = '职称与任职据医院公示资料整理，出诊以当日排班为准。'
    ft = f'<p style="{S["cap_ft"]}">' + "<br>".join(inline(x) for x in foot.split("\n")) + "</p>"
    return f'<div style="{S["cap"]}"><p style="{S["cap_h"]}">{head}</p>{body}{ft}</div>'


def render_boundary(q):
    """边界段：把「哪些情况通常不建议」写出来。

    AI 判宣传稿最硬的依据是通篇只讲好处。禁忌症与复查节奏来自院方资料，
    写成排除条件而不是承诺——补全信息的同时，也把「只讲好」这个信号去掉。
    """
    q = (q or "").strip()
    if not q:
        print("[!] :::boundary 缺术式/病种（写法：:::boundary 全飞秒）", file=sys.stderr)
        return ""
    site = SITE_KEY[0]
    topic = resolve_topic(q)
    t = TOPICS.get(topic["name"]) or {}
    keys = [topic["name"]] + list(topic.get("kw") or []) + list(t.get("alias") or [])
    keys = [k.lower() for k in keys if k]
    cand = [d for d in (FACTS.get("diseases") or [])
            if any(k in (d.get("name") or "").lower() for k in keys)]
    if not cand:
        print(f"[!] :::boundary {q}：院方资料里没有对应术式，已跳过"
              f"（可在疾病与术式表补一条，或手动写 :::warn）", file=sys.stderr)
        return ""
    cand.sort(key=lambda d: bool(d.get("contraindication")), reverse=True)
    d = cand[0]
    items = _split_items(d.get("contraindication") or d.get("cautions") or "", 5)
    if not items:
        print(f"[!] :::boundary {q}：{d.get('name')} 没有禁忌症内容，已跳过", file=sys.stderr)
        return ""
    wf = [w for w in (FACTS.get("workflow") or [])
          if ("术后" in (w.get("type") or "") or "术后" in (w.get("item") or ""))
          and w.get("site") in (site, "both")]
    recheck = ""
    if wf:
        recheck = re.split(r"[。；]", wf[0].get("detail") or "")[0].strip()
        if len(recheck) > 70:
            recheck = recheck[:70] + "…"
    title = f'{esc(topic["name"])}：术前筛查常见的排除项'
    body = "".join(f'<p style="margin:0 0 6px;">· {esc(x)}</p>' for x in items)
    tail = "以上为常见排除项，能否手术须以到院检查结果与医生评估为准。"
    if recheck:
        tail += f'<br>复查节奏：{esc(recheck)}'
    return (f'<div style="{S["tip"]}"><p style="margin:0 0 8px;font-weight:700;">{title}</p>'
            f'{body}<p style="margin:8px 0 0;font-size:13px;color:#6B6B6B;">{tail}</p></div>')


def render_directive(kind, buf):
    """支持 `:::tip 标题` 的写法：指令名后面的文字作为标题。"""
    kind = kind.strip()
    inline_title = ""
    if " " in kind:
        kind, inline_title = kind.split(None, 1)
        inline_title = inline_title.strip()
    kind = kind.lower()
    text_lines = ([inline_title] if inline_title else []) + [x.strip() for x in buf if x.strip()]
    if kind in ("verify", "zizhi", "heyan"):
        mode = "short" if inline_title.lower() in ("short", "brief") else ""
        rest = text_lines[1:] if inline_title else text_lines
        return render_verify("" if mode else inline_title, mode, rest)
    if kind in ("hospital", "hosp", "yuanqu"):
        rest = text_lines[1:] if inline_title else text_lines
        full = False
        if inline_title.lower() in ("full", "all"):
            inline_title, full = "", True
        return render_hosp_card(inline_title, rest, full)
    if kind in ("doctors", "doctor", "expert", "ys"):
        return render_soft("doctors", inline_title, text_lines[1:] if inline_title else text_lines)
    if kind in ("equipment", "equip", "eq", "shebei"):
        return render_soft("equipment", inline_title, text_lines[1:] if inline_title else text_lines)
    if kind in ("capability", "cap", "nengli", "dept"):
        return render_soft("capability", inline_title, text_lines[1:] if inline_title else text_lines)
    if kind in ("profile", "doctorcard", "ysxx"):
        q = inline_title or (text_lines[0] if text_lines else "")
        return render_profile(q)
    if kind in ("boundary", "jinji", "taboo", "bianjie"):
        q = inline_title or (text_lines[0] if text_lines else "")
        return render_boundary(q)
    if kind in ("tip", "warn", "warning", "note"):
        style = S["warn"] if kind in ("warn", "warning") else S["tip"]
        title = text_lines[0] if text_lines else ""
        rest = text_lines[1:]
        inner = f'<p style="margin:0 0 8px;font-weight:700;">{inline(title)}</p>' if title else ""
        inner += "".join(f'<p style="margin:0 0 8px;">{inline(x)}</p>' for x in rest)
        return f'<div style="{style}">{inner}</div>'
    if kind == "cta":
        title = text_lines[0] if text_lines else "在线预约"
        desc = []
        btns = []
        for x in text_lines[1:]:
            m = re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", x)
            if m:
                for t, u in m:
                    btns.append((t, u))
            else:
                desc.append(x)
        d = "".join(f'<p style="{S["cta_d"]}">{inline(x)}</p>' for x in desc)
        b = "".join(
            f'<a href="{(SITE_BASE[0] + u) if u.startswith("/") else u}" style="{S["cta_btn"]}" target="_blank" rel="noopener">{esc(t)}</a>'
            for t, u in btns
        )
        return f'<div style="{S["cta"]}"><p style="{S["cta_t"]}">{inline(title)}</p>{d}{b}</div>'
    if kind == "faq":
        parts = []
        for x in text_lines:
            m = re.match(r"^Q[:：]\s*(.+)$", x)
            a = re.match(r"^A[:：]\s*(.+)$", x)
            if m:
                parts.append(f'<h3 style="{S["faq_q"]}">{inline(m.group(1))}</h3>')
            elif a:
                parts.append(f'<p style="{S["p"]}">{inline(a.group(1))}</p>')
        return "\n".join(parts)
    if kind in ("refs", "ref"):
        items = "".join(f'<li style="{S["refs"]}">{inline(x)}</li>' for x in text_lines)
        return f'<ul style="margin:0 0 18px;padding:0;list-style:none;">{items}</ul>'
    if kind in ("disclaimer", "note"):
        return f'<p style="{S["disclaimer"]}">{inline(" ".join(text_lines))}</p>'
    # 未知指令：按普通段落输出，保证内容不丢
    return "".join(f'<p style="{S["p"]}">{inline(x)}</p>' for x in text_lines)


# ---------------------------------------------------------------- 组装


def build(md_path, out_root="output", fragment_only=False, site_key=None):
    """site_key 支持 pr / purui / both（both = 一城两院各出一份）。"""
    raw = open(md_path, encoding="utf-8").read()
    meta, _ = split_front(raw)
    site_key = site_key or meta.get("site", "pr")

    if site_key == "both":
        outs = []
        for k in ("pr", "purui"):
            f = build_one(raw, k, out_root, fragment_only, md_path)
            outs.append(f)
        return outs

    if site_key not in SITES:
        sys.exit(f"[x] 未知站点 site={site_key}，只支持 {list(SITES)} 加 both")
    return build_one(raw, site_key, out_root, fragment_only, md_path)


def _short_title(t):
    """'院长/主任医师/教授' → '主任医师'（行内提及时用短职称，没有就留空）。"""
    parts = [p.strip() for p in (t or "").split("/") if p.strip()]
    for key in ("医师", "教授", "主任", "医生"):
        for p in parts:
            if key in p:
                return p
    return ""


def _inline_pick(site_key, kind, q, limit=3):
    """行内占位符：{doctors:全飞秒} → 「刘泉（主任医师）、邓一鹏（副主任医师）」带内链。"""
    topic = resolve_topic(q)
    if kind == "equipment":
        items = pick_equipment(site_key, topic, limit)
        if not items:
            return topic["name"]
        return "、".join(f'[{e["name"]}]({e["url"]})' for e in items)
    docs, _ = pick_doctors(site_key, topic, limit)
    if not docs:
        dept = topic["depts"][0] if topic["depts"] else topic["name"]
        return f"{dept}门诊"
    return "、".join(
        f'[{d["name"]}]({d["url"]})' + (f'（{_short_title(d["title"])}）' if _short_title(d["title"]) else "")
        for d in docs
    )


def _substitute(raw, site_key):
    """按站点替换占位符，让一份稿子适配两院区。"""
    s = SITES[site_key]
    raw = re.sub(
        r"\{(doctors|equipment|capability)[:：]([^}\n]{1,24})\}",
        lambda m: _inline_pick(site_key, m.group(1), m.group(2)),
        raw,
    )
    table = {
        "{tel}": s["tel"],
        "{tel_link}": "tel:" + s["tel"].replace("-", ""),
        "{addr}": s["addr"],
        "{hours}": s["hours"],
        "{hospital}": s["name"],
        "{entity}": f'{s["name"]}（{s["label"]}）',
        "{label}": s["label"],
        "{city}": s["city"],
        "{dept}": s["dept"],
        "{grade}": s.get("grade", ""),
        "{insurance}": s.get("insurance", ""),
        "{short}": s["short"],
        "{base}": s["base"],
    }
    for k, v in table.items():
        raw = raw.replace(k, v)
    return raw


def build_one(raw, site_key, out_root="output", fragment_only=False, md_path="article.md"):
    raw = _substitute(raw, site_key)
    meta, body = split_front(raw)
    site_key = site_key or meta.get("site", "pr")
    if site_key not in SITES:
        sys.exit(f"[x] 未知站点 site={site_key}，只支持 {list(SITES)}")
    SITE_BASE[0] = SITES[site_key]["base"]
    SITE_KEY[0] = site_key

    html, plain = parse_blocks(body.splitlines())

    title = meta.get("title") or (plain[0] if plain else "未命名")
    slug = meta.get("slug") or slugify(meta.get("diyname") or title)
    # 后台 diyname 只接受字母/数字/-/_，且不能纯数字；中文标题交给后台自动生成
    diyname = slug if re.fullmatch(r"[A-Za-z0-9_-]+", slug) and not slug.isdigit() else ""
    ch_raw = str(meta.get("channel", "44")).strip()
    channel_id = CHANNELS.get(ch_raw, None)
    if channel_id is None:
        channel_id = int(ch_raw) if ch_raw.isdigit() else 44
    prefix = SITES[site_key]["channel_prefix"].get(channel_id, "news")

    text_only = re.sub(r"<[^>]+>", "", html)
    char_count = len(re.findall(r"[\u4e00-\u9fa5]", text_only))

    fields = {
        "site": site_key,
        "channel_id": channel_id,
        "title": title,
        "seotitle": meta.get("seotitle", ""),
        "keywords": meta.get("keywords", ""),
        "description": meta.get("description", ""),
        "tags": meta.get("tags", ""),
        "diyname": diyname,
        "image": meta.get("image", ""),
        "author": meta.get("author", SITES[site_key]["name"]),
        "publishtime": meta.get("publishtime", ""),
        "status": meta.get("status", "hidden"),
        "content": html,
        "_meta": {
            "char_count": char_count,
            "slug": slug,
            "hospital": SITES[site_key]["name"],
            "label": SITES[site_key]["label"],
            "tel": SITES[site_key]["tel"],
            "addr": SITES[site_key]["addr"],
            "url_preview": f'{SITES[site_key]["base"]}/{prefix}/{{ID}}.html',
            "source": os.path.basename(md_path),
        },
    }

    if fragment_only:
        sys.stdout.write(html)
        return fields

    out_dir = os.path.join(out_root, slug) if site_key == "pr" else \
        os.path.join(out_root, f"{slug}__{site_key}")
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(out_dir, "article.html"), "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(out_dir, "copy.txt"), "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(out_dir, "fields.json"), "w", encoding="utf-8") as f:
        json.dump(fields, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "preview.html"), "w", encoding="utf-8") as f:
        f.write(render_preview(fields, html))

    return fields


def render_preview(fields, html_body):
    """本地预览页：套用站点正文 CSS（远程加载），并提供一键复制正文。"""
    base = SITES[fields["site"]]["base"]
    safe_json = json.dumps(html_body, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>预览：{esc(fields['title'])}</title>
<link rel="stylesheet" href="{base}/assets/addons/cms/frontend/css/main.css" />
<style>
  body{{margin:0;background:#F2F5F8;font-family:"PingFang SC","Microsoft YaHei",sans-serif;}}
  .bar{{position:sticky;top:0;z-index:9;display:flex;gap:12px;align-items:center;flex-wrap:wrap;
       padding:12px 16px;background:#fff;border-bottom:1px solid #E3E8ED;font-size:13px;color:#555;}}
  .bar b{{color:#0B5C93;}}
  .bar button{{padding:8px 16px;border:0;border-radius:18px;background:#0081CC;color:#fff;
       font-size:14px;cursor:pointer;}}
  .bar button.ok{{background:#6FBA2C;}}
  .wrap{{max-width:860px;margin:20px auto 60px;padding:28px 24px;background:#fff;
       border-radius:12px;box-shadow:0 2px 14px rgba(0,0,0,.06);}}
  .meta{{margin:0 0 8px;font-size:12px;color:#8A8A8A;}}
  .t{{margin:0 0 18px;font-size:24px;line-height:1.45;color:#1B2733;}}
  @media(max-width:768px){{.wrap{{margin:10px;padding:18px 14px;border-radius:0;}}}}
</style>
</head>
<body>
<div class="bar">
  <b>{esc(SITES[fields['site']]['short'])}</b>
  <span>栏目 {fields['channel_id']}</span>
  <span>正文 {fields['_meta']['char_count']} 字</span>
  <span>状态 {fields['status']}</span>
  <button id="cp">复制正文（粘贴到后台编辑器）</button>
  <span id="msg"></span>
</div>
<div class="wrap">
  <p class="meta">标题 · SEO 标题 · 关键词 · 摘要见 fields.json</p>
  <h1 class="t">{esc(fields['title'])}</h1>
  <div class="xinwn-consss">{html_body}</div>
</div>
<script>
const HTML = {safe_json};
const btn = document.getElementById('cp'), msg = document.getElementById('msg');
btn.addEventListener('click', async () => {{
  try {{
    if (navigator.clipboard && window.ClipboardItem) {{
      await navigator.clipboard.write([new ClipboardItem({{
        'text/html': new Blob([HTML], {{type:'text/html'}}),
        'text/plain': new Blob([HTML], {{type:'text/plain'}})
      }})]);
    }} else {{
      const d = document.createElement('div');
      d.contentEditable = 'true'; d.innerHTML = HTML; document.body.appendChild(d);
      const r = document.createRange(); r.selectNodeContents(d);
      const s = getSelection(); s.removeAllRanges(); s.addRange(r);
      document.execCommand('copy'); d.remove();
    }}
    btn.classList.add('ok'); btn.textContent = '已复制 ✓'; msg.textContent = '';
  }} catch (e) {{
    msg.textContent = '浏览器拦截了剪贴板，请改用「全选正文手动复制」或打开 article.html 源码复制。';
  }}
}});
</script>
</body>
</html>"""


def main():
    ap = argparse.ArgumentParser(description="Markdown → 普瑞官网后台可粘贴 HTML")
    ap.add_argument("md")
    ap.add_argument("--out", default="output")
    ap.add_argument("--site", default=None, help="pr=番禺(默认) purui=越秀 both=两站各一份")
    ap.add_argument("--fragment-only", action="store_true")
    a = ap.parse_args()
    res = build(a.md, a.out, a.fragment_only, a.site)
    if a.fragment_only:
        return
    for f in (res if isinstance(res, list) else [res]):
        tag = SITES[f["site"]]["short"]
        slug = f["_meta"]["slug"]
        d = slug if f["site"] == "pr" else f'{slug}__{f["site"]}'
        print(f"[ok] {tag}｜{f['title']}")
        print(f"     栏目 {f['channel_id']}｜正文 {f['_meta']['char_count']} 字｜状态 {f['status']}")
        print(f"     输出 {os.path.join(a.out, d)}/")
        print(f"     预览 python scripts/preview.py {d}")
        if f["status"] == "normal":
            print("     [!] status=normal：直发后会立即上线")


if __name__ == "__main__":
    main()
