# HTML 片段库（直接复制，粘进后台即可）

后台编辑器是 kindeditor，**源码模式原样保存 HTML，不过滤**。正文不带站点 CSS，所有样式必须内联——这个文件里每一块都是可直接用的成品，改文字即可，不要改 style。

配色（改主题时才动）：主色 `#0081CC`｜深蓝 `#0B5C93`｜正文 `#3D3D3D`｜标题 `#1B2733`｜浅底 `#F4F9FF`｜边线 `#DDE7F0`。

> 为什么不能省 style：站点 reset 清掉了 `ul` 圆点、`table` 边框和默认字号。少写一条，后台预览就会变成没有圆点的一坨文字。

**默认照这里的样式走，颜色保留。** 底色、左边色条、蓝色字是给读者的视觉分层，正常稿不要去掉。

**颜色可以不加，结构不能省。** 只有在后台过滤样式或用户要朴素版时，才整篇去色——删掉不影响内容、收录和 `check.py` 判定，后台也照存。真正会塌的是字号、行距、间距、圆点和表格线。

| 位置 | 必需（删了会塌） | 可选（删了只是变朴素） |
|---|---|---|
| 导语 / 结论块 | `font-size` `line-height` `margin` | `background` 底色、`border-left` 竖条、`border-radius` |
| H2 / H3 | `font-size` `font-weight` 上下 `margin` | 左侧 `border-left` 竖条、标题蓝色 |
| 表格 | `border-collapse`、单元格 `border`、`padding` | 表头底色、表头蓝字（改加粗即可） |
| 提示块 / 免责块 | `font-size` `line-height` `margin` | 橙 / 灰底色与左边线——改以「注意：」「免责声明：」起头即可 |

整篇都要素色就统一去色，别一半带底一半不带：颜色不承担信息，去掉后靠字号、加粗、表格线撑层级。后台若把 `background` 之类过滤了，直接交素色版，不要为保住颜色换写法。

## 0. 字号一律写 rem，不写 px（2026-12 实测）

站点正文容器 `.zlxm-cont2-text` 的 `font-size` 是 **`1.25rem`**，而 `html` 的根字号是**视口宽度的百分比**：

```css
body, html { font-size: 0.8333333333vw; }                                  /* >1366px */
@media (min-width:1024px) and (max-width:1366px) { body,html{ font-size:1vw } }
@media (min-width:767px)  and (max-width:1024px) { body,html{ font-size:1.1111111111vw } }
@media (max-width:767px)  { body,html{ font-size:14px } }
```

所以同一段文字，窗口越宽字越大：1920 屏 1rem=16px，1440 屏 1rem=12px，1280 屏 1rem=12.8px。

**钉死 px 的后果**（屈光页实测，对照白内障页）：

| 元素 | 白内障页（继承站点）1920 | 屈光页（内联 px） | 差 |
|---|---|---|---|
| H2 | 32px | 22px | −31% |
| H3 | 28px | 18px | −36% |
| H4 医生名 | 24px | 16px | −33% |
| 正文 p | 20px | 16px | −20% |
| 表格 td | 16px | 15px | −6% |

1440 屏差距缩到 2—3px，1280 屏几乎持平——所以小屏预览看不出来，一到宽屏就「整页字小一号」。

**写法**（2026-12 起所有稿件、`build.py` 与本文片段统一）：

| 元素 | font-size | line-height |
|---|---|---|
| 正文 p / li | `1.25rem` | `1.6` |
| H2 章节 | `2rem` | `1.2` |
| H3 小节 | `1.75rem` | `1.2` |
| H4 医生名 / 条目标题 | `1.5rem` | `1.2` |
| 表格 td / th | `1rem` | `2` |
| 提示块 / 引用 | `1rem` | `1.7` |
| 图注 / 来源 / 免责小字 | `0.8125rem`—`0.875rem` | `1.6` |

