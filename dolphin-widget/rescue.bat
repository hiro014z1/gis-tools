@echo off
rem Restore the widget from backup\last-good and start it.
cd /d "%~dp0"
xcopy /E /Y /Q "backup\last-good\*" "." >nul
start "" "D:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\pythonw.exe" "%~dp0muse_widget.pyw"
