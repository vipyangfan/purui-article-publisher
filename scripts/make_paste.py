#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
make_paste.py —— 把写好的正文压成一个「可直接复制」的单文件成品。

交付形态：一篇稿只有一个 .html 文件，文件名就是标题，放在 普瑞稿件/<日期>/ 下。
打开它 → 点「复制正文」→ 粘进后台编辑器源码模式。
SEO 标题 / 关键词 / 摘要三个字段**在页面上原样显示出来**（带字数），旁边各有一个复制按钮，
不用回别处找、也不用点一下才知道里面是什么。

为什么是一步：
    后台 content 列是 MySQL TEXT，硬上限 65,535 **字节**。中文一字 3 字节，
    5,000 汉字的正文光文字就 15 KB；手写稿每个 <p> 都带
    font-size / line-height / color / text-align，很容易到 35—60 KB。
    更新已有文章时旧正文还占着位置，两份相加就撞上限：
        SQLSTATE[22001]: 1406 Data too long for column 'content'
    所以出成品这一步顺手把体积、样式垃圾、块 ID、表格宽度一起处理掉。

它做四件事：
    1. 量：UTF-8 字节数、占 64 KB 的百分比、汉字数；
    2. 洗：去掉浏览器带出来的 scrollbar-* / 字体栈 / 白底声明、块 ID、块间换行，
       表格 width 一律改 100%（否则移动端横向溢出）；
    3. 出单页：正文只存一份，页面顶部一条工具条负责复制（正文 / SEO 标题 / 关键词 / 摘要），
       三个字段的**文字内容直接摆在页面上**，一眼能看到是什么、多少字；
    4. 命名：文件名取标题，Windows 非法字符换成全角，超长截断。

用法：
    python scripts/make_paste.py <工作目录>                      # 需含 article.html + fields.json
    python scripts/make_paste.py <工作目录> --out "<…>/标题.html"  # 指定成品路径（推荐）
    python scripts/make_paste.py "<…>/标题.html"                  # 从已成品再压一次（改过成品后重出）

    不给 --out 时，成品落在 <工作目录>/<标题>.html。

判读（阈值按「更新旧文章」这个最坏场景定）：
    [ok]  <55%   直接粘
    [!]   55—85% 先清空旧正文再粘；还超就砍 1—2 段
    [x]   >85%   拆篇或砍内容，别指望粘得进去
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# MySQL TEXT 上限（字节）。后台是 FastAdmin + MySQL，TEXT 不是 MEDIUMTEXT。
LIMIT = 65535

# 整条声明丢弃：浏览器把计算样式一起复制进去时，这几类最占体积且对后台无意义
DROP_FULL = [
    r"scrollbar-[a-z-]+\s*:[^;]+",
    r"-ms-[a-z-]+\s*:[^;]+",
    r"mso-[a-z-]+\s*:[^;]+",
    r"font-family\s*:.+",
    r"background-color\s*:\s*#(?:fff|ffffff)",
]

# 后台模板自带、正文不必重复的句子（重复会像粘贴事故）
TEMPLATE_SENTENCES = [
    "具体诊疗方案以到院检查为准",
    "本文不替代面诊",
]

# 文件名非法字符 → 全角（Windows 不允许 \ / : * ? " < > |）
NAME_MAP = {
    "\\": "＼", "/": "／", ":": "：", "*": "＊", "?": "？",
    '"': "”", "<": "（", ">": "）", "|": "｜",
}


def text_of(html):
    t = re.sub(r"<(script|style|template)\b[\s\S]*?</\1>", "", html, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t).strip()


def body_inner(html):
    """去掉 doctype/head/body 外壳，只留要粘进编辑器的部分。"""
    m = re.search(r"<body\b[^>]*>([\s\S]*)</body>", html, re.I)
    t = m.group(1) if m else html
    t = re.sub(r"<!--[\s\S]*?-->", "", t)
    t = re.sub(r"<h1\b[\s\S]*?</h1>", "", t)          # 后台已有标题字段，正文 H1 会被判重复
    return t.strip()


