@echo off
cd /d "%~dp0"
set PYTHONPATH=src
echo Starting Shopee Affiliate AI Studio at http://localhost:3100 ...
python -m shopee_studio serve --host 127.0.0.1 --port 3100
pause
