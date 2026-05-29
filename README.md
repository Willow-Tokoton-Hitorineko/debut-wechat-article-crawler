<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Zen+Maru+Gothic&weight=500&size=20&duration=2600&pause=800&color=F97316&center=true&vCenter=true&width=640&lines=%E5%A4%84%E5%A5%B3%E4%BD%9C%C2%B7%E5%BE%AE%E4%BF%A1%E5%85%AC%E4%BC%97%E5%8F%B7%E7%88%AC%E8%99%AB;%E5%BC%95%E5%AF%BC%E5%9F%BA%E9%87%91%E6%94%BF%E7%AD%96%C2%B7%E7%A0%94%E7%A9%B6%E7%94%A8;%E7%8C%AB%E7%AA%9D%E7%AC%AC%E4%B8%80%E5%A5%97%E8%83%BD%E8%B7%91%E7%9A%84%E9%AD%94%E6%B3%95" alt="顶部轮播" />

<br/>

<h1>debut-wechat-article-crawler</h1>

<b>处女作 · 微信公众号爬虫</b>（Playwright）+ 引导基金政策数据处理

<br/>

<img src="https://img.shields.io/badge/处女作-第一套能跑的魔法-F97316?style=flat-square&labelColor=DC2626" alt="处女作" />
<img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
<img src="https://img.shields.io/badge/Playwright-2EAD33?style=flat-square&logo=playwright&logoColor=white" alt="Playwright" />
<img src="https://img.shields.io/badge/License-MIT-181717?style=flat-square" alt="MIT" />

<br/><br/>

<a href="https://github.com/Willow-Tokoton-Hitorineko/Willow-Tokoton-Hitorineko">← 戆北在coding の猫窝</a>

</div>

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 🐾 これは何 · 项目背景

<table width="100%">
<tr>
<td width="68%" valign="top">

服务于硕士第一个课题，**独立跑通的第一套代码**（当然有导师指导にゃ）。

2025 年上半年和豆包的恨海晴天，到后来在 Cursor 里磕磕绊绊改到九月结束水+面【永动】。公开版只有代码和一份 JSON 样例——**爬下来的正文当然不在仓库里**。

<sub>🔧 vibe coding 产物 · 微信页面常改 · 不保证现在还能一键跑通</sub>

</td>
<td width="32%" valign="top" align="center">

<br/>

<pre>
 /\_/\  
( ´･ω･)
| 初修 |
 \___/ 
</pre>

<p>
<img src="https://img.shields.io/badge/状態-公開済み-F97316?style=flat-square" alt="已开源" /><br/>
<img src="https://img.shields.io/badge/分野-政策データ-60A5FA?style=flat-square" alt="政策数据" />
</p>

<p><sub>猫箱 +1 · 练爪から卒業？</sub></p>

</td>
</tr>
</table>

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 🐟 できること · 能干什么

| | |
|:--|:--|
| **抓取** | 批量抓微信公众号文章 → JSON，可选写 MySQL |
| **统计** | 本地 JSON 做描述性统计 |
| **实证** | 引导基金数据清洗、分区标准化、实证分析、出图 |
| **可选** | 硅基流动 API 做正文结构化 |

<p align="center"><sub>剑術じゃない · これは蟒語術の初陣</sub></p>

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 📁 目录

```
crawler/        主爬虫、去重、URL 补录
analysis/       统计与实证脚本
visualization/  论文用图表
database/       库表检查、JSON 字段修复
config/         读 .env
samples/        JSON 样例 → sample_article.json
docs/           模块说明 → usage-guide.md
```

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## ⚙️ 环境 · 安装

**环境：** Python 3.10+（开发时用过 3.7，已 EOL）· MySQL 可选 · 不配库也能跑纯本地 JSON

```bash
git clone https://github.com/Willow-Tokoton-Hitorineko/debut-wechat-article-crawler.git
cd debut-wechat-article-crawler
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env
```

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## ▶️ 怎么跑