def fix_table_width(html):
    """表格宽度写死 760px 会在手机端横向溢出，统一改 100%。"""

    def repl(m):
        tag = m.group(0)
        if re.search(r"style=", tag, re.I):
            if re.search(r"width\s*:", tag, re.I):
                return re.sub(r"width\s*:\s*\d{3,4}px", "width:100%", tag, flags=re.I)
            return re.sub(r'style="', 'style="width:100%;', tag, count=1, flags=re.I)
        return tag[:-1] + ' style="width:100%;"'

    return re.sub(r"<table\b[^>]*>", repl, html, flags=re.I)


def clean_styles(html):
    """逐条筛 style 声明：整条丢弃黑名单里的垃圾声明。"""

    def repl(m):
        parts = [p.strip() for p in m.group(1).split(";") if p.strip()]
        keep = [p for p in parts if not any(re.fullmatch(pat, p, re.I) for pat in DROP_FULL)]
        return (' style="' + ";".join(keep) + '"') if keep else ""

    html = re.sub(r' style="([^"]*)"', repl, html)
    return re.sub(r"[ \t]{2,}", " ", html)


def strip_attrs(html):
    """删编辑器写回来的块 ID 等无用属性。

    后台富文本编辑器会在每个块级标签上加 data-page-node-id="ozELr8ocawMKrcD9x3WzmF"，
    一篇 5,000 字的稿子有 180 多个，白占 8 KB，前台渲染完全用不上。
    """
    html = re.sub(r'\sdata-[a-z-]+="[^"]*"', "", html, flags=re.I)
    html = re.sub(r'\sclass="(?!rich_pages)[^"]*"', "", html, flags=re.I)
    html = re.sub(r'\s(?:contenteditable|spellcheck|draggable)="[^"]*"', "", html, flags=re.I)
    return html


def squeeze(html):
    """压掉块级标签之间的换行与缩进。

    手写 HTML 一行一个标签，一篇 5,000 字的稿子就有 8,000 多个换行，
    白占 8 KB；HTML 渲染不看这点空白。
    只压块级标签外围，避免 <a>/<span> 之间的空格被吃掉导致文字粘连。
    """
    BLOCK = r"(?:p|div|h[1-6]|table|thead|tbody|tr|td|th|ul|ol|li|blockquote|section|strong)"
    html = re.sub(r"\s*\n\s*(</?" + BLOCK + r"\b)", r"\1", html, flags=re.I)
    html = re.sub(r"(</?" + BLOCK + r"[^>]*>)\s*\n\s*", r"\1", html, flags=re.I)
    return re.sub(r"[ \t]{2,}", " ", html)


def build(src):
    html = body_inner(src)
    html = fix_table_width(html)
    html = strip_attrs(html)
    html = squeeze(html)
    return clean_styles(html)


def style_coverage(html):
    """块级标签带内联样式的比例。后台不吃外链 CSS，没有内联样式就等于裸文本。"""
    blocks = re.findall(r"<(?:p|h2|h3|h4|td|th|blockquote|ul|li)\b[^>]*>", html, re.I)
    if not blocks:
        return 0.0
    return sum(1 for t in blocks if "style=" in t.lower()) * 100.0 / len(blocks)


def kb(n):
    return f"{n / 1024:.1f} KB"


def size_flag(n):
    if n >= LIMIT * 0.85:
        return "[x]"
    if n >= LIMIT * 0.55:
        return "[!]"
    return "[ok]"


