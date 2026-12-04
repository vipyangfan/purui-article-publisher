# HTML 片段库（直接复制，粘进后台即可）

后台编辑器是 kindeditor，**源码模式原样保存 HTML，不过滤**。正文不带站点 CSS，所有样式必须内联——这个文件里每一块都是可直接用的成品，改文字即可，不要改 style。

配色（改主题时才动）：主色 `#0081CC`｜深蓝 `#0B5C93`｜正文 `#3D3D3D`｜标题 `#1B2733`｜浅底 `#F4F9FF`｜边线 `#DDE7F0`。

> 为什么不能省 style：站点 reset 清掉了 `ul` 圆点、`table` 边框和默认字号。少写一条，后台预览就会变成没有圆点的一坨文字。

---

## 0. 拼装顺序（照这个来，不要自由排序）

| 顺序 | 模块 | 用哪一节 |
|---|---|---|
| 1 | 导语：结论 + 数字 + 出处 | §1 |
| 2 | 编辑与审阅声明 | §16 |
| 3 | 先给结论：一张表 | §5 + §3 |
| 4—11 | 主体 H2（每节一个问题） | §3 + §2 + §4 + §5 |
| 12 | 证据强度表 | §17 |
| 13 | 边界与异常信号 | §7 |
| 14 | 在本院谁做 | §12 |
| 15 | 常见问题 ×6 | §9 |
| 16 | 参考来源（学术格式） | §13 |
| 17 | 免责声明 | §14 |

**不做目录**：站点没有 TOC 组件，见 §15。结构细节与字数下限见 `SKILL.md` §三 Step 2。

## 1. 导语（文章第一段）

```html
<p style="margin:0 0 20px;padding:14px 16px;background:#F4F9FF;border-left:4px solid #0081CC;border-radius:6px;font-size:16px;line-height:1.9;color:#1B2733;text-align:justify;">先给结论：……（一到两句，直接回答标题里的问题）</p>
```

## 2. 正文段落

```html
<p style="margin:0 0 18px;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">段落内容。</p>
```

## 3. 小标题

```html
<h2 style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:20px;line-height:1.5;font-weight:700;color:#1B2733;">一、小标题</h2>

<h3 style="margin:26px 0 12px;font-size:17px;line-height:1.6;font-weight:700;color:#0B5C93;">次级小标题</h3>
```

**不要写 `<h1>`**：模板已用文章标题渲染 H1，正文再写会破坏结构。

## 4. 列表

```html
<ul style="margin:0 0 18px;padding:0 0 0 22px;list-style:disc outside;">
  <li style="margin:0 0 10px;list-style:disc outside;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">条目一；</li>
  <li style="margin:0 0 10px;list-style:disc outside;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">条目二。</li>
</ul>

<ol style="margin:0 0 18px;padding:0 0 0 24px;list-style:decimal outside;">
  <li style="margin:0 0 10px;list-style:decimal outside;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">第一步；</li>
</ol>
```

`list-style` 必须写在 `<ul>` 和 `<li>` **两处**，只写一处部分浏览器不生效。

## 5. 表格

```html
<div style="margin:0 0 22px;overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;font-size:15px;line-height:1.6;border:1px solid #DDE7F0;background:#fff;">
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

## 6. 提示框

结论句（浅蓝）：

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#F4F9FF;border:1px solid #D6E8F8;border-left:4px solid #0081CC;border-radius:8px;font-size:15px;line-height:1.85;color:#27485F;">
  <p style="margin:0 0 8px;font-weight:700;">一句话记住</p>
  <p style="margin:0 0 8px;">内容。</p>
</div>
```

注意/禁忌（浅橙）：

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#FFF8EC;border:1px solid #FBE3BD;border-left:4px solid #F39800;border-radius:8px;font-size:15px;line-height:1.85;color:#6B4A12;">
  <p style="margin:0 0 8px;font-weight:700;">这些情况建议尽快就诊</p>
  <p style="margin:0 0 8px;">内容。</p>
