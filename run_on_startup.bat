@echo off
chcp 65001 >nul
rem 手动生成并打开今日 AI 晨报（定时任务已自动执行，此脚本仅供手动双击使用）
for /f "delims=" %%I in ('where pythonw.exe 2^>nul') do (
    "%%I" "%~dp0ai_daily_report.py" --open
    exit /b 0
)
echo 未找到 pythonw.exe，请先安装 Python 并加入 PATH。
pause