这样在任何窗口宽度下都与白内障、斜弱视等老科室页逐像素对齐（实测 1920 / 1440 / 1280 三档全一致）。

**唯一例外**：`<span>` 里的极小注脚（如「※ 数据来源…」）可以用 `0.8125rem`，仍不写 px。

---

## 0. 拼装顺序（照这个来，不要自由排序）

| 顺序 | 模块 | 用哪一节 |
|---|---|---|
| 1 | 导语：结论 + 数字 + 出处 | §1 |
| 2 | 编辑与审阅声明 | §16 |
| 3 | 结论节：答案前置，形态五选一 | §5 + §3 |
| 4—11 | 主体 H2（每节一个问题） | §3 + §2 + §4 + §5 |
| 12 | 证据强度表 | §17 |
| 13 | 边界与异常信号 | §7 |
| 14 | 在本院谁做 | §12 |
| 15 | 常见问题 ×6 | §9 |
| 16 | 参考来源（学术格式） | §13 |
| 17 | 免责声明 | §14 |

**不做目录**：站点没有 TOC 组件，见 §15。结构细节与字数下限见 `SKILL.md` §三 Step 2。

**体裁是介绍页（`genre=dept`）时不要照上表**，改用 §20 的拼装顺序，骨架见 `references/dept-page.md`。

## 1. 导语（文章第一段）

```html
<p style="margin:0 0 20px;padding:14px 16px;background:#F4F9FF;border-left:4px solid #0081CC;border-radius:6px;font-size:1.25rem;line-height:1.6;color:#1B2733;text-align:justify;">……（一到两句，直接回答标题里的问题；不要以「先给结论」起头，那四个字是模板痕迹）</p>
```

## 2. 正文段落

```html
<p style="margin:0 0 18px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">段落内容。</p>
```

## 3. 小标题

```html
<h2 style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:2rem;line-height:1.2;font-weight:700;color:#1B2733;">一、小标题</h2>

<h3 style="margin:26px 0 12px;font-size:1.75rem;line-height:1.2;font-weight:700;color:#0B5C93;">次级小标题</h3>
```

**不要写 `<h1>`**：模板已用文章标题渲染 H1，正文再写会破坏结构。

## 4. 列表

```html
<ul style="margin:0 0 18px;padding:0 0 0 22px;list-style:disc outside;">
  <li style="margin:0 0 10px;list-style:disc outside;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">条目一；</li>
  <li style="margin:0 0 10px;list-style:disc outside;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">条目二。</li>
</ul>

<ol style="margin:0 0 18px;padding:0 0 0 24px;list-style:decimal outside;">
  <li style="margin:0 0 10px;list-style:decimal outside;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">第一步；</li>
</ol>
```

`list-style` 必须写在 `<ul>` 和 `<li>` **两处**，只写一处部分浏览器不生效。

## 5. 表格

```html
<div style="margin:0 0 22px;overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;font-size:1rem;line-height:1.8;border:1px solid #DDE7F0;background:#fff;">
  <thead>
    <tr>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;white-space:nowrap;">对比维度</th>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;white-space:nowrap;">A</th>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;white-space:nowrap;">B</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td style="padding:10px 12px;text-align:left;vertical-align:middle;border:1px solid #DDE7F0;color:#3D3D3D;">是否制瓣</td>
      <td style="padding:10px 12px;text-align:left;vertical-align:middle;border:1px solid #DDE7F0;color:#3D3D3D;">不制瓣</td>
      <td style="padding:10px 12px;text-align:left;vertical-align:middle;border:1px solid #DDE7F0;color:#3D3D3D;">制作角膜瓣</td>
    </tr>
  </tbody>
</table>
</div>
```

**宽度只写 `100%`，永远不写 `760px` 这类固定值。** 写死宽度在桌面看没问题，手机上是横向滚动的破版；有的编辑器还会把整表撑出正文容器。列宽用百分比，需要不换行的表头加 `white-space:nowrap` 就够。

## 6. 提示框