仓库根目录：

```bash
# 爬虫统计（需 .env + Playwright）
python crawler/combined_crawler.py --stats

# 样例 JSON 跑描述性统计
python analysis/descriptive_stats.py --input samples

# 完整实证（需数据库和数据）
python analysis/academic_empirical_analysis.py
```

正式抓取前：自建 `shanghui_list/`，放入公众号 URL 的 CSV → [samples/shanghui_list_README.md](samples/shanghui_list_README.md)  
更多入口 → [docs/usage-guide.md](docs/usage-guide.md)

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 📄 JSON 样例

[samples/sample_article.json](samples/sample_article.json)：

```json
{
  "url": "https://mp.weixin.qq.com/s/example",
  "title": "示例政策文章标题",
  "content": "正文……",
  "publish_time": "2021-07-08 09:52:00",
  "gongzhonghao": "示例公众号",
  "crawl_time": "2025-08-09 03:15:28",
  "dedup_applied": true
}
```

实跑时还会有 `original_content`、`save_dir` 等字段；公开仓不带真实长正文。

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 💩 踏む前に · 屎山预警

<div align="center">

<img src="https://img.shields.io/badge/Fork_跑通率-约_50%25-DC2626?style=flat-square&labelColor=7F1D1D" alt="跑通率约50%" />
<img src="https://img.shields.io/badge/主爬虫-4600行+-F97316?style=flat-square&labelColor=DC2626" alt="主爬虫4600行+" />
<img src="https://img.shields.io/badge/全仓_Python-1.5万行+-181717?style=flat-square&labelColor=374151" alt="全仓1.5万行" />
<img src="https://img.shields.io/badge/地形-屎山-8B4513?style=flat-square&labelColor=5C4033" alt="屎山" />

</div>

<table width="100%">
<tr>
<td width="68%" valign="top">

**Fork 之后能跑通多少？拍脑袋：≈ 50%。**

| 想跑的部分 | 粗估 | 卡在哪 |
|:--|:--:|:--|
| `descriptive_stats.py --input samples` | ~70% | 有样例 JSON，门槛最低 |
| 爬虫 `--stats` / 小规模试抓 | ~40% | `.env`、Playwright、微信页面常变 |
| 实证流水线 + MySQL + 自备数据 | ~25% | 库表数据都要自己齐 |
| 作者本人隔几个月复跑 | ??? | 作者也忘了当时怎么通的 |

**「狮山喵」**：`combined_crawler.py` **4600+ 行**，全仓 Python **1.5 万行+**，处女作五个月（没这么长） vibe coding 一层层叠上去的——**能跑 ≠ 好读 ≠ 好改**。

<sub>当考古现场逛就好 · 开箱即用别指望</sub>

</td>
<td width="32%" valign="top" align="center">

<br/>

<pre>
  💩
 /\_/\  
( ×_×)
|屎山|
 /   \
</pre>

<pre>
跑通 ██████████░░░░░░░░░░ 50%
可读 ████░░░░░░░░░░░░░░░░ 20%
优雅 ░░░░░░░░░░░░░░░░░░░░  5%
</pre>

<p><sub>🐱 跑起来就算赢</sub></p>

</td>
</tr>
</table>

<p align="center">🐾 ─────────── 🐱 ─────────── 🐾</p>

## 📜 注意 · 说明

<div align="center">

| | |
|:--|:--|
| **合规** | 仅供个人学习、课题研究；遵守微信平台规则和相关法律 |
| **参考** | 曾参考 [we-mp-rss](https://github.com/rachelos/we-mp-rss)，本仓未打包 → [NOTICE](NOTICE) |
| **许可** | MIT → [LICENSE](LICENSE) |

</div>

<p align="center"><sub>🐱 有问题来猫窝串门 · <a href="https://github.com/Willow-Tokoton-Hitorineko/Willow-Tokoton-Hitorineko">Willow-Tokoton-Hitorineko</a></sub></p>
