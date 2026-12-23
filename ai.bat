@echo off
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0ai.py" %*
) else (
    python "%~dp0ai.py" %*
)