结论句（浅蓝）：

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#F4F9FF;border:1px solid #D6E8F8;border-left:4px solid #0081CC;border-radius:8px;font-size:1rem;line-height:1.7;color:#27485F;">
  <p style="margin:0 0 8px;font-weight:700;">一句话记住</p>
  <p style="margin:0 0 8px;">内容。</p>
</div>
```

注意/禁忌（浅橙）：

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#FFF8EC;border:1px solid #FBE3BD;border-left:4px solid #F39800;border-radius:8px;font-size:1rem;line-height:1.7;color:#6B4A12;">
  <p style="margin:0 0 8px;font-weight:700;">这些情况建议尽快就诊</p>
  <p style="margin:0 0 8px;">内容。</p>
</div>
```

## 7. 边界段（术前排除项）

替代「只讲好」的那一段，AI 自己从 `data/hospital-facts.json` 的 `diseases[].contraindication` 取，写 3—5 条。

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#F4F9FF;border:1px solid #D6E8F8;border-left:4px solid #0081CC;border-radius:8px;font-size:1rem;line-height:1.7;color:#27485F;">
  <p style="margin:0 0 8px;font-weight:700;">全飞秒：术前筛查常见的排除项</p>
  <p style="margin:0 0 6px;">· 眼部活动性炎症</p>
  <p style="margin:0 0 6px;">· 已确诊的圆锥角膜</p>
  <p style="margin:0 0 6px;">· 重度干眼</p>
  <p style="margin:8px 0 0;font-size:0.8125rem;color:#6B6B6B;">以上为常见排除项，能否手术须以到院检查结果与医生评估为准。<br>复查节奏：术后 1 天、1 周、1 个月、3 个月。</p>
</div>
```

禁忌症**只能来自资料**，不能凭印象写——编禁忌比编疗效更容易出事。

## 8. 行动卡（CTA）

一篇最多 1 个，放文末。

```html
<div style="margin:32px 0;padding:22px 20px;background:linear-gradient(135deg,#0081CC 0%,#0B5C93 100%);border-radius:10px;text-align:center;">
  <p style="margin:0 0 8px;font-size:1.5rem;font-weight:700;color:#fff;">不确定自己适合哪种？先做一次完整评估</p>
  <p style="margin:0 0 16px;font-size:0.875rem;line-height:1.8;color:#E8F4FF;">能否手术、选哪种方式，取决于检查数据。</p>
  <a href="https://www.pr020.com/registration" style="display:inline-block;margin:4px 6px;padding:10px 22px;background:#fff;color:#0081CC;font-size:1rem;font-weight:700;text-decoration:none;border-radius:6px;" target="_blank" rel="noopener">在线预约</a>
  <a href="tel:020-22880539" style="display:inline-block;margin:4px 6px;padding:10px 22px;background:#fff;color:#0081CC;font-size:1rem;font-weight:700;text-decoration:none;border-radius:6px;">电话咨询 020-22880539</a>
