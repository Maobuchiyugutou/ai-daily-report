# AI 晨报

自动聚合多个公开 RSS 来源，筛选 AI 与具身智能相关新闻，完成去重、分类和重磅评分，生成可直接在浏览器中阅读的 HTML 晨报。

项目由 **GitHub Actions 每天云端自动运行**，无需自己的电脑保持开机，并通过 **GitHub Pages** 发布最新日报。

## 在线阅读

- **[查看最新 AI 晨报](https://maobuchiyugutou.github.io/ai-daily-report/)**
- [固定 latest.html 地址](https://maobuchiyugutou.github.io/ai-daily-report/latest.html)

在其他电脑或手机上直接打开以上网址即可，不需要安装 Python 或下载仓库。

更新时间：**每天北京时间 08:00 左右**。GitHub 的定时任务可能略有延迟。

## 主要功能

- 聚合量子位、IT之家、cnBeta、爱范儿、Google 新闻、TechCrunch、The Verge 等公开 RSS 来源
- 筛选 AI、大模型和具身智能相关新闻
- 跨来源去重，并统计同一事件的相关报道热度
- 按具身智能、融资与并购、产品与发布、模型与研究、政策与监管等主题分类
- 根据行业影响力、事件分量和跨源热度生成重磅指数
- 输出无需额外资源文件的独立 HTML 页面

## 云端自动生成

自动化配置位于 [.github/workflows/daily-report.yml](.github/workflows/daily-report.yml)，每天依次执行：

1. 在 GitHub 云端配置 Python 环境。
2. 运行 `ai_daily_report.py` 抓取并生成日报。
3. 将更新后的日报提交到 `main` 分支。
4. 将 `reports` 目录发布到 GitHub Pages。

如需立即更新，可打开仓库的 [Actions 页面](https://github.com/Maobuchiyugutou/ai-daily-report/actions)，选择 **Generate and publish AI daily report**，然后点击 **Run workflow**。

## 本地运行（可选）

只需要 Python 3，脚本不依赖第三方 Python 包，也不需要 API Key。

```powershell
git clone https://github.com/Maobuchiyugutou/ai-daily-report.git
cd ai-daily-report
python ai_daily_report.py
```

生成结果保存在 `reports` 目录：

- `latest.html`：最新日报的固定入口
- `AI晨报_YYYY-MM-DD.html`：按日期保存的历史日报
- `index.html`：GitHub Pages 根地址入口，自动跳转到最新日报

常用参数：

```powershell
# 抓取最近 3 天的新闻
python ai_daily_report.py --days 3

# 强制重新生成当天日报
python ai_daily_report.py --force

# 生成后在 Windows 默认浏览器中打开
python ai_daily_report.py --open
```

Windows 下也可以双击 `run_on_startup.bat` 手动生成并打开日报；`install_task.bat` 可注册本机定时任务。使用云端自动生成时，不需要再配置本机定时任务。

## 内容与许可

新闻标题、摘要和链接来自各网站公开提供的 RSS，相关内容权利归原媒体或作者所有。本项目用于信息聚合，页面提供原文链接。

项目代码采用 [MIT License](LICENSE)。
