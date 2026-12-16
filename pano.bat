@echo off
rem Posta asistani panosunu acar (yerel sunucu + tarayici)
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
title Posta asistani panosu
python tools\pano_sunucu.py --ac