</div>
```

## 9. FAQ

```html
<h3 style="margin:28px 0 10px;padding:0 0 0 10px;border-left:3px solid #6FBA2C;font-size:1.75rem;line-height:1.2;font-weight:700;color:#1B2733;">全飞秒一定比半飞秒好吗？</h3>
<p style="margin:0 0 18px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">不是。两者是不同技术路径……</p>
```

问题必须是真的会被搜索的问句，不要自造。

## 10. 联络信息（按需，一句话）

**默认不写。** 科普稿、问答稿不要放院区信息表——那是广告位的形状。

只有这三类稿子需要「怎么到院」：就诊指引、活动/义诊通知、新开专科或门诊时间调整。写法是一句话，不列表：

```html
<p style="margin:0 0 18px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">需要现场评估的，可在门诊时间（上午 08:00—12:00、下午 13:30—17:30，无节假日）到番禺院区，地址是番禺区东环街东艺路 137 号；术前检查与手术排期可先致电 020-22880539 咨询。</p>
```

越秀院区换成：越秀区侨光路 8 号华侨大厦 B 座，020-83299988，上午 08:30—12:00 / 下午 14:00—17:30。

即使是这类稿子，也只出现一次。不要在开头、结尾各放一遍。

## 11. 资质核验块

替代「正规 / 权威 / 放心」，给读者能自己查的入口。三个入口都要带可点链接（已实测 200），不要只写名称。

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#FAFAFA;border-left:3px solid #C9C9C9;border-radius:4px;font-size:0.875rem;line-height:1.9;color:#5A5A5A;">
  <p style="margin:0 0 8px;font-weight:700;color:#3D3D3D;">资质怎么核实</p>
  <p style="margin:0 0 6px;">· 机构登记（名称、地址、诊疗科目）：国家卫生健康委官网「医院执业登记」查询，<a href="https://zgcx.nhc.gov.cn/unit" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">zgcx.nhc.gov.cn/unit</a></p>
  <p style="margin:0 0 6px;">· 医生执业地点与范围：同站「执业医师」查询，<a href="https://zgcx.nhc.gov.cn/doctor" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">zgcx.nhc.gov.cn/doctor</a>，可按姓名核对文中医生</p>
  <p style="margin:0 0 6px;">· 医保定点与结算：<a href="https://fuwu.nhsa.gov.cn/" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">国家医保服务平台</a>，或广州市医保目录</p>
</div>
```

## 12. 医生深度卡

一篇最多 1 个。姓名链到该医生在本院的官网页——**链接必须是本院公示的医生页**，跨院区的会被自检拦。

```html
<div style="margin:0 0 22px;padding:16px;background:#FAFCFF;border:1px solid #DDE7F0;border-radius:8px;">
  <p style="margin:0 0 12px;font-size:1.25rem;"><a href="https://www.pr020.com/Refractive-Surgery/19" style="color:#0081CC;font-weight:700;text-decoration:none;" target="_blank" rel="noopener">刘泉</a><span style="margin-left:8px;font-size:0.8125rem;color:#8A8A8A;">院长/主任医师/教授</span></p>
  <p style="margin:0 0 8px;font-size:0.875rem;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">科室</span>屈光手术专科</p>
  <p style="margin:0 0 8px;font-size:0.875rem;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">原任</span>中山大学中山眼科中心屈光手术治疗中心原主任</p>
  <p style="margin:0 0 8px;font-size:0.875rem;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">学术任职</span>中国全飞秒技术专家协作组副组长；中国ICL手术核心专家组成员</p>
  <p style="margin:12px 0 0;padding-top:10px;border-top:1px solid #EAF0F6;font-size:0.75rem;line-height:1.8;color:#8A8A8A;">职称与任职据医院公示资料整理，出诊以当日排班为准。</p>
</div>
```

资料从 `data/hospital-facts.json` 的 `doctors[]` 取（`former` / `society` / `volume` / `cert`），**学会任职最多写 2 条**，写多了像人物宣传页。

## 13. 参考来源（学术格式）

≥ 4 条，全部从 `data/citations.json` 取。每条：**作者. 标题. 期刊. 年份.** + PMID 或原文链接。

```html
<h2 style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:2rem;line-height:1.2;font-weight:700;color:#1B2733;">参考来源</h2>
<ul style="margin:0 0 18px;padding:0 0 0 20px;list-style:none;">
  <li style="margin:0 0 10px;padding:0 0 0 20px;font-size:0.875rem;line-height:1.8;color:#6B6B6B;">Lawrence D, Fedorowicz Z, van Zuuren EJ. Day care versus in-patient surgery for age-related cataract. <em>Cochrane Database Syst Rev.</em> 2015;(11):CD004242. <a href="https://pubmed.ncbi.nlm.nih.gov/26524611/" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">PMID 26524611</a></li>
  <li style="margin:0 0 10px;padding:0 0 0 20px;font-size:0.875rem;line-height:1.8;color:#6B6B6B;">中华医学会眼科学分会白内障及人工晶状体学组. 中国成人白内障摘除手术指南（2023年）. <em>中华眼科杂志.</em> 2023. <a href="https://www.gzzoc.org.cn/sites/zoc.live1.sysucloud2.sysu.edu.cn/files/2025-10/zhongguochengrenbaineizhangzhaichushoushuzhinan-2023nian.pdf" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">原文 PDF</a></li>
</ul>
```

