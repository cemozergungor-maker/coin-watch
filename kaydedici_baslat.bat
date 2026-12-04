@echo off
rem BTC veri kaydedicisi: koparsa 30 sn sonra yeniden baslatir. Pencereyi kapatmak kaydi durdurur.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
:dongu
python btc_recorder.py
echo Kaydedici durdu, 30 sn sonra yeniden baslatiliyor...
timeout /t 30 /nobreak >nul
goto dongu
