# 使用说明

仓库：[debut-wechat-article-crawler](https://github.com/Willow-Tokoton-Hitorineko/debut-wechat-article-crawler)

政府引导基金相关公众号数据爬取与分析；公开版不含真实正文。

## 目录是干什么的

| 目录 | 内容 |
|------|------|
| `crawler/` | 微信爬虫、去重、补录 crawled_urls |
| `analysis/` | 描述性统计、实证分析、地区标准化 |
| `visualization/` | 画图 |
| `database/` | 查表结构、修 JSON 字段 |
| `config/` | 从 `.env` 读配置 |

## 建议顺序

1. 复制 `.env.example` 为 `.env` 并填写
2. 自建 `shanghui_list/`，放入公众号 URL 的 CSV（格式见 `samples/shanghui_list_README.md`）
3. `python crawler/combined_crawler.py` 抓取
4. `python analysis/descriptive_stats.py --input <你的json目录>`
5. 需要出图时跑 `visualization/improved_visualization.py`

## 常用入口

| 文件 | 用途 |
|------|------|
| `crawler/combined_crawler.py` | 主爬虫 |
| `analysis/descriptive_stats.py` | 本地 JSON 统计 |
| `analysis/academic_empirical_analysis.py` | 综合实证（要数据库） |
| `analysis/govfund_data_processor.py` | 引导基金数据预处理 |

旧文档里的 `master_analysis.py` 等文件名已合并进 `academic_empirical_analysis.py`。完整爬取数据留在本地，别往 GitHub 推。