三条铁律：正文引用的每个数字，这里必须查得到；这里列出的每一条，正文必须用到；查不到就不写，不要编 PMID。

## 14. 免责声明

必须在全文最后一行。

```html
<p style="margin:28px 0 0;padding-top:16px;border-top:1px solid #E8E8E8;font-size:0.8125rem;line-height:1.8;color:#8A8A8A;">温馨提示：本文为眼健康科普内容，不能替代医生面诊与个体化诊疗建议。能否手术、选择何种术式及术后恢复情况，须以术前检查数据与专科医生面诊评估为准。</p>
```

## 15. 目录（不做）

站点模板不生成目录，普瑞后台也没有这个组件。**正文一律不放目录。**

不放的三个理由：锚点在后台编辑器里存不住、条目要手抄容易和标题对不上、占掉首屏位置挡住导语里的结论。

H2 本身就是导航。如果确实需要一节概览，用 §5 的结论表——它既是目录也是答案。

**结论节标题不许写「先给结论 / 结论先行 / 小结 / 概述」**：位置固定没问题，标题必须承载答案，见 `SKILL.md` §11.4。

## 16. 编辑与审阅声明

紧跟导语，独立一段，交代四件事：谁整理、依据什么、谁审、不提供什么。

```html
<p style="margin:0 0 22px;font-size:0.875rem;line-height:1.9;color:#7A7A7A;text-align:justify;">本文由广州番禺普瑞眼科医院白内障专科整理，依据《中国成人白内障摘除手术指南（2023年）》与 Cochrane 系统综述等公开资料，涉及本院诊疗安排的部分以院内流程为准；本文为健康科普，不能替代医生面诊。</p>
```

规则：
- 「依据××指南」必须与 §13 参考来源里的条目对得上；
- **不许写「经××主任审阅」**，除非真有审阅记录；
- 不写「权威」「资深」「专家团队倾力打造」。

## 17. 证据强度表

专设一节，把本文结论按证据硬度分档。这一节最容易被 AI 整段引用，也是"非软文"的最强信号。

```html
<h2 id="s10" style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:2rem;line-height:1.2;font-weight:700;color:#1B2733;">十、这些结论的证据有多硬</h2>

<div style="margin:0 0 22px;overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;font-size:1rem;line-height:1.8;border:1px solid #DDE7F0;background:#fff;">
  <thead>
    <tr>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;">结论</th>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;white-space:nowrap;">证据等级</th>
      <th style="padding:10px 12px;background:#EAF4FC;color:#0B5C93;font-weight:700;text-align:left;border:1px solid #DDE7F0;">依据</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;">日间手术与住院手术的术后视力提升相当</td>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;white-space:nowrap;">高</td>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;">2 项随机对照试验的系统综述</td>
    </tr>
    <tr>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;">术后第 1 天复查能减少并发症</td>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;white-space:nowrap;">低</td>
      <td style="padding:10px 12px;border:1px solid #DDE7F0;color:#3D3D3D;">以观察性研究为主，缺 RCT</td>
    </tr>
  </tbody>
</table>
</div>
```

3—5 行。**弱的必须标弱**，并说明缺什么证据。

## 18. 科室简介块（介绍页专用）

体裁 `dept` 的第一节，紧跟页面标题，**不加 H2**——顶部已显示分类名（「屈光手术专科」），正文再写「屈光手术专科简介」是同一句话说两遍。

**不加底色、不加竖线、不缩进**：简介就是正文的第一组段落，靠段间距与下方 H2 拉开层级。三条理由，都是实测出来的：

