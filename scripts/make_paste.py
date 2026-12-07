#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
make_paste.py —— 发布前的两步预处理：先量体积，再出粘贴件。

为什么要这么一步：
    后台 content 列是 MySQL TEXT，硬上限 65,535 **字节**。中文一字 3 字节，
    5,000 汉字的正文光文字就 15 KB；手写稿每个 <p> 都带
    font-size / line-height / color / text-align，很容易到 35—60 KB。
    更新已有文章时旧正文还占着位置，两份相加就撞上限：
        SQLSTATE[22001]: 1406 Data too long for column 'content'
    这次是 57,431 B（旧）+ 35,609 B（新）= 93 KB，提交才报错，白填一遍表单。

它做三件事：
    1. 量：article.html 的 UTF-8 字节数、占 64 KB 的百分比、汉字数；
    2. 洗：去掉浏览器复制带出来的 scrollbar-* / 字体栈 / 白底声明，
       表格 width 一律改 100%（否则移动端横向溢出）；
    3. 出预览页：正文两份（标准 / 精简，精简版把公共字体字号提到外层 div）
       都以 <template> 存在页面里，点按钮直接进剪贴板；SEO 标题、关键词、
       摘要各带一个「复制」按钮，不用回稿件夹翻字段。

用法：
    python scripts/make_paste.py <稿件目录>
    python scripts/make_paste.py <稿件目录> --out D:/tmp/paste
    python scripts/make_paste.py <稿件目录> --split        # 额外落盘两份粘贴件

产出默认只写一个文件到系统临时目录，不污染稿件夹（稿件夹只放 article.html / fields.json / audit.md）：
    preview.html      本地预览 + 一键复制正文与三个字段（用 preview.py 起服务才有效）

判读（阈值按「更新旧文章」这个最坏场景定）：
    [ok]  <55%   直接粘
    [!]   55—85% 用精简版；旧正文必须先清空
    [x]   >85%   拆篇或砍内容，别指望粘得进去
"""

import argparse
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# MySQL TEXT 上限（字节）。后台是 FastAdmin + MySQL，TEXT 不是 MEDIUMTEXT。
LIMIT = 65535

# 整条声明丢弃：浏览器把计算样式一起复制进去时，这三类最占体积且对后台无意义
DROP_FULL = [
    r"scrollbar-[a-z-]+\s*:[^;]+",
    r"-ms-[a-z-]+\s*:[^;]+",
    r"mso-[a-z-]+\s*:[^;]+",
    r"font-family\s*:.+",
    r"background-color\s*:\s*#(?:fff|ffffff)",
]

# 精简版剥离的公共声明（挂到外层 div，p/li 不再逐条重复）
COMMON = {"font-size:16px", "line-height:1.9", "color:#3d3d3d", "font-family:inherit"}

MIN_WRAP = '<div style="font-size:16px;line-height:1.9;color:#3D3D3D;font-family:inherit;">'

# 后台模板自带、正文不必重复的句子（重复会像粘贴事故）
TEMPLATE_SENTENCES = [
    "具体诊疗方案以到院检查为准",
    "本文不替代面诊",
]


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


def clean_styles(html, minimal=False):
    """逐条筛 style 声明：整条丢弃黑名单，精简版再抽掉公共声明。"""

    def repl(m):
        parts = [p.strip() for p in m.group(1).split(";") if p.strip()]
        keep = []
        for p in parts:
            if any(re.fullmatch(pat, p, re.I) for pat in DROP_FULL):
                continue
            if minimal and re.sub(r"\s+", "", p).lower() in COMMON:
                continue
            keep.append(p)
        return (' style="' + ";".join(keep) + '"') if keep else ""

    html = re.sub(r' style="([^"]*)"', repl, html)
    return re.sub(r"[ \t]{2,}", " ", html)


def strip_attrs(html):
    """删编辑器写回来的块 ID 等无用属性。

    后台富文本编辑器（或"复制正文 HTML"）会在每个块级标签上加
    data-page-node-id="ozELr8ocawMKrcD9x3WzmF"，一篇 5,000 字的稿子有 180 多个，
    白占 8 KB——接近 content 列容量的八分之一，且对前台渲染毫无作用。
    """
    html = re.sub(r'\sdata-[a-z-]+="[^"]*"', "", html, flags=re.I)
    html = re.sub(r'\sclass="(?!rich_pages)[^"]*"', "", html, flags=re.I)
    html = re.sub(r'\s(?:contenteditable|spellcheck|draggable)="[^"]*"', "", html, flags=re.I)
    return html


def squeeze(html):
    """压掉块级标签之间的换行与缩进。

    手写 HTML 一行一个标签，一篇 5,000 字的稿子就有 8,000 多个 \r\n，
    白占 8 KB 的 content 列（TEXT 上限 65,535 B）；HTML 渲染不看这点空白。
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
    std = clean_styles(html, minimal=False)
    mini = MIN_WRAP + clean_styles(html, minimal=True) + "</div>"
    return std, mini


