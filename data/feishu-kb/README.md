# 飞书知识库（唯一事实来源）

来源：飞书「广州普瑞内容知识库」<https://dqqslxaq2y.feishu.cn/drive/folder/ODCWfX6vAlyCCUdXQIXcXEg3nYf>
公开外链可读（免登录），2026-12-23 全量抓取。**价格表目录不抓、不引**（院方口径）。

| 目录 / 文件 | 内容 |
|---|---|
| `docs/01医院介绍/` | 广州、番禺两篇医院介绍（18 节：基本信息、资质、规模、科室设置、设备平台、新闻口径…） |
| `docs/02科室介绍-广州/` `03科室介绍-番禺/` | 16 个科室介绍（定位、团队构成、诊疗范围、术式、设备、认证、写作红线） |
| `docs/04医生介绍-广州/` `05医生介绍-番禺/` | 32 位医生介绍（职称职务、执业院区、履历、擅长、手术量口径、可用句、红线） |
| `docs/索引｜AI 语料库（医院·科室·医生）.md` | 院方写的使用说明：18 节结构、来源级别、红线 |
| `index.json` | 51 篇清单（name / kind / site / path / url / token / chars / captured）+ 110 个附件链接（原素材文件名与飞书链接，如《简介.docx》《设备清单》） |
| `rosters.json` | 从文档派生的结构化名单（`sites` / `doctors` / `depts` / `equipment`），`check.py`、`build.py` 读它 |

## 怎么查

```bash
python scripts/feishu_kb_find.py "沙翔垠"                 # 搜人 / 科室 / 设备 / 关键词
python scripts/feishu_kb_find.py "白内障" --kind dept
python scripts/feishu_kb_find.py "LenSx" --site 广州 --full
python scripts/feishu_kb_find.py --list                   # 列全部 51 篇
```

也可以直接 `Read`：`data/feishu-kb/docs/02科室介绍-广州/02-广州-白内障科.md`。

每篇 md 开头 7 行 front-matter：`name / kind / site / path / url / token / captured`。
`site` 是 `广州`（对外＝广州普瑞眼科医院）或 `番禺`（对外＝广州番禺普瑞眼科医院）。

## 硬规则（来自索引文档与医院介绍，写稿照用）

- 每条事实带来源级别：**A** 院方原件、**B** 院内知识库页、**C** 公开媒体报道；标 **待补 / 待核** 的一律不得写进对外稿。
- 两院独立执业，不写「总院」「分院」「院区」；越秀＝广州普瑞眼科医院，番禺＝广州番禺普瑞眼科医院。
- 不编造数据、病例、门诊场景、患者评价；不写竞品机构（爱尔、希玛、康视、晰界等）；不承诺疗效、不用「最/第一/唯一/100%」。
- 价格、医保报销比例、晶体型号价格：文档里明确写「未由院方书面确认前不写」，价格表本身也不抓。

## 刷新

```bash
node scripts/feishu_kb_sync.js        # 抓飞书 → data/feishu-kb/_raw（本机 Chrome + Node 22+）
python scripts/feishu_kb_build.py     # → docs/*.md + index.json
python scripts/feishu_kb_rosters.py   # → rosters.json
```

- `feishu_kb_sync.js` 用无头 Chrome 打开公开链接逐篇滚动抽取，不登录、不写飞书；`价格表` 目录按 token 跳过。
- 抓完可删 `_raw/`（仓库不留原始 JSON；重抓会重建）。
- 只新增/修改少量文档时，重抓全程约 10—20 分钟；也可以只手工编辑 `docs/` 下对应 md 再跑 `feishu_kb_rosters.py`（但下次重抓会覆盖）。
- 飞书文档里的 `document` 链接保存在 `index.json` 的 `url` 字段，写稿想核对原文可点开。
