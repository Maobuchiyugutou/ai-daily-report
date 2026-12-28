<div align="center">

# AI 晨报

**每天 08:17，把全球 AI 重要进展整理成一份简洁日报。**

中文优先 · 大事优先 · 云端自动更新 · 独立 HTML 页面

[在线阅读](https://maobuchiyugutou.github.io/ai-daily-report/) ·
[历史日报](https://github.com/Maobuchiyugutou/ai-daily-report/tree/main/reports) ·
[运行状态](https://github.com/Maobuchiyugutou/ai-daily-report/actions)

[![Daily Report](https://github.com/Maobuchiyugutou/ai-daily-report/actions/workflows/daily-report.yml/badge.svg)](https://github.com/Maobuchiyugutou/ai-daily-report/actions/workflows/daily-report.yml)
[![Python](https://img.shields.io/badge/Python-3.x-1d1d1f?logo=python&logoColor=white)](#本地运行)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-在线阅读-0066cc?logo=github&logoColor=white)](https://maobuchiyugutou.github.io/ai-daily-report/)
[![License](https://img.shields.io/badge/License-MIT-6e6e73)](LICENSE)

<img src="assets/preview.png" alt="AI 晨报液态玻璃界面预览" width="100%">

</div>

> 无需安装或登录，打开网页即可阅读。GitHub Actions 每天在云端自动生成并发布，个人电脑关机也不会影响更新。

## 核心能力

| 大事优先 | 中文优先 | 自动去重 |
| --- | --- | --- |
| 综合来源权威性、事件分量、跨源热度和时效性评分，减少普通更新与促销内容。 | 中文报道优先；英文每天最多保留 6 条高分、多源或官方重大事件。 | 合并同一事件与同一具体型号的中英文报道，避免相似新闻反复出现。 |

## 内容板块

| 板块 | 关注内容 |
| --- | --- |
| 模型与前沿 | 新模型、开源权重、研究突破、关键基准 |
| AI 产品与智能体 | Agent、AI 应用、重要平台功能 |
| 算力与芯片 | AI 芯片、数据中心、云服务、出口管制 |
| 公司与资本 | 融资、IPO、收购、财报、战略与重要人事 |
| 政策与安全 | 监管、版权、隐私、安全事件、重大诉讼 |
| AI 行业与落地 | 有代表性的行业应用、生态合作与产业部署 |

默认只收录最近 **24 小时**且达到质量线的新闻，每天最多甄选 **24 条**；质量不足时宁可减少条数，也不强行凑数。每个来源最多入选 **3 条**，避免单一媒体占据页面。

<details>
<summary><strong>查看主要新闻来源</strong></summary>

- **官方一手**：OpenAI、Google DeepMind
- **中文媒体**：量子位、新智元、雷峰网、IT之家、cnBeta、爱范儿、InfoQ、开源中国、钛媒体、Google 新闻
- **海外媒体**：TechCrunch、The Verge、MIT Technology Review、Ars Technica、The Decoder、MarkTechPost、Wired

所有来源均通过公开 RSS 获取，无需 API Key。实际每日入选来源会随新闻质量和更新时间变化。

</details>

## 云端自动生成

自动化配置位于 [.github/workflows/daily-report.yml](.github/workflows/daily-report.yml)：

1. 每天北京时间 **08:17** 配置 Python 并抓取新闻。
2. 生成最新日报，并将更新提交到 `main` 分支。
3. 将 `reports` 目录发布到 GitHub Pages。

GitHub 定时任务可能略有延迟。如需立即更新，可进入 [Actions 页面](https://github.com/Maobuchiyugutou/ai-daily-report/actions)，选择 **Generate and publish AI daily report → Run workflow**。

## 本地运行

只需要 Python 3，不依赖第三方 Python 包。

```powershell
git clone https://github.com/Maobuchiyugutou/ai-daily-report.git
cd ai-daily-report
python ai_daily_report.py --open
```

Windows 下也可以双击 `run_on_startup.bat`，手动生成并打开日报。使用云端自动化时，无需配置本机定时任务。

### 常用参数

| 命令 | 用途 |
| --- | --- |
| `python ai_daily_report.py` | 生成当天日报；已存在则跳过 |
| `python ai_daily_report.py --force` | 强制重新生成当天日报 |
| `python ai_daily_report.py --days 3` | 抓取最近 3 天的新闻 |
| `python ai_daily_report.py --open` | 新生成后在 Windows 默认浏览器中打开 |

## 项目结构

```text
ai-daily-report/
├─ ai_daily_report.py             # 抓取、清洗、评分、去重与 HTML 生成
├─ .github/workflows/             # 每日云端运行与 Pages 发布
├─ assets/preview.png             # README 页面预览
├─ reports/
│  ├─ index.html                  # Pages 根地址入口
│  ├─ latest.html                 # 最新日报固定地址
│  └─ AI晨报_YYYY-MM-DD.html      # 按日期归档的历史日报
└─ run_on_startup.bat             # Windows 手动运行入口
```

## 内容与许可

新闻标题、摘要和链接来自各网站公开提供的 RSS，相关内容权利归原媒体或作者所有。本项目用于信息聚合，页面提供原文链接。

项目代码采用 [MIT License](LICENSE)。