def style_coverage(html):
    """块级标签带内联样式的比例。后台不吃外链 CSS，没有内联样式就等于裸文本。"""
    blocks = re.findall(r"<(?:p|h2|h3|h4|td|th|blockquote|ul|li)\b[^>]*>", html, re.I)
    if not blocks:
        return 0.0
    return sum(1 for t in blocks if "style=" in t.lower()) * 100.0 / len(blocks)


def kb(n):
    return f"{n / 1024:.1f} KB"


def size(n):
    if n >= LIMIT * 0.85:
        return "[x]"
    if n >= LIMIT * 0.55:
        return "[!]"
    return "[ok]"


PREVIEW_TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>预览 · __TITLE__</title>
<style>
body{margin:0;background:#F5F7FA;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#3D3D3D;}
.bar{position:sticky;top:0;z-index:9;background:#fff;border-bottom:1px solid #E3E9F0;padding:12px 20px;display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;}
.bar h1{font-size:16px;margin:0;color:#1B2733;font-weight:700;}
.bar .btns{display:flex;gap:8px;flex-wrap:wrap;}
.bar button{border:0;background:#E56600;color:#fff;font-size:14px;padding:8px 14px;border-radius:6px;cursor:pointer;}
.bar button.ghost{background:#fff;color:#8A5A2B;border:1px solid #E56600;}
.meta{padding:14px 20px;background:#fff;border-bottom:1px solid #E3E9F0;font-size:13px;color:#6B6B6B;line-height:1.9;}
.meta b{color:#1B2733;font-weight:600;}
.meta .line{display:block;}
.meta .line b{margin-right:6px;}
.meta .val{color:#1B2733;word-break:break-word;}
.meta .tip{color:#9A9A9A;margin-left:2px;}
.meta button.mini{display:inline-block;margin:0 6px 0 0;border:1px solid #E56600;background:#fff;color:#C05200;
  font-size:12px;line-height:18px;padding:0 8px;border-radius:4px;cursor:pointer;vertical-align:1px;}
.meta button.mini:hover{background:#FDF6F1;}
.meta button.mini.done{background:#E56600;color:#fff;border-color:#E56600;}
.warn{color:#C0392B;font-weight:600;}
.page{max-width:760px;margin:24px auto 60px;background:#fff;padding:44px 48px;border-radius:6px;box-shadow:0 1px 3px rgba(0,0,0,.06);}
.page h1{font-size:28px;line-height:1.5;margin:0 0 8px;color:#1B2733;}
.sub{font-size:13px;color:#9A9A9A;letter-spacing:.4px;margin:0 0 26px;}
#art a{color:#0081CC;text-decoration:none;}
</style></head>
<body>
<div class="bar">
  <h1>__TITLE__</h1>
  <div class="btns">
    <button id="cpMin">复制精简版（__MIN_KB__，推荐）</button>
    <button id="cp">复制标准版（__STD_KB__）</button>
    <button class="ghost" id="cpRaw">复制带浏览器样式</button>
  </div>
</div>
<div class="meta">__META__</div>
<div class="page"><h1>__TITLE__</h1><p class="sub">__SLUG__</p><div id="art">__BODY__</div></div>
<template id="src">__STD__</template>
<template id="srcMin">__MIN__</template>
<script>
async function put(id){
  try{
    const html=document.getElementById(id).innerHTML;
    await navigator.clipboard.write([new ClipboardItem({
      'text/html': new Blob([html],{type:'text/html'}),
      'text/plain': new Blob([document.getElementById('art').innerText],{type:'text/plain'})
    })]);
    return true;
  }catch(e){ return false; }
}
function copyRendered(){
  const r=document.createRange(); r.selectNode(document.getElementById('art'));
  getSelection().removeAllRanges(); getSelection().addRange(r);
  return document.execCommand('copy');
}
function bind(btn,src,ok){
  const b=document.getElementById(btn); const label=b.textContent;
  b.onclick=async()=>{
    const done=await put(src);
    if(!done){ copyRendered(); b.textContent='已复制（兼容模式）'; }
    else b.textContent=ok;
    setTimeout(()=>b.textContent=label,2200);
  };
}
bind('cpMin','srcMin','已复制精简版');
bind('cp','src','已复制标准版');
document.getElementById('cpRaw').onclick=()=>{
  copyRendered();
  const b=document.getElementById('cpRaw'); b.textContent='已复制';
  setTimeout(()=>b.textContent='复制带浏览器样式',2200);
};
// 字段级复制：SEO 标题 / 关键词 / 摘要，点一下就进剪贴板，回后台直接粘贴
async function copyText(t){
  try{ await navigator.clipboard.writeText(t); return true; }
  catch(e){
    const ta=document.createElement('textarea');
    ta.value=t; ta.style.position='fixed'; ta.style.opacity='0';
    document.body.appendChild(ta); ta.select();
    let ok=false; try{ ok=document.execCommand('copy'); }catch(_){}
    ta.remove(); return ok;
  }
}
document.querySelectorAll('button[data-copy]').forEach(b=>{
  const label=b.textContent;
  b.onclick=async()=>{
    const el=document.getElementById(b.dataset.copy);
    const ok=await copyText((el?el.textContent:'').trim());
    b.classList.toggle('done',ok);
    b.textContent=ok?'已复制':'选中后 Ctrl+C';
    setTimeout(()=>{b.textContent=label;b.classList.remove('done');},1600);
  };
});
</script></body></html>
"""


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--out", default="")
    ap.add_argument("--split", action="store_true",
                    help="额外写出 paste.html / paste-min.html（默认只出 preview.html，正文用页面按钮复制）")
    a = ap.parse_args()

    d = a.slug if os.path.isdir(a.slug) else os.path.join(ROOT, "output", a.slug)
    art = os.path.join(d, "article.html")
    if not os.path.isfile(art):
        sys.exit(f"[x] 找不到 {art}——先写正文，再跑本脚本")

    src = open(art, encoding="utf-8").read()
    fields = {}
    fj = os.path.join(d, "fields.json")
    if os.path.isfile(fj):
        try:
            fields = json.load(open(fj, encoding="utf-8"))
        except Exception as e:
            print(f"[!] fields.json 解析失败：{e}")

    std, mini = build(src)

    base = a.out or os.path.join(tempfile.gettempdir(), "purui-paste", os.path.basename(d.rstrip("/\\")))
    os.makedirs(base, exist_ok=True)
    if a.split:
        open(os.path.join(base, "paste.html"), "w", encoding="utf-8").write(std)
        open(os.path.join(base, "paste-min.html"), "w", encoding="utf-8").write(mini)

    n_art, n_std, n_mini = (len(x.encode("utf-8")) for x in (src, std, mini))
    cjk = len(re.findall(r"[\u4e00-\u9fa5]", text_of(std)))
    title = fields.get("title") or os.path.basename(d.rstrip("/\\"))
    plain = text_of(std)

    use_min = n_mini <= n_std
    seo = fields.get("seotitle", "") or ""
    kw = fields.get("keywords", "") or ""
    desc = fields.get("description", "") or ""
    # 站点模板会在 SEO 标题后拼「 - 广州普瑞眼科医院」（11 字符），成稿长度要连它一起算
    seo_total = len(seo) + 11
    kw_n = len([k for k in re.split(r"[,，]", kw) if k.strip()])
    pct = n_mini * 100.0 / LIMIT

    def row(label, fid, value, tip):
        return (
            '<div class="line">'
            f'<b>{label}</b>'
            f'<button class="mini" data-copy="{fid}">复制</button>'
            f'<span class="val" id="{fid}">{esc(value)}</span>'
            f'<span class="tip">{tip}</span>'
            '</div>'
        )

    meta = (
        '<div class="line"><b>栏目</b>'
        f'<span class="val">{esc(str(fields.get("channel_id", "?")))}</span>'
        f' ｜ <b>站点</b> {esc(fields.get("site", "?"))}'
        f' ｜ <b>体裁</b> {esc(fields.get("genre", "article"))}</div>'
        + row("SEO 标题", "fSeo", seo, f"（字段 {len(seo)} 字，加站点后缀成稿 {seo_total} 字，≤30）")
        + row("关键词", "fKw", kw, f"（{kw_n} 个，逗号分隔）")
        + row("摘要", "fDesc", desc, f"（{len(desc)} 字，60—120）")
        + '<div class="line"><b>正文</b>'
        f'<span class="val">{cjk} 汉字 ｜ 标准 {kb(n_std)} ｜ 精简 {kb(n_mini)}'
        f'（上限 64 KB，占比 {pct:.1f}%）</span></div>'
        + '<div class="line tip">粘贴注意：先把编辑器里旧内容 Ctrl+A 全选删除，再粘；'
        '不清空就叠加上去，两份体积相加必报 1406 content too long</div>'
    )
    pv = (PREVIEW_TPL
          .replace("__TITLE__", esc(title))
          .replace("__SLUG__", esc(os.path.basename(d.rstrip("/\\"))))
          .replace("__META__", meta)
          .replace("__BODY__", std)
          .replace("__STD__", std)
          .replace("__MIN__", mini)
          .replace("__STD_KB__", kb(n_std))
          .replace("__MIN_KB__", kb(n_mini)))
    open(os.path.join(base, "preview.html"), "w", encoding="utf-8").write(pv)

    print("[体积] 后台 content 列上限 65,535 B（MySQL TEXT，按字节算，中文一字 3 B）")
    print(f"  article.html          {n_art:>7,} B  {n_art * 100.0 / LIMIT:5.1f}%  {size(n_art)}  汉字 {cjk}")
    print(f"  标准粘贴件             {n_std:>7,} B  {n_std * 100.0 / LIMIT:5.1f}%  {size(n_std)}")
    print(f"  精简粘贴件             {n_mini:>7,} B  {n_mini * 100.0 / LIMIT:5.1f}%  {size(n_mini)}")
    rem = LIMIT - n_mini
    if rem >= 0:
        print(f"  粘精简版后剩余         {rem:>7,} B")
    else:
        print(f"  距上限还差             {-rem:>7,} B（超了，必须减内容）")
    use_min = n_mini <= n_std
    pick = "「复制精简版」" if use_min else "「复制标准版」（源本身已经很干净，精简反而更大）"
    print(f"  → 粘 preview 页的{pick}")
    if n_mini >= LIMIT * 0.85:
        print("[x] 精简版仍超 85%，粘进已有文章必失败：删一段、或拆成两篇再发")
    elif n_mini >= LIMIT * 0.55:
        print(f"[!] 超过一半容量：粘 preview 页的{pick}，且必须先把旧正文全选删除")
    else:
        print(f"[ok] 体积安全：粘 preview 页的{pick}，先清空旧正文")

    dup = [s for s in TEMPLATE_SENTENCES if s in plain]
    if dup:
        print("[!] 正文含后台模板自带的免责句：" + "、".join(dup)
              + "——模板会在文末自动输出一次，正文删掉这句，否则读者看到两遍")

    cov = style_coverage(std)
    if cov < 60:
        print(f"[!] 内联样式覆盖率仅 {cov:.0f}%：粘进后台会掉版（字色、表格线、蓝框全丢）。"
              "article.html 必须是带完整内联样式的版本；裸结构版只能当草稿，不能直接粘")

    print(f"\n产出：{os.path.join(base, 'preview.html')}")
    print(f"  预览：python scripts/preview.py \"{base}\"")
    print("  正文用页面上的「复制精简版/标准版」按钮，字段用字段名后面的「复制」按钮；不需要额外文件")
    if a.split:
        print("  已按 --split 额外写出 paste.html / paste-min.html")


if __name__ == "__main__":
    main()
