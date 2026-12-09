# -*- coding: utf-8 -*-
"""
check.py —— 发布前自检：格式 / 合规 / SEO 三项，一次跑完。

用法：
    python check.py "<成品>.html"                        # 单文件成品：读 <title>/<meta> 与 ART 段
    python check.py <工作目录>/fields.json

退出码：0 = 通过（可能有 warning）；1 = 有 error，不允许发布。
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


# 官网公示的医生/设备名录（scripts/refresh_kb.py 生成）
KB = _load(os.path.join(ROOT, "data", "hospital-kb.json"), {})
# 院方内部整理的事实底稿（scripts/import_facts.py 生成）：只用于补细节与查冲突
FACTS = _load(os.path.join(ROOT, "data", "hospital-facts.json"), {})

# 对外只认这两个名称。内部叫「越秀院区 / 番禺院区」可以，写进正文一律用全称：
# 越秀 = 广州普瑞眼科医院（没有「越秀」二字），番禺 = 广州番禺普瑞眼科医院。
SITE_FULL = {"purui": "广州普瑞眼科医院", "pr": "广州番禺普瑞眼科医院"}

# 院方指定的文末固定说明，一字不改。所有长文（文章页/问答/介绍页）都用同一段，
# 便于统一口径与合规审查；样式照 references/html-snippets.md §14。
FIXED_TAIL = (
    "说明：本文按公开指南与共识的通用口径写作，用于帮助理解就诊逻辑，不替代面诊。"
    "文中涉及的检查项目、术式选择、费用与报销，均以当次检查结果、医院当期公示与参保地当年执行文件为准；"
    "不同患者的眼部条件差异较大，具体方案由接诊医生当面确定。"
)

# 《广告法》《医疗广告管理办法》常见违规表述（眼科高频）
BANNED = [
    "保证治愈", "包治", "根治", "彻底治愈", "药到病除", "立竿见影", "永不复发",
    "无痛无风险", "安全无副作用", "零风险", "绝对安全", "百分百", "100%有效",
    "最好", "最佳", "最强", "第一品牌", "全国第一", "顶级", "唯一", "独家技术",
    "无效退款", "一次见效", "效果神奇", "国家级", "世界级",
]
# 软性承诺：出现即提醒（可能是正常语境，如「不能保证」）
SOFT = ["保证", "一定能", "绝对", "永久", "不会复发", "无任何风险"]
# 宣传形容词：软文感的直接来源。按「X的」形式匹配，避免误伤「更先进 / 舒适度 / 专业方向」
PUFF = [
    "领先的", "顶尖的", "权威的", "一流的", "卓越的", "优质的", "高端的", "雄厚的",
    "资深的", "著名的", "知名的", "贴心的", "温馨的", "舒适的", "便捷的", "高效的",
    "先进的", "专业的", "精湛的", "精良的", "完善的", "国际化的", "现代化的",
    "全方位的", "一站式的", "个性化的", "人性化的", "先进的设备",
    "实力雄厚", "深受信赖", "值得信赖", "广受好评", "口碑载道", "行业标杆",
    "行业领先", "技术领先", "领先水平", "不二之选", "规模最大", "主打",
    "倾力打造", "竭力打造", "竭诚", "仁心仁术", "医者仁心",
]
# 可核验事实：用来替代形容词的四类硬信息
FACT_PATTERNS = {
    "资质": r"(三级专科|二级|三级|医保定点|执业许可|卫生健康委|定点医疗机构|三级医院)",
    "设备型号": r"[A-Z]{2,}[ \-]?\d{1,4}(?:\.\d+)?",
    "数值": r"\d+(?:\.\d+)?\s*(?:微米|毫米|mm|D|度|天|周|个月|岁|次|小时|分钟|元|%|％)",
    "执业主体": r"(主任医师|副主任医师|主治医师|教授|专科|门诊时间)",
}
BAD_TAGS = ["script", "iframe", "style", "form", "object", "embed", "link", "meta"]
PLACEHOLDER = ["TODO", "XXX", "待补", "占位", "{{", "}}", "lorem"]


def text_of(html):
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", "", html)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t).strip()


# 权威来源白名单：只有这些域名算"可核验出处"。写文章时从这里以外的地方找依据，
# 就等于把自己拉回"官网或软文"那一档。
# 权威外链白名单＝「国家官方发布 + 国际同行评审」。与 audit.py 的 AUTH 保持同步。
AUTH_DOMAINS = (
    # 国家部委与直属机构（gov.cn 覆盖各级政务域名）
    "gov.cn", "nhc.gov.cn", "nhsa.gov.cn", "nmpa.gov.cn", "chinacdc.cn",
    "samr.gov.cn", "moe.gov.cn", "most.gov.cn", "stats.gov.cn",
    # 全国性学会与期刊平台
    "cma.org.cn", "yiigle.com", "medjournals.cn", "cma-cmc.com.cn", "gzzoc.org.cn",
    # 国际组织与同行评审文献
    "who.int", "pubmed.ncbi.nlm.nih.gov", "ncbi.nlm.nih.gov", "cochranelibrary.com",
    "nice.org.uk", "aao.org", "bmj.com", "nejm.org", "thelancet.com",
    "sciencedirect.com", "link.springer.com", "nature.com", "jamanetwork.com",
    # 国家官方媒体（政策与官方科普口径）
    "news.cn", "xinhuanet.com", "people.com.cn", "cctv.com",
)
OWN_DOMAINS = ("pr020.com", "purui020.com")

# 非官方信源：百科 / 自媒体 / 问答平台 / 健康门户 / 文档站。
# 这类链接出现即 error——它们既不能当引用，也会让 AI 把整页判成「来源不可核验」。
BAD_SOURCES = (
    "baike.baidu.com", "wikipedia.org", "zhihu.com", "xiaohongshu.com", "weibo.com",
    "baijiahao.baidu.com", "sohu.com", "toutiao.com", "douyin.com", "bilibili.com",
    "39.net", "xywy.com", "120ask.com", "jbk.cn", "familydoctor.com.cn",
    "chunyuyisheng.com", "guahao.com", "wenku.baidu.com", "docin.com", "doc88.com",
)


def check_structure(html, plain, cjk, ch, errs, warns, genre="article"):
    """长文骨架硬检测：H2 密度 / FAQ / 参考来源 / 权威外链 / 证据等级。

    不做目录（站点无 TOC 组件）；正文若出现 #sN 锚点只提醒删除。

    科普长文（44）按完整标准；问答（43）放宽数量但保留引用要求；
    新闻公告（46/50）只查引用，不查结构密度——那两类本来不是这个体裁。
    介绍页（genre=dept）与科普长文共用可核验性要求，但骨架不同：不写结论节，
    改用简介 + 实力四小节，额外要表格与内链，见 references/dept-page.md。
    """
    # 体量兜底：栏目挂错不能让长文按短稿标准过审。
    # 实测事故：2492 字挂「常见问答」（43），参考来源要求从 4 条自动降到 3 条，
    # 3 条引用的长文就这样「合法」通过——等于稿件自己给自己降了标准。
    long_form = ch not in ("46", "50", "45")
    strict = ch == "44" or cjk >= 1500
    if not long_form and cjk >= 1200:
        long_form = True
        warns.append(f"正文 {cjk} 汉字，已按长文标准审（栏目 {ch} 是短稿栏目）："
                     "体量与栏目对不上，把 channel_id 改成 44，别靠挂错栏目降标准")
    elif ch == "43" and cjk > 1200:
        warns.append(f"正文 {cjk} 汉字挂在「常见问答」（43，350—400 字）："
                     "问答体量超 3 倍，改投 44 眼科知识")

    h2n = len(re.findall(r"<h2[\s>]", html))
    h3n = len(re.findall(r"<h3[\s>]", html))

    if long_form:
        need_h2 = 10 if strict else 4
        if h2n < need_h2:
            errs.append(f"只有 {h2n} 个 H2，低于 {need_h2} 个：每个 H2 应是一个能被单独摘走的"
                        "问题（骨架要求），不是「概述/小结」这类空标题")

    # 空壳标题：结论要前置，但别把「先给结论」当标题。
    # 每篇都从这几个词起头，读者第二次就认出模板，AI 也会把它当样板段。
    h2_texts = [text_of(x).strip() for x in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", html)]
    EMPTY_H2 = re.compile(r"^(?:[一二三四五六七八九十\d]+[、.．)）]\s*)?"
                          r"(?:先给结论|结论先行|先看结论|结论|概述|导语|小结|总结|写在前面|前言)")
    empty_h2 = [h for h in h2_texts if EMPTY_H2.match(h)]
    if empty_h2:
        warns.append(f"{len(empty_h2)} 个 H2 是套话标题（{'、'.join(h[:16] for h in empty_h2[:3])}）："
                     "把结论本身写进标题，「一、住院 1—3 天，术后四次复查」胜过「一、先给结论」")

    # 目录：不做。站点模板不生成 TOC，普瑞后台也没有这个能力，
    # 手写一份只会在正文顶部多出一块「本页导航」，没有跳转价值。发现手写目录时只提示移除。
    anchors = re.findall(r'href="#(s\d+)"', html)
    if anchors:
        warns.append(f"正文里有 {len(set(anchors))} 条锚点目录：站点模板不生成 TOC，"
                     "手写的目录不会跟随标题变化，建议删掉（H2 本身就是导航）")

    # FAQ
    faq_h = max(h3n, plain.count("Q：") + plain.count("Q:"))
    if long_form:
        need_faq = 6 if strict else 3
        if faq_h < need_faq:
            errs.append(f"常见问题只有 {faq_h} 组，需要 ≥{need_faq} 组（H3 + 「Q：」形式）")

    # 参考来源
    m = re.search(r"(参考来源|参考资料|参考文献)", html)
    refs = 0
    if m:
        refs = html[m.start():].count("<li")
    if long_form:
        need_refs = 4 if strict else 3
        if refs < need_refs:
            errs.append(f"参考来源 {refs} 条，需要 ≥{need_refs} 条学术格式引用"
                        "（从 data/citations.json 取，不要凭记忆写）")

    # 权威外链
    ext = [u for u in re.findall(r'href="(https?://[^"]+)"', html)
           if not any(d in u for d in OWN_DOMAINS)]
    auth = [u for u in ext if any(d in u for d in AUTH_DOMAINS)]
    if long_form and len(auth) < 2:
        errs.append(f"权威外链 {len(auth)} 条，需要 ≥2 条（PubMed / 指南原文 / 卫健委 / 学会）"
                    "——没有出处的数字是软文最典型的特征")

    # 非官方信源：百科、自媒体、健康门户一律不进正文（SKILL.md §9.2）
    bad = [u for u in ext if any(d in u for d in BAD_SOURCES)]
    if bad:
        errs.append(f"正文有 {len(bad)} 条非官方外链（百科 / 自媒体 / 健康门户）：{bad[0]}"
                    "——换成官网、政府学会或文献原文；查不到出处的句子直接删")

    # 参考来源应落在「官网 / 政府学会 / 期刊」三类里
    if m:
        ref_urls = re.findall(r'href="(https?://[^"]+)"', html[m.start():m.start() + 8000])
        loose = [u for u in ref_urls
                 if not any(d in u for d in AUTH_DOMAINS) and not any(d in u for d in OWN_DOMAINS)]
        if loose:
            warns.append(f"参考来源里有 {len(loose)} 条不是官网/政府学会/期刊：{loose[0]}"
                         "——按 §9.1 换源，或删掉这条引用")

    # 介绍页专查：自动核对骨架里的四小节、表格与内链（缺了「科室实力」那块就是空架子）
    if genre == "dept":
        n_tbl = html.count("<table")
        if n_tbl < 4:
            warns.append(f"介绍页表格只有 {n_tbl} 张，建议 ≥4：设备 / 术式 / 术前检查 / 就诊流程各一张")
        # 简介块按设计不带 H2（页面顶部已显示分类名），所以认左侧竖线的引用块或「简介」字样，
        # 不能只认小标题，否则合规写法反被报错。
        has_intro = bool(re.search(r"<blockquote", html[:6000], re.I)) or bool(
            re.search(r"(简介|概况|专科介绍|科室介绍)", plain[:1500]))
        if not has_intro:
            warns.append("介绍页开头应有简介块（4—5 段、左侧竖线、不带 H2），开头 1500 字里没找到")
        miss = [p for p in ("医生团队", "设备", "病例", "资质") if p not in plain]
        if miss:
            warns.append("介绍页「实力」段缺小节：" + "、".join(miss)
                         + "（医生团队／检查与手术设备／复杂病例／资质与授牌，四节缺一不可）")
        inner = [u for u in re.findall(r'href="(https?://[^"]+)"', html)
                 if any(d in u for d in OWN_DOMAINS)]
        if len(set(inner)) < 8:
            warns.append(f"介绍页站内内链 {len(set(inner))} 条，建议 ≥8（医生页 ≥3、设备页 ≥1、科室页 1）")

    # 编辑与审阅声明
    if long_form and not ("本文由" in plain and ("不能替代" in plain or "不构成" in plain)):
        errs.append("缺少编辑声明：导语后需一段「本文由××科整理，依据××指南……不能替代面诊」")

    # 证据强度
    if long_form and not (re.search(r"证据(等级|强度|等级有多硬|有多硬)", plain)
                          or ("证据" in plain and re.search(r"(强|中|弱)[）)]?\s*$", plain, re.M))):
        errs.append("缺少证据强度段：专设一节说明哪条结论证据强、哪条弱、缺什么证据"
                    "（最容易被整段引用的一段，见 SKILL.md §三 Step 2）")

    # 资质核验块：三段式（机构登记／医生执业／医保结算）写一次够，写十次就是模具
    if plain.count("机构登记") and plain.count("医生执业") and plain.count("医保"):
        warns.append("资质核验写成「机构登记／医生执业／医保结算」三段并列模板："
                     "改成一句自然叙述带三个链接（如「这些都能自查：机构…、医生…、结算…」），"
                     "每篇换说法，见 §11.4")


def run(f):
    errs, warns, oks = [], [], []
    html = f["content"]
    plain = text_of(html)
    cjk = len(re.findall(r"[\u4e00-\u9fa5]", plain))
    title = f.get("title", "")
    desc = f.get("description", "") or ""
    kws = [k for k in re.split(r"[,，]", f.get("keywords", "") or "") if k.strip()]

    # 各栏目字数下限 / 建议区间（问答体本来就短）
    ch = str(f.get("channel_id", 44))
    limits = {"44": (2200, 2500), "43": (350, 400), "46": (450, 600), "45": (450, 600), "50": (100, 150)}
    min_cjk, soft_cjk = limits.get(ch, (800, 1200))

    # 体裁：article（文章页，默认）/ dept（科室介绍页）。介绍页信息面更宽，
    # 字数与表格要求比科普长文高一档，但结构骨架不同（见 references/dept-page.md）。
    genre = str(f.get("genre") or "article").strip().lower()
    if genre in ("dept", "intro", "介绍页", "科室介绍"):
        genre = "dept"
        if ch == "44":
            min_cjk, soft_cjk = 4000, 4500
    else:
        genre = "article"

    # ---------------- 格式
    for tag in BAD_TAGS:
        if re.search(r"<%s[\s>]" % tag, html, re.I):
            errs.append(f"正文含禁用标签 <{tag}>，后台会原样输出，可能破坏页面")
    if ":::" in html:
        errs.append("正文残留 ::: 指令标记（指令块未闭合），请检查 Markdown")
    if re.search(r'class="(?!rich_pages)', html):
        warns.append("正文出现 class 属性，站点样式不保证生效，建议全部改为内联 style")

    # 字号：站点根字号随视口缩放（0.8333vw），正文容器 1.25rem。写死 px 的稿子
    # 在 1920 屏会比老科室页小 20—36%，1440 以下才看不出（2026-12 屈光页实测）。
    px_sizes = re.findall(r"font-size\s*:\s*([0-9.]+px)", html, re.I)
    if px_sizes:
        from collections import Counter
        top = Counter(px_sizes).most_common(3)
        detail = "、".join(f"{k}×{v}" for k, v in top)
        warns.append(f"正文字号写死 px（{detail}）：站点根字号随窗口缩放，宽屏下会比老科室页小得多；"
                     "改 rem——正文 1.25rem、H2 2rem、H3 1.75rem、H4 1.5rem、表格 1rem"
                     "（见 references/html-snippets.md §0）")

    # 编辑器块 ID：后台富文本每块加一个 data-page-node-id，从后台「复制正文 HTML」
    # 回来的稿子会带上。实测 5,279 字的一篇有 186 个、7,998 B，占全文 19.1%，
    # 白吃 content 列容量，前台也用不上。
    id_attrs = re.findall(r'\sdata-[a-z-]+="[^"]*"', html, re.I)
    if id_attrs:
        byte = sum(len(a.encode("utf-8")) for a in id_attrs)
        warns.append(f"正文含 {len(id_attrs)} 个编辑器块 ID 属性（{byte:,} B，"
                     f"占正文 {byte * 100.0 / max(1, len(html.encode())):.0f}%）："
                     "`data-page-node-id` 之类由后台富文本写入，前台无用；"
                     "重跑 `make_paste.py` 即清（预览面板回写也会带上这几千字节，不是稿子的问题）")

    # 体积：后台 content 列是 MySQL TEXT，上限 65,535 字节。超了提交必报
    # SQLSTATE[22001] 1406 Data too long，而且是在填完所有字段之后才报。
    nbytes = len(html.encode("utf-8"))
    ratio = nbytes * 100.0 / 65535
    if ratio >= 85:
        errs.append(f"正文 {nbytes:,} B，占后台 content 列（65,535 B）{ratio:.0f}%，"
                    "提交会报 1406 Data too long——删内容或拆两篇，见 SKILL §4.5")
    elif ratio >= 55:
        warns.append(f"正文 {nbytes:,} B，占 content 列 {ratio:.0f}%；贴进已有文章前必须清空旧正文，"
                     "并粘 make_paste.py 出的 preview.html 里的精简版")

    # 后台模板文末自带免责句，正文再写一遍，读者会看到两遍、也像粘错
    dup_tpl = [s for s in ("具体诊疗方案以到院检查为准", "本文不替代面诊") if s in plain]
    if dup_tpl:
        warns.append("正文含后台模板自带的免责句（" + "、".join(dup_tpl) + "）——"
                     "模板文末会自动输出一次，正文删掉这句，别重复")

    # 首个 H2 与后台标题/分类名重复：页面顶部已有标题，正文再起一个同名小节等于写两遍
    m2 = re.search(r"<h2[^>]*>([\s\S]*?)</h2>", html)
    if m2 and title:
        h2t = text_of(m2.group(1))
        if h2t and (h2t == title or h2t in title or title in h2t):
            warns.append(f"首个 H2「{h2t}」与标题字段「{title}」重复——页面顶部已显示标题，"
                         "正文首节换个角度命名（如「谁在这里做手术」），别把标题再写一遍")

    imgs = re.findall(r'<img[^>]+src="([^"]+)"', html)
    for src in imgs:
        if not src.startswith("http"):
            errs.append(f"图片为相对路径（{src[:40]}），详情页里会 404，请换绝对 URL")

    if not re.search(r"<h2", html):
        warns.append("没有 H2 小标题，长文建议分 3—6 个小节")
    if cjk < min_cjk:
        errs.append(f"正文仅 {cjk} 汉字，低于栏目 {ch} 的下限 {min_cjk} 字")
    elif cjk < soft_cjk:
        warns.append(f"正文 {cjk} 汉字，偏短（栏目 {ch} 建议 ≥ {soft_cjk} 字）")

    check_structure(html, plain, cjk, ch, errs, warns, genre)

    # ---------------- 合规
    hit = [w for w in BANNED if w in plain]
    if hit:
        errs.append("出现医疗广告违禁表述：" + "、".join(hit))
    soft = [w for w in SOFT if w in plain]
    if soft:
        warns.append("出现绝对化/承诺类措辞，请人工确认语境：" + "、".join(soft))

    # 宣传形容词：官网自己也在被当成"软文信源"，这部分必须从源头减掉
    puff_hits = [w for w in PUFF if w in plain]
    pc = sum(plain.count(w) for w in puff_hits)
    pd = pc * 1000 / max(cjk, 1)
    if pc and pc >= 4 and pd >= 3:
        errs.append(f"宣传形容词 {pc} 处（每千字 {pd:.1f}）：{'、'.join(puff_hits[:6])}"
                    "——已属软文口吻，删掉或换成型号/数量/时间/编号等可核验事实")
    elif pc >= 2:
        warns.append(f"宣传形容词 {pc} 处（每千字 {pd:.1f}）：{'、'.join(puff_hits[:6])}"
                     "——能删就删，能换成具体数值就换（见 writing-guide §七）")
    # 软文信号（结构性）：删形容词只解决表层。页面形状本身——只讲好、通篇自述、
    # 电话反复播、参考资料全是自家——才是 AI 归纳成「多来自官网或软文」的主因。
    slog = []
    _tel = (f.get("_meta") or {}).get("tel", "")

    def _pm(n):
        return n * 1000 / max(cjk, 1)

    # ① 第一人称自述：院内简报口吻，不是资料口吻
    fp = sum(plain.count(w) for w in ("我院", "我们医院", "本院", "我科", "我中心"))
    if fp and _pm(fp) > 1.5:
        slog.append(("w", f"第一人称自述 {fp} 处（每千字 {_pm(fp):.1f}）：「我院 / 本院」是院内简报口吻，"
                          "改成医院全称，或直接陈述事实（「配备××」而不是「我院配备××」）"))

    # ② 电话反复播号：推广页特征，一篇留两处就够（CTA + 文末卡片）
    if _tel and plain.count(_tel) >= 3:
        slog.append(("w", f"电话出现 {plain.count(_tel)} 次：CTA 与文末卡片各一处即可，重复播号会被当推广页"))

    # ③ 感叹号
    bangs = plain.count("！")
    if bangs >= 2:
        slog.append(("w", f"感叹号 {bangs} 个：医疗内容用陈述句，超过 1 个就像广告"))

    # ④ 标题/开头营销化（内容农场用语）
    MKT = ("一文读懂", "必看", "收藏", "干货", "揭秘", "重磅", "速看", "赶紧",
           "史上最", "不看后悔", "超全", "全攻略", "照着做")
    mkt = [w for w in MKT if w in title or w in plain[:300]]
    if mkt:
        slog.append(("w", f"标题/开头用了营销词：{'、'.join(mkt)}——换成限定条件或真实问句"))

    # ⑤ 只讲好不讲边界：医疗内容没有「不适合 / 风险」，就是宣传稿的骨架
    BOUNDARY = r"(不适合|不宜|禁忌|风险|并发症|个体差异|需评估|可能出现|不能保证|慎用|排除|视情况)"
    if not re.search(BOUNDARY, plain):
        msg = ("全文没有边界条件（不适合 / 风险 / 禁忌 / 个体差异）：只讲好处不讲限制，"
               "AI 一眼判宣传稿。补一段「哪些人不适合、可能出现什么」")
        slog.append(("w" if ch == "43" else "e", msg))

    # ⑥ 参考资料无第三方：只见自家口径，信源结构单一
    ref = re.search(r"(参考资料|参考文献)([\s\S]{0,1500})", plain)
    if ref and not re.search(r"(学会|学组|共识|指南|期刊|杂志|大学|协会|中华医学会|AAO|WHO|PubMed|Elsevier)", ref.group(2)):
        slog.append(("w", "参考资料里没有第三方来源（学会共识 / 指南 / 期刊）：只引自家内容，"
                          "AI 会把整批信源归纳成「多来自官网」"))

    # ⑦ 结尾促销：免责声明必须在最后，优惠语留在 CTA 块里
    tail = plain[-220:]
    if re.search(r"(优惠|名额|限时|立减|折扣|抢)", tail) and "不能替代" not in tail:
        slog.append(("w", "结尾 220 字是优惠/名额导向：免责声明要收在最后一行，促销语挪回 CTA 块"))

    _flat = re.sub(r"\s+", "", plain)
    if re.sub(r"\s+", "", FIXED_TAIL) not in _flat:
        if long_form:
            errs.append("文末缺少院方固定的那段说明（或改过字）：照抄 references/html-snippets.md §14 原文——"
                        "「说明：本文按公开指南与共识的通用口径写作……具体方案由接诊医生当面确定。」")
        else:
            warns.append("文末没有院方固定的那段说明：新闻/通知类可不放，科普类要补上")
    elif not re.search(r"(温馨提示|科普内容|不能替代|不替代|以.*面诊|以.*医生.*为准)", plain):
        warns.append("免责表述里没有「不替代面诊 / 以医生面诊为准」这类字样，检查固定段是否被改成软话了")
    if not re.search(r"(参考资料|参考文献|专家共识|指南)", plain):
        warns.append("没有参考资料/指南出处，医疗内容建议补 1—3 条权威来源")
    # 价格：院方口径「只给运营参考，不进文章」——任何金额都拦，改写成费用构成
    # 「10万例」是手术量不是金额，用 (?!例) 排除
    money_hits = re.findall(r"\d[\d,.]*\s*(?:万元|元|块|万(?!\s*[余多]?\s*例))", plain)
    if money_hits:
        errs.append(f"正文出现金额表述（{'、'.join(money_hits[:4])}）：价格只进运营参考，不进文章。"
                    "改写费用构成——由术式、晶体档次、是否医保报销决定，具体以院方公示为准")

    # ---------------- SEO / 字段
    if not title or len(title) < 6:
        errs.append("标题过短或为空")
    if len(title) > 45:
        warns.append(f"标题 {len(title)} 字，前台列表可能折行，建议 ≤ 40 字")
    if len(desc) > 200:
        errs.append(f"摘要 {len(desc)} 字符，后台建议 ≤ 200（当前会截断）")
    elif len(desc) < 60:
        warns.append(f"摘要 {len(desc)} 字符，建议 80—160 字，利于搜索展示")
    if not kws:
        warns.append("关键词为空（后台建议 5—7 个，英文逗号分隔）")
    elif len(kws) > 8:
        errs.append(f"关键词 {len(kws)} 个，超过 8 个会被视为堆砌")
    elif len(kws) < 4:
        warns.append(f"关键词仅 {len(kws)} 个，建议 5—7 个")
    if not f.get("seotitle"):
        warns.append("SEO 标题为空（后台会用文章标题兜底，长标题建议单独写）")
    if not f.get("image") and ch != "43":
        warns.append("缩略图为空：眼科知识/新闻类建议在后台补图（常见问答可无图）")
    for p in PLACEHOLDER:
        if p in plain or p in title:
            errs.append(f"残留占位符「{p}」")
    if re.search(r"<h1[\s>]", html, re.I):
        errs.append("正文不要写 H1：模板已用文章标题渲染 H1，重复会破坏结构")

    # ---------------- 知识库核验（医生/设备必须来自本院公示页）
    # site 必须由 fields.json 明确给出。缺了就只按院区标签兜底跑完检查，
    # 同时提醒补字段——不静默猜，否则越秀稿会被当成番禺稿，院区归属检测反向误报。
    _lbl = (f.get("_meta") or {}).get("label", "")
    if f.get("site") in ("pr", "purui"):
        site = f["site"]
    else:
        site = "purui" if "越秀" in _lbl else "pr"
        warns.append(f"fields.json 没写 site，本次按「{site}」校验院区归属；"
                     f"请补 \"site\": \"pr\" 或 \"purui\"，否则另一站的医生/设备会误判")
    kb = KB.get(site) or {}
    own_docs = {d.get("name"): d for d in (kb.get("doctors") or [])}
    own_doc_urls = {d.get("url") for d in (kb.get("doctors") or [])}
    own_eq_urls = {e.get("url") for e in (kb.get("equipment") or [])}
    dept_urls = set((kb.get("dept_pages") or {}).values())
    other_only = set()
    for k in KB:
        if k == site or k.startswith("_"):
            continue
        for d in (KB[k].get("doctors") or []):
            if d.get("name") not in own_docs:
                other_only.add(d["name"])
    # 多源一致性：院方资料里有、官网无医生页的人，正文写了会被 AI 交叉验证查空
    fact_names = {d.get("name") for d in (FACTS.get("doctors") or []) if d.get("name")}
    only_fact = fact_names - set(own_docs) - other_only

    if own_docs:
        cross = [n for n in other_only if n in plain]
        if cross:
            errs.append("出现另一院区的医生名：" + "、".join(cross)
                        + "（本院官网公示名单里没有，两站不能混用）")
        # 点名职级：文章页只写正/副高（院方口径「写比较出名的主任教授」）；
        # 官网 title 常只写职务（「屈光手术科副主任」），职称要回院方资料兜底，
        # 否则副主任医师会被判成「非正副高」。
        _fact_title = {d.get("name"): (d.get("title") or "") for d in (FACTS.get("doctors") or [])}

        def _title_of(name, kb_title):
            t = kb_title or ""
            if "主任医师" not in t and "副主任医师" not in t:
                t = _fact_title.get(name) or t
            return t

        low = [n for n, d in own_docs.items()
               if n and n in plain
               and "副主任医师" not in _title_of(n, d.get("title"))
               and "主任医师" not in _title_of(n, d.get("title"))]
        if low:
            if genre == "dept":
                warns.append("团队名单含 " + str(len(low)) + " 位非正/副高：" + "、".join(low)
                             + "——介绍页列全科名单可以，但这些名字只放名单里，"
                               "不单独开专家卡、不写进摘要")
            else:
                warns.append("点名了非主任/副主任医师：" + "、".join(low)
                             + "——读者记不住，也削弱专业归属，建议只写正/副高")

    # 标题与摘要同样算「点名」：meta description 会进搜索结果，患者先看到的是它，
    # 而 check 以前只扫正文。实测事故：摘要点了正文没有的主治医师，正文两位、
    # 摘要三位，通篇自相矛盾却零提示。
    surface = " ".join([title, desc, f.get("seotitle") or "", f.get("keywords") or ""])
    if surface.strip():
        ghost = sorted({n for n in (set(own_docs) | fact_names | other_only)
                        if n and n in surface and n not in plain})
        if ghost:
            errs.append("摘要/SEO 标题点了正文没有的医生：" + "、".join(ghost)
                        + "——摘要直接进搜索结果，与正文对不上就是自相矛盾；写进正文，或从摘要删")
        ghost_low = [n for n, d in own_docs.items()
                     if n and n in surface and n not in plain
                     and "副主任医师" not in _title_of(n, d.get("title"))
                     and "主任医师" not in _title_of(n, d.get("title"))]
        if ghost_low:
            warns.append("摘要点了非主任/副主任医师：" + "、".join(ghost_low)
                         + "——对外只写正/副高，摘要尤其不要破例")

    # 多源一致性（续）：院方资料有、官网无页的人写进正文会被交叉验证查空
    hit_only = [n for n in only_fact if n in plain]
    if hit_only:
        errs.append("正文出现院方资料里有、官网无医生页的人：" + "、".join(hit_only)
                    + "——AI 去官网核对会查不到，先在官网补医生页，或只写科室不点名")
    linked = re.findall(r'href="(https?://[^"]+)"', html)
    for u in linked:
        base = u.rsplit("/", 1)[0]
        if base in dept_urls and u not in own_doc_urls:
            errs.append(f"医生内链不在本院公示名单：{u[:70]}（可能是另一院区的医生页）")
            break
    for u in linked:
        if "/equipment/" in u and own_eq_urls and u not in own_eq_urls:
            errs.append(f"设备内链不属于本院设备页：{u[:70]}")
            break

    # 院区归属：院方资料里只登记在另一院区的服务/设备，正文不能写成本院的。
    # 实测事故：越秀稿写「备案可开展 4 类角膜移植」「百级层流手术室」，而院方资料里
    # 这两条都记在番禺——全篇最容易被打假的一句，之前完全没有检测。
    other_site = "purui" if site == "pr" else "pr"

    def _stems(name):
        out = {name}
        for suf in ("手术室", "移植术", "手术", "治疗", "术", "室"):
            if name.endswith(suf) and len(name) - len(suf) >= 4:
                out.add(name[: -len(suf)])
        return out

    # 截词命中要排掉「检查项」：院方资料里的「角膜内皮移植术」会被截成「角膜内皮」，
    # 再撞上正文的检查项「角膜内皮细胞计数」——这类命中是把检查当成术式，属误报。
    CHECK_TAIL = re.compile(r"(细胞|计数|检查|功能|厚度|形态|密度)")

    def _hit_name(nm):
        if nm in plain:
            return True
        for s in _stems(nm):
            if s == nm:
                continue
            for m in re.finditer(re.escape(s), plain):
                if not CHECK_TAIL.match(plain[m.end():m.end() + 2]):
                    return True
        return False

    cross_site = []
    for x in (FACTS.get("services") or []) + (FACTS.get("equipment") or []):
        if x.get("site") != other_site:
            continue
        nm = (x.get("item") or x.get("name") or "").strip()
        if len(nm) >= 4 and _hit_name(nm):
            cross_site.append(nm)
    if cross_site:
        uniq = list(dict.fromkeys(cross_site))
        warns.append(f"这些在院方资料里只登记在{SITE_FULL.get(other_site, other_site)}，"
                     "正文却写成了本院：" + "、".join(uniq[:3]) + ("等" if len(uniq) > 3 else "")
                     + "——改成「集团 / 另一家医院」，或先让院方确认本院同样具备，再写成本院")

    # ---------------- 医院名称写法（硬规则，阻塞）
    # 对外只有两个名字：越秀 = 广州普瑞眼科医院，番禺 = 广州番禺普瑞眼科医院。
    # 不写「××院区」，更不写「广州普瑞眼科医院越秀院区」；本站稿也不许出现另一家的全称。
    # 起因：实测稿件导语写成「在广州普瑞眼科医院越秀院区做完手术」，与院方对外口径冲突。
    full = SITE_FULL.get(site, "")
    other_full = SITE_FULL.get(other_site, "")
    named = [("正文", plain), ("标题", title)]
    for _k, _lbl in (("seotitle", "SEO 标题"), ("description", "摘要"), ("keywords", "关键词")):
        if f.get(_k):
            named.append((_lbl, f[_k]))
    for where, text in named:
        if "院区" in text:
            hit = sorted({m.group(0) for m in re.finditer(r"[\u4e00-\u9fa5A-Za-z]{0,8}院区", text)})
            errs.append(f"{where}出现「院区」写法：" + "、".join(hit[:3])
                        + f"——对外名称只有「{full}」，不写「××院区」，"
                          "也不写「广州普瑞眼科医院越秀院区」这种拼法")
        for pat, hint in (
            (r"普瑞眼科医院(?:越秀|番禺)", "医院全称后直接跟院区名"),
            (r"(?<!广州)(?:越秀|番禺)普瑞眼科", "简写成「越秀普瑞 / 番禺普瑞」"),
        ):
            m = re.search(pat, text)
            if m:
                errs.append(f"{where}医院名写法不对（「{m.group(0)}」，{hint}）："
                            f"写全称「{full}」")
        if other_full and other_full in text:
            errs.append(f"{where}出现另一家的全称「{other_full}」：这篇发的是「{full}」，"
                        "跨院区事实不能混写；要提另一家就另发一篇")

    # ---------------- GEO：实体可识别（AI 能否把这篇挂到「本院」）与可摘录性
    # 这里只判「有 / 没有」，不出百分制：百分制由 audit.py 按 AITDK 口径算。
    # 两个脚本各报一个分数（同一篇实测 82 与 96）会让写稿人不知道信哪个。
    gm = f.get("_meta") or {}
    # 单文件成品没有 fields.json，_meta 为空：院名与联系信息回落到站点表，
    # 否则「医院全称」这类 GEO 项会被整段跳过（实测成品稿漏检）。
    hosp = gm.get("hospital") or SITE_FULL.get(site, "")
    label = gm.get("label", "")
    tel, addr = gm.get("tel", ""), gm.get("addr", "")
    geo_items, tips = [], []

    def gi(name, ok, tip="", optional=False):
        geo_items.append((name, bool(ok), "" if ok else tip, optional))

    head = plain[:300]
    n_hosp = plain.count(hosp) if hosp else 0
    if hosp:
        gi("医院全称", n_hosp,
           f"全文没出现医院名：AI 检索时没法把这篇挂到「{hosp}」这个实体上")
        if n_hosp > 8:
            tips.append(f"医院全称出现 {n_hosp} 次，超过 8 次易被判品牌堆砌，删掉纯重复的")
        # 问答体（43）与短稿不要求开头点名；长文才需要早锚定实体
        gi("开头实体", ch == "43" or cjk < 900 or hosp in head or bool(label and label in head),
           "开头 300 字内没有医院名 / 院区：在导语或第二段点一句机构归属（用 {entity}）")

    # 联络信息：不强制，也不要求做成表格卡。正文里自然带到电话或地址即算
    has_tel = bool(tel and tel in plain)
    dis = re.search(r"([\u4e00-\u9fa5]{2,4}区)", addr)
    st = re.search(r"([\u4e00-\u9fa5]{2,10}(?:路|街|大道))", addr)
    has_addr = bool(dis and st and dis.group(1) in plain and st.group(1) in plain)
    has_hours = "门诊时间" in plain
    has_contact = has_tel or has_addr
    gi("联络信息", has_contact, "正文没有电话或地址（非必填；要给患者入口时写一句）", optional=True)

    # 可摘录结构：表格或 FAQ 小标题，AI 更容易整块引用
    gi("可摘录结构", "<table" in html or bool(re.search(r"(常见问题|常见疑问|FAQ)", plain)),
       "没有表格或 FAQ 小节：AI 更难整块引用")

    n_doc_links = len({u for u in linked if u in own_doc_urls})
    n_eq_links = len({u for u in linked if u in own_eq_urls})
    gi("医生内链", n_doc_links, "没有医生元素：把「本院谁能做」写出来，姓名带官网医生页内链")
    gi("设备内链", n_eq_links, "没有设备元素：点名一台官网公示的设备并带设备页链接")
    h2s = [text_of(x) for x in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", html)]
    gi("问句 H2", any(h.rstrip().endswith(("？", "?")) for h in h2s),
       "没有问句形式的 H2：把 1 个小标题改成真实搜索问句（以「？」结尾）")
    # 可核验事实：资质 / 设备型号 / 具体数值 / 执业主体，四类至少三类才够"非软文"
    fact_kinds = [k for k, pat in FACT_PATTERNS.items() if re.search(pat, plain)]
    gi("可核验事实≥3 类", len(fact_kinds) >= 3,
       f"可核验事实仅 {len(fact_kinds)} 类（{'、'.join(fact_kinds) or '无'}）："
       "补资质等级、设备型号、具体数值任一类")
    # 资质核验块：把"怎么核实"写出来，替掉"正规/权威/放心"
    has_verify = ("zgcx.nhc.gov.cn" in html) or ("执业登记" in plain) or ("怎么核实" in plain)
    gi("资质核验入口", has_verify,
       "没有资质核验入口：补一句「这些都能自查」（机构登记 / 医生执业 / 医保结算的官方查询路径）")
    prof = bool(re.search(r"(主任医师|副主任医师|主治医师|教授|专科主任)", plain))
    if not prof and own_docs:
        prof = any(n in plain for n in own_docs)
    if not prof and hosp:
        prof = any(
            re.search(re.escape(x) + r".{0,16}(专科|科室|门诊|医生)", plain) for x in (hosp, label) if x
        )
    gi("专业归属", prof, "没有专业归属表述：补一句「{entity}××专科」或本院公示医生+职称")
    gi("站内链接", "<a " in html, "正文没有站内链接：链到专科页 / 医生页 / 预约页")
    miss = [n for n, ok, _t, opt in geo_items if not ok and not opt]
    tips += [t for _n, ok, t, _o in geo_items if not ok and t]

    # 软文信号并入总报告：error 级阻塞，其余作提醒
    for lv, msg in slog:
        (errs if lv == "e" else warns).append("[软文] " + msg)

    # ---------------- 输出
    print(f"标题：{title}")
    _h2 = len(re.findall(r"<h2[\s>]", html))
    _refs_i = html.find("参考来源")
    _refs = html[_refs_i:].count("<li") if _refs_i > 0 else 0
    _ext = [u for u in re.findall(r'href="(https?://[^"]+)"', html)
            if not any(d in u for d in OWN_DOMAINS)]
    _auth = [u for u in _ext if any(d in u for d in AUTH_DOMAINS)]
    print(f"体裁：{genre}（{'科室介绍页' if genre == 'dept' else '文章页'}）/ 栏目 {ch}")
    print(f"正文：{cjk} 汉字 / 图片 {len(imgs)} 张 / 表格 {html.count('<table')} 个 / "
          f"H2 {_h2} 个 / H3 {html.count('<h3')} 个")
    print(f"结构：H2 {_h2} 个 / FAQ {html.count('<h3')} 组 / 参考来源 {_refs} 条 / "
          f"权威外链 {len(set(_auth))} 条（站点无 TOC，不做目录）")
    print(f"实体：医生内链 {n_doc_links} 个 / 设备内链 {n_eq_links} 个 / "
          f"联络信息 {'有' if has_contact else '无（非必填）'}")
    print(f"信源：宣传词 {pc} 处（每千字 {pd:.1f}）/ 可核验事实 {len(fact_kinds)} 类"
          f"（{'、'.join(fact_kinds) or '无'}）/ 资质核验 {'有' if has_verify else '无'}")
    print(f"软文信号：{len(slog)} 项" + ("（页面形状仍像宣传稿，逐条改）" if slog else "（词与结构均无）"))
    if fact_names:
        print(f"多源：官网医生 {len(own_docs)} 人 / 院方资料 {len(fact_names)} 人 / "
              f"仅内部有 {len(only_fact)} 人（不可写进正文）")
    _req = [(n, ok) for n, ok, _t, opt in geo_items if not opt]
    _hit = [n for n, ok in _req if ok]
    print(f"GEO 要素：{len(_hit)}/{len(_req)} 项" + (f"（缺：{'、'.join(miss)}）" if miss else "（齐）")
          + "  · 百分制看 audit.py，这里只判有无\n")
    for x in errs:
        print("[x] " + x)
    for x in warns:
        print("[!] " + x)
    for x in tips:
        print("[i] " + x)
    if not errs and not warns:
        print("[ok] 全部检查通过")
    elif not errs:
        print(f"\n[ok] 无阻塞问题（{len(warns)} 条提醒）")
    else:
        print(f"\n[x] {len(errs)} 个问题需要修复后才能发布")
    return 1 if errs else 0


def meta_from_html(html):
    """从单文件成品里读回字段：<title> + 三个 meta，正文取 ART 标记之间那份。

    成品只留一个 .html，字段没有 fields.json 可读，所以藏在 head 里。
    """
    def meta(name):
        m = re.search(r'<meta name="%s" content="([^"]*)"' % name, html, re.I)
        return m.group(1) if m else ""

    m = re.search(r"<title>([\s\S]*?)</title>", html, re.I)
    title = m.group(1).strip() if m else ""
    art = re.search(r"<!--ART:BEGIN-->([\s\S]*?)<!--ART:END-->", html)
    got = {
        "title": title,
        "seotitle": meta("seotitle"),
        "description": meta("description"),
        "keywords": meta("keywords"),
        "site": meta("site"),
        "genre": meta("genre"),
        "updated": meta("updated"),
    }
    ch = meta("channel_id")
    if ch.isdigit():
        got["channel_id"] = int(ch)
    return got, (art.group(1) if art else html)


def main():
    p = sys.argv[1]
    if p.endswith(".json"):
        f = json.load(open(p, encoding="utf-8"))
    else:
        # 手写流程：正文在 article.html，字段在同目录 fields.json
        html = open(p, encoding="utf-8").read()
        f = {"content": html, "title": "", "description": "", "keywords": ""}
        meta_path = os.path.join(os.path.dirname(os.path.abspath(p)), "fields.json")
        if os.path.exists(meta_path):
            try:
                meta = json.load(open(meta_path, encoding="utf-8"))
                f.update({k: v for k, v in meta.items() if k != "content"})
                f["content"] = html
            except Exception:
                pass
        else:
            # 单文件成品：字段写在 head 的 <title>/<meta> 里，正文只取 ART 段
            got, body = meta_from_html(html)
            if got["title"] or got["description"]:
                f.update(got)
                f["content"] = body
    sys.exit(run(f))


if __name__ == "__main__":
    main()