def safe_name(title):
    """标题 → 合法文件名。全角标点原样保留，半角非法字符换成全角。"""
    name = (title or "").strip()
    for bad, good in NAME_MAP.items():
        name = name.replace(bad, good)
    name = re.sub(r"[\x00-\x1f]", "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if len(name) > 90:                       # 太长的标题截断，留 88 字 + 省略号
        name = name[:88].rstrip() + "…"
    return name or "未命名稿件"


PAGE_TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<meta name="keywords" content="__KW__">
<meta name="seotitle" content="__SEO__">
<meta name="site" content="__SITE__">
<meta name="channel_id" content="__CH__">
<meta name="genre" content="__GENRE__">
<meta name="updated" content="__UPDATED__">
<style>
body{margin:0;background:#F5F7FA;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#3D3D3D;}
.bar{background:#fff;border-bottom:1px solid #E3E9F0;padding:14px 20px 16px;}
.bar .row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;}
.bar .ttl{font-size:15px;font-weight:700;color:#1B2733;margin-right:auto;line-height:1.5;}
.bar button{border:0;background:#E56600;color:#fff;font-size:14px;padding:8px 14px;border-radius:6px;cursor:pointer;}
.bar button.ghost{background:#fff;color:#8A5A2B;border:1px solid #E56600;}
.bar button.sm{font-size:12px;padding:4px 10px;flex:0 0 auto;}
.bar .info{font-size:12px;color:#8A8A8A;margin-top:8px;line-height:1.7;}
.bar .info b{color:#3D3D3D;font-weight:600;}
.bar .info .warn{color:#C0392B;font-weight:600;}
.fields{margin-top:12px;border-top:1px dashed #E3E9F0;padding-top:8px;}
.fields .f{display:flex;gap:12px;align-items:flex-start;padding:8px 0;border-bottom:1px dotted #EFF2F6;}
.fields .f:last-child{border-bottom:0;}
.fields .fk{flex:0 0 112px;font-size:12px;font-weight:600;color:#8A5A2B;line-height:1.8;}
.fields .fk em{display:block;font-style:normal;font-weight:400;font-size:11px;color:#A9A9A9;white-space:nowrap;}
.fields .fk em.bad{color:#C0392B;font-weight:600;}
.fields .fv{flex:1 1 auto;font-size:13px;line-height:1.8;color:#1B2733;word-break:break-word;user-select:all;}
.fields .fv.mono{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;color:#2C3E50;}
.fields .fv .nil{color:#A9A9A9;}
.bar button[disabled]{opacity:.4;cursor:default;}
.page{max-width:760px;margin:24px auto 60px;background:#fff;padding:44px 48px;border-radius:6px;box-shadow:0 1px 3px rgba(0,0,0,.06);}
.page h1{font-size:28px;line-height:1.5;margin:0 0 26px;color:#1B2733;}
#art a{color:#0081CC;text-decoration:none;}
@media print{.bar{display:none}.page{box-shadow:none;margin:0;padding:0;max-width:none}}
</style></head>
<body>
<div class="bar">
  <div class="row">
    <span class="ttl">__TITLE__</span>
    <button id="cpBody">复制正文</button>
  </div>
  <div class="info">__INFO__</div>
  <div class="fields">
__ROWS__
  </div>
</div>
<div class="page">
  <h1>__TITLE__</h1>
  <!--ART:BEGIN--><div id="art">__BODY__</div><!--ART:END-->
</div>
<script>
var F={
  seo:document.getElementById('vSeo'),
  kw:document.getElementById('vKw'),
  desc:document.getElementById('vDesc')
};
async function putHtml(){
  var el=document.getElementById('art');
  try{
    await navigator.clipboard.write([new ClipboardItem({
      'text/html':new Blob([el.innerHTML],{type:'text/html'}),
      'text/plain':new Blob([el.innerText],{type:'text/plain'})
    })]);
    return true;
  }catch(e){
    var r=document.createRange(); r.selectNode(el);
    var s=getSelection(); s.removeAllRanges(); s.addRange(r);
    return document.execCommand('copy');
  }
}
async function putText(t){
  try{ await navigator.clipboard.writeText(t); return true; }
  catch(e){
    var ta=document.createElement('textarea');
    ta.value=t; ta.style.position='fixed'; ta.style.opacity='0';
    document.body.appendChild(ta); ta.select();
    var ok=false; try{ ok=document.execCommand('copy'); }catch(_){}
    ta.remove(); return ok;
  }
}
function flash(btn,msg,label){
  btn.textContent=msg;
  setTimeout(function(){btn.textContent=label;},1600);
}
document.getElementById('cpBody').onclick=async function(){
  var b=this, l=b.textContent;
  var ok=await putHtml();
  flash(b, ok?'已复制正文':'复制失败，请手动全选', l);
};
Array.prototype.forEach.call(document.querySelectorAll('.fields button'),function(b){
  b.onclick=async function(){
    var el=F[this.getAttribute('data-k')];
    var ok=await putText((el?el.textContent:'').trim());
    flash(this, ok?'已复制':'请手动选中', '复制');
  };
});
</script>
</body></html>
"""


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def field_row(label, value, hint, bad, key, mono=False):
    """工具条里的一个字段：左标签 + 字数，中间是**原样显示的文字**，右边一个复制按钮。

    字段内容必须看得见——只给按钮的话，用户点之前不知道里面是什么，也没法当场改字。
    """
    has = bool((value or "").strip())
    val = esc(value) if has else '<span class="nil">（未填）</span>'
    btn = (f'<button class="ghost sm" data-k="{key}">复制</button>' if has
           else '<button class="ghost sm" disabled>未填</button>')
    return (f'    <div class="f"><span class="fk">{label}<em class="{bad}">{esc(hint)}</em></span>'
            f'<span class="fv{" mono" if mono else ""}" id="v{key.capitalize()}">{val}</span>{btn}</div>')


def read_page(path):
    """从一个已成品里把正文与四个字段读回来，供改过成品后重新压一次。"""
    s = open(path, encoding="utf-8").read()
    # 容器上可能被编辑器追加了属性（data-page-node-id 之类），只认 id="art" 这个锚点
    m = re.search(r"<!--ART:BEGIN--><div id=\"art\"[^>]*>([\s\S]*?)</div><!--ART:END-->", s)
    if not m:
        sys.exit(f"[x] {path} 里找不到正文标记（<!--ART:BEGIN-->），不像是本脚本出的成品")
    body = m.group(1)

    def meta(name, default=""):
        mm = re.search(r'<meta name="%s" content="([^"]*)"' % name, s)
        return mm.group(1) if mm else default

    fields = {
        "title": (re.search(r"<title>(.*?)</title>", s).group(1) if "<title>" in s else meta("seotitle")),
        "seotitle": meta("seotitle"),
        "keywords": meta("keywords"),
        "description": meta("description"),
        "site": meta("site"),
        "genre": meta("genre"),
        "updated": meta("updated"),
    }
    ch = meta("channel_id")
    if ch.isdigit():
        fields["channel_id"] = int(ch)
    return body, fields


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="工作目录（含 article.html + fields.json）或已成品 .html")
    ap.add_argument("--out", default="", help="成品路径（建议 <普瑞稿件>/<日期>/<标题>.html）")
    ap.add_argument("--no-file", action="store_true", help="只打体积报表，不写文件")
    a = ap.parse_args()

    fields = {}
    if a.src.lower().endswith(".html"):
        raw, fields = read_page(a.src)
        art = a.src
    else:
        d = a.src if os.path.isdir(a.src) else os.path.join(ROOT, "output", a.src)
        art = os.path.join(d, "article.html")
        if not os.path.isfile(art):
            sys.exit(f"[x] 找不到 {art}——先写正文，再跑本脚本")
        raw = open(art, encoding="utf-8").read()
        fj = os.path.join(d, "fields.json")
        if os.path.isfile(fj):
            try:
                fields = json.load(open(fj, encoding="utf-8"))
            except Exception as e:
                print(f"[!] fields.json 解析失败：{e}")

    body = build(raw)
    n_body = len(body.encode("utf-8"))
    cjk = len(re.findall(r"[\u4e00-\u9fa5]", text_of(body)))
    title = fields.get("title") or os.path.splitext(os.path.basename(art))[0]
    seo = fields.get("seotitle", "") or ""
    kw = fields.get("keywords", "") or ""
    desc = fields.get("description", "") or ""
    kw_n = len([k for k in re.split(r"[,，]", kw) if k.strip()])
    seo_total = len(seo) + 11          # 站点模板会在 SEO 标题后拼「 - 广州普瑞眼科医院」
    pct = n_body * 100.0 / LIMIT

    info = (f"正文 <b>{cjk}</b> 汉字 · <b>{kb(n_body)}</b> · 占后台 content 列（65,535 B）<b>{pct:.1f}%</b>"
            f" · 栏目 {esc(str(fields.get('channel_id','?')))} / 站点 <b>{esc(str(fields.get('site','?')))}</b>"
            f" / 体裁 {esc(str(fields.get('genre','article')))}"
            f" · 更新 <b>{esc(str(fields.get('updated','?')))}</b>")
    if pct >= 85:
        info += ' <span class="warn">超过 85%，粘进已有文章会报 1406：删段或拆篇</span>'
    elif pct >= 55:
        info += ' <span class="warn">过大：粘之前必须先把编辑器里旧正文 Ctrl+A 删除</span>'

    rows = "\n".join([
        field_row("SEO 标题",
                  seo,
                  f"{len(seo)} 字（含后缀 {seo_total}）" if seo else "未填",
                  "bad" if seo and seo_total > 30 else "", "seo"),
        field_row("关键词", kw,
                  f"{kw_n} 个" if kw_n else "未填",
                  "bad" if kw_n and kw_n < 3 else "", "kw", mono=True),
        field_row("摘要", desc,
                  f"{len(desc)} 字" if desc else "未填",
                  "bad" if desc and not (60 <= len(desc) <= 120) else "", "desc"),
    ])

    page = (PAGE_TPL
            .replace("__ROWS__", rows)
            .replace("__TITLE__", esc(title))
            .replace("__SEO__", esc(seo))
            .replace("__KW__", esc(kw))
            .replace("__DESC__", esc(desc))
            .replace("__SITE__", esc(str(fields.get("site", ""))))
            .replace("__CH__", esc(str(fields.get("channel_id", ""))))
            .replace("__GENRE__", esc(str(fields.get("genre", "article"))))
            .replace("__UPDATED__", esc(str(fields.get("updated", ""))))
            .replace("__INFO__", info)
            .replace("__BODY__", body))

    # 占位符没换干净就写盘，会把 __DESC__ 这种字符串当成摘要存进 meta，
    # check.py 读回来就是「摘要 8 字符」——成品看着正常，字段全废。必须拦住。
    left = sorted(set(re.findall(r"__[A-Z]+__", page)))
    if left:
        sys.exit("[x] 页面模板还有没替换的占位符：" + "、".join(left) + "——改 make_paste.py 的 PAGE_TPL")

    print("[体积] 后台 content 列上限 65,535 B（MySQL TEXT，按字节算，中文一字 3 B）")
    print(f"  正文（粘贴件）      {n_body:>7,} B  {pct:5.1f}%  {size_flag(n_body)}  汉字 {cjk}")
    if pct >= 85:
        print("[x] 超 85%，粘进已有文章必失败：删一段、或拆成两篇再发")
    elif pct >= 55:
        print("[!] 超过一半容量：粘之前先把旧正文全选删除，还超就砍 1—2 段")
    else:
        print(f"[ok] 体积安全，剩余 {LIMIT - n_body:,} B")

    dup = [s for s in TEMPLATE_SENTENCES if s in text_of(body)]
    if dup:
        print("[!] 正文含后台模板自带的免责句：" + "、".join(dup) + "——模板会在文末再输出一次，删掉这句")

    cov = style_coverage(body)
    if cov < 60:
        print(f"[!] 内联样式覆盖率仅 {cov:.0f}%：粘进后台会掉版（字色、表格线全丢）")

    if seo and seo_total > 30:
        print(f"[!] SEO 标题 {len(seo)} 字 + 站点后缀 = {seo_total} 字，超过 30 字会被截断")
    if desc and not (60 <= len(desc) <= 120):
        print(f"[!] 摘要 {len(desc)} 字，建议 60—120")
    if kw_n and kw_n < 3:
        print(f"[!] 关键词只有 {kw_n} 个，建议 3—6 个")

    if a.no_file:
        print("\n[--no-file] 只报体积，未写文件")
        return

    out = a.out or os.path.join(os.path.dirname(art), safe_name(title) + ".html")
    if out.lower().endswith(".html") is False:
        out = os.path.join(out, safe_name(title) + ".html")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8").write(page)
    print(f"\n成品（就这一个文件）：{os.path.abspath(out)}")
    print("  打开后点「复制正文」，粘进后台编辑器「源码模式」；三个字段的原文就摆在页面上，各自点「复制」")


if __name__ == "__main__":
    main()
