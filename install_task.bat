@echo off
chcp 65001 >nul
for /f "delims=" %%I in ('where python.exe 2^>nul') do (
    set "PYTHON=%%I"
    goto :python_found
)
echo 未找到 python.exe，请先安装 Python 并加入 PATH。
pause
exit /b 1
:python_found
set "SCRIPT=%~dp0ai_daily_report.py"
echo 正在注册「AI Morning Report」每日定时任务（每天 08:00 自动生成晨报）...
schtasks /Create /F /TN "AI Morning Report" /SC DAILY /ST 08:00 /TR "\"%PYTHON%\" \"%SCRIPT%\""
echo.
echo 如需卸载定时任务，运行: schtasks /Delete /F /TN "AI Morning Report"
pause