- 一篇 5,000 字的介绍页，开头一块 500 多字的浅底方块会把视线钉在这里，后面的 H2、H3 层级全被压掉；
- 后台编辑器对 `background` 时删时留，同一篇文章里三个浅底框，出稿可能是「一个有色、两个没色」；
- 同款橙底框还会被用在编辑声明与文末免责上——那两处恰恰是**不该抢眼**的告知性内容，浅底反而把读者引过去。

```html
<blockquote style="margin:0 0 20px;padding:0;border:0;">
<p style="margin:0 0 14px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">{医院名}是<a href="…/about-us" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">国家三级专科医院</a>、广州市医保定点医院。{科室}由 A 教授与 B 教授两位博士生导师领衔。</p>
<p style="margin:0 0 14px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">A 教授曾任……，现任……；B 教授任……，为……认证医生。</p>
<p style="margin:0 0 14px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">专科开展……（术式逐一点名），整体覆盖……度近视、……度以内散光；具体到某一种术式，以设备与晶体的注册适用范围为准。</p>
<p style="margin:0 0 14px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">设备方面，配备……（3—5 台，写型号），手术在层流净化手术室进行。</p>
<p style="margin:0;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">流程上，先完成 N 项术前检查，再由医生判断；针对……（几类难例）提供个体化方案。</p>
</blockquote>
```

**外壳留在 `<blockquote>`、样式清零，是有用的**：`check.py` 靠 `<blockquote` 或「简介」字样认这一节（简介块不带 H2 后，正文里往往没有「简介」二字了），渲染上与普通段落一模一样。`border:0` 必写——`blockquote` 默认带 1px 边框和 40px 左右缩进，不清掉会在手机上缩成一条窄栏。

段长 90—130 字，单段超 150 字拆开——整块是介绍页唯一允许写长的地方，但仍得分段。最后一段留 `margin:0`，下一节 H2 自带 `margin-top:38px`，中间不用再垫空白。

## 19. 医生群像卡（介绍页专用）

介绍页要写 3—5 人，**用 H4 卡，不用 §12 的深色卡**：深卡适合单篇科普聚焦一人，连排五个会像人物宣传页。

```html
<h3 style="margin:26px 0 14px;font-size:1.75rem;line-height:1.2;font-weight:700;color:#0B5C93;">（一）医生团队：两位博导领衔，七位医师联合出诊</h3>

<p style="margin:0 0 18px;font-size:1.25rem;line-height:1.6;color:#3D3D3D;text-align:justify;">现有医师 7 人，由 A、B 领衔，另有 C、D、E。分工上，A 负责……，B 侧重……，C 主持……。姓名可点开核对执业信息，当日谁出诊以排班为准。</p>

<h4 style="margin:24px 0 10px;font-size:1.25rem;line-height:1.6;font-weight:700;color:#1B2733;"><a href="…/Refractive-Surgery/18" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">刘泉</a>｜集团副总院长 · 屈光学组组长 · 二级主任医师、教授、博士生导师</h4>

<p style="margin:0 0 12px;font-size:1rem;line-height:1.9;color:#3D3D3D;text-align:justify;">{履历：原任 + 师承 + 年限}</p>
<p style="margin:0 0 12px;font-size:1rem;line-height:1.9;color:#3D3D3D;text-align:justify;"><b style="color:#1B2733;">学术与手术量：</b>{课题/论文/认证/例数}</p>
<p style="margin:0 0 18px;font-size:1rem;line-height:1.9;color:#3D3D3D;text-align:justify;"><b style="color:#1B2733;">主要方向：</b>{哪种难例找他}</p>
```

规则：
- H4 标题行格式固定为「姓名｜职务 · 职称」，姓名带本院医生页内链；
- 每人 3 段，每段 ≤120 字；写满 5 人就停，其余并入 lead-in 名单；
- **连续两篇不能都用这个形态**：另一篇改成三列表（姓名／职称／履历与手术量），见 `SKILL.md` §11.4。