</div>
```

## 7. 边界段（术前排除项）

替代「只讲好」的那一段，AI 自己从 `data/hospital-facts.json` 的 `diseases[].contraindication` 取，写 3—5 条。

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#F4F9FF;border:1px solid #D6E8F8;border-left:4px solid #0081CC;border-radius:8px;font-size:15px;line-height:1.85;color:#27485F;">
  <p style="margin:0 0 8px;font-weight:700;">全飞秒：术前筛查常见的排除项</p>
  <p style="margin:0 0 6px;">· 眼部活动性炎症</p>
  <p style="margin:0 0 6px;">· 已确诊的圆锥角膜</p>
  <p style="margin:0 0 6px;">· 重度干眼</p>
  <p style="margin:8px 0 0;font-size:13px;color:#6B6B6B;">以上为常见排除项，能否手术须以到院检查结果与医生评估为准。<br>复查节奏：术后 1 天、1 周、1 个月、3 个月。</p>
</div>
```

禁忌症**只能来自资料**，不能凭印象写——编禁忌比编疗效更容易出事。

## 8. 行动卡（CTA）

一篇最多 1 个，放文末。

```html
<div style="margin:32px 0;padding:22px 20px;background:linear-gradient(135deg,#0081CC 0%,#0B5C93 100%);border-radius:10px;text-align:center;">
  <p style="margin:0 0 8px;font-size:18px;font-weight:700;color:#fff;">不确定自己适合哪种？先做一次完整评估</p>
  <p style="margin:0 0 16px;font-size:14px;line-height:1.8;color:#E8F4FF;">能否手术、选哪种方式，取决于检查数据。</p>
  <a href="https://www.pr020.com/registration" style="display:inline-block;margin:4px 6px;padding:10px 22px;background:#fff;color:#0081CC;font-size:15px;font-weight:700;text-decoration:none;border-radius:6px;" target="_blank" rel="noopener">在线预约</a>
  <a href="tel:020-22880539" style="display:inline-block;margin:4px 6px;padding:10px 22px;background:#fff;color:#0081CC;font-size:15px;font-weight:700;text-decoration:none;border-radius:6px;">电话咨询 020-22880539</a>
</div>
```

## 9. FAQ

```html
<h3 style="margin:28px 0 10px;padding:0 0 0 10px;border-left:3px solid #6FBA2C;font-size:17px;line-height:1.6;font-weight:700;color:#1B2733;">全飞秒一定比半飞秒好吗？</h3>
<p style="margin:0 0 18px;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">不是。两者是不同技术路径……</p>
```

问题必须是真的会被搜索的问句，不要自造。

## 10. 联络信息（按需，一句话）

**默认不写。** 科普稿、问答稿不要放院区信息表——那是广告位的形状。

只有这三类稿子需要「怎么到院」：就诊指引、活动/义诊通知、新开专科或门诊时间调整。写法是一句话，不列表：

```html
<p style="margin:0 0 18px;font-size:16px;line-height:1.9;color:#3D3D3D;text-align:justify;">需要现场评估的，可在门诊时间（上午 08:00—12:00、下午 13:30—17:30，无节假日）到番禺院区，地址是番禺区东环街东艺路 137 号；术前检查与手术排期可先致电 020-22880539 咨询。</p>
```

越秀院区换成：越秀区侨光路 8 号华侨大厦 B 座，020-83299988，上午 08:30—12:00 / 下午 14:00—17:30。

即使是这类稿子，也只出现一次。不要在开头、结尾各放一遍。

## 11. 资质核验块

替代「正规 / 权威 / 放心」，给读者能自己查的入口。三个入口都要带可点链接（已实测 200），不要只写名称。

```html
<div style="margin:0 0 22px;padding:14px 16px;background:#FAFAFA;border-left:3px solid #C9C9C9;border-radius:4px;font-size:14px;line-height:1.9;color:#5A5A5A;">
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
  <p style="margin:0 0 12px;font-size:16px;"><a href="https://www.pr020.com/Refractive-Surgery/19" style="color:#0081CC;font-weight:700;text-decoration:none;" target="_blank" rel="noopener">刘泉</a><span style="margin-left:8px;font-size:13px;color:#8A8A8A;">院长/主任医师/教授</span></p>
  <p style="margin:0 0 8px;font-size:14px;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">科室</span>屈光手术专科</p>
  <p style="margin:0 0 8px;font-size:14px;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">原任</span>中山大学中山眼科中心屈光手术治疗中心原主任</p>
  <p style="margin:0 0 8px;font-size:14px;line-height:1.8;color:#3D3D3D;"><span style="display:inline-block;min-width:64px;color:#8A8A8A;">学术任职</span>中国全飞秒技术专家协作组副组长；中国ICL手术核心专家组成员</p>
  <p style="margin:12px 0 0;padding-top:10px;border-top:1px solid #EAF0F6;font-size:12px;line-height:1.8;color:#8A8A8A;">职称与任职据医院公示资料整理，出诊以当日排班为准。</p>
</div>
```

资料从 `data/hospital-facts.json` 的 `doctors[]` 取（`former` / `society` / `volume` / `cert`），**学会任职最多写 2 条**，写多了像人物宣传页。

## 13. 参考来源（学术格式）

≥ 4 条，全部从 `data/citations.json` 取。每条：**作者. 标题. 期刊. 年份.** + PMID 或原文链接。

```html
<h2 style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:20px;line-height:1.5;font-weight:700;color:#1B2733;">参考来源</h2>
<ul style="margin:0 0 18px;padding:0 0 0 20px;list-style:none;">
  <li style="margin:0 0 10px;padding:0 0 0 20px;font-size:14px;line-height:1.8;color:#6B6B6B;">Lawrence D, Fedorowicz Z, van Zuuren EJ. Day care versus in-patient surgery for age-related cataract. <em>Cochrane Database Syst Rev.</em> 2015;(11):CD004242. <a href="https://pubmed.ncbi.nlm.nih.gov/26524611/" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">PMID 26524611</a></li>
  <li style="margin:0 0 10px;padding:0 0 0 20px;font-size:14px;line-height:1.8;color:#6B6B6B;">中华医学会眼科学分会白内障及人工晶状体学组. 中国成人白内障摘除手术指南（2023年）. <em>中华眼科杂志.</em> 2023. <a href="https://www.gzzoc.org.cn/sites/zoc.live1.sysucloud2.sysu.edu.cn/files/2025-10/zhongguochengrenbaineizhangzhaichushoushuzhinan-2023nian.pdf" style="color:#0081CC;text-decoration:none;" target="_blank" rel="noopener">原文 PDF</a></li>
</ul>
```

三条铁律：正文引用的每个数字，这里必须查得到；这里列出的每一条，正文必须用到；查不到就不写，不要编 PMID。

## 14. 免责声明

必须在全文最后一行。

```html
<p style="margin:28px 0 0;padding-top:16px;border-top:1px solid #E8E8E8;font-size:13px;line-height:1.8;color:#8A8A8A;">温馨提示：本文为眼健康科普内容，不能替代医生面诊与个体化诊疗建议。能否手术、选择何种术式及术后恢复情况，须以术前检查数据与专科医生面诊评估为准。</p>
```

## 15. 目录（不做）

站点模板不生成目录，普瑞后台也没有这个组件。**正文一律不放目录。**

不放的三个理由：锚点在后台编辑器里存不住、条目要手抄容易和标题对不上、占掉首屏位置挡住导语里的结论。

H2 本身就是导航。如果确实需要一节概览，用 §5 的「先给结论」表——它既是目录也是答案。

## 16. 编辑与审阅声明

紧跟导语，独立一段，交代四件事：谁整理、依据什么、谁审、不提供什么。

```html
<p style="margin:0 0 22px;font-size:14px;line-height:1.9;color:#7A7A7A;text-align:justify;">本文由广州番禺普瑞眼科医院白内障专科整理，依据《中国成人白内障摘除手术指南（2023年）》与 Cochrane 系统综述等公开资料，涉及本院诊疗安排的部分以院内流程为准；本文为健康科普，不能替代医生面诊。</p>
```

规则：
- 「依据××指南」必须与 §13 参考来源里的条目对得上；
- **不许写「经××主任审阅」**，除非真有审阅记录；
- 不写「权威」「资深」「专家团队倾力打造」。

## 17. 证据强度表

专设一节，把本文结论按证据硬度分档。这一节最容易被 AI 整段引用，也是"非软文"的最强信号。

```html
<h2 id="s10" style="margin:38px 0 16px;padding:0 0 0 12px;border-left:4px solid #0081CC;font-size:20px;line-height:1.5;font-weight:700;color:#1B2733;">十、这些结论的证据有多硬</h2>

<div style="margin:0 0 22px;overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;font-size:15px;line-height:1.6;border:1px solid #DDE7F0;background:#fff;">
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