## 20. 介绍页拼装顺序

| 顺序 | 模块 | 用哪一节 |
|---|---|---|
| 1 | 导语结论段 | §2（不用 §1 的底纹卡） |
| 2 | 编辑声明 | §16 |
| 3 | 简介块（**不加 H2**，紧跟标题） | §18 |
| 4 | 实力四小节：医生 / 设备 / 复杂病例 / 资质 | §19 + §3 + §5 |
| 5 | 术式表 / 检查表 | §5 |
| 6 | 不适合人群 | §7 |
| 7 | 认知边界 / 费用医保 / 流程 / 异常信号 | §2 + §3 + §4 |
| 8 | 证据强度 | §17 |
| 9 | FAQ ×6 | §9 |
| 10 | 参考来源 | §13 |
| 11 | 免责 | §14 |

逐段要求与硬指标见 `references/dept-page.md`。

## 21. 粘贴件与体积（要发布才看）

后台 `content` 列是 MySQL `TEXT`，**上限 65,535 字节**（中文一字 3 字节）。一篇 5,000 汉字的介绍页，文字本身就 15 KB，每个 `<p>` 再带 `font-size / line-height / color / text-align`，标准粘贴件 30—40 KB 是常态；更新已上线文章时旧正文还占着位置，两份相加就报：

```
SQLSTATE[22001]: 1406 Data too long for column 'content'
```

**不要直接把 `article.html` 粘进去**。跑：

```bash
python scripts/make_paste.py <稿件目录>
```

它会做三件事，然后出一个 `preview.html` 到系统临时目录：

| 动作 | 说明 |
|---|---|
| 去垃圾 | 抽掉浏览器复制带出的 `scrollbar-*`、`-ms-*`、`mso-*`、整条 `font-family`、`background-color:#FFFFFF` |
| **删块 ID** | `data-page-node-id="ozELr8ocawMKrcD9x3WzmF"`、`class`、`contenteditable`——后台富文本每块加一个，实测一篇 5,279 字的稿子有 **186 个、7,998 B，占全文 19.1%** |
| **压换行** | 一行一标签的排版有 160 多个 `\r\n`，HTML 渲染不看这些空白 |
| 压公共样式 | 精简版把 `font-size / line-height / color` 提到外层一个 `<div>` |
| 修表格 | 所有 `<table>` 宽度改成 `100%` |

体积账要按**磁盘字节**算，别用 Python 的 `len(s.encode())`——Windows 下文本模式写入会把 `\n` 变成 `\r\n`，两者能差 8 KB。看脚本打印的数字。

| 页面上的按钮 | 复制什么 |
|---|---|
| 复制精简版 | 正文 HTML，**默认用这个**，比标准小 2—15% |
| 复制标准版 | 正文 HTML，样式最全 |
| 复制带浏览器样式 | 兜底方案，体积最大 |
| SEO 标题 / 关键词 / 摘要：字段名后面的「复制」 | 该字段纯文本，回后台直接贴（按钮不跟值走，摘要折行也不会跑位） |

用 `python scripts/preview.py` 起 http 服务后按钮才生效（`file://` 下剪贴板被禁用）。

**粘之前先清空**：编辑已有文章的正文框 `Ctrl+A` → 删除 → 确认空了 → 再粘。不清空就是新旧相加，这是 1406 的头号原因。

体积三档：`<55%` 直接粘；`55—85%` 用精简版且必须清空；`>85%` 拆篇或砍段，别去试提交。

**从源头就写轻一点**：手写时可以让一个外层 `<div>` 承载公共字体字号，段落只写 `margin` 与 `text-align`，粘出来一样的效果，体积小一截：

```html
<div style="font-size:1.25rem;line-height:1.6;color:#3D3D3D;font-family:inherit;">
<p style="margin:0 0 14px;text-align:justify;">正文段落……</p>
```
