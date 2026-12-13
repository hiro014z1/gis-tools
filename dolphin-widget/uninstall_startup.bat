@echo off
rem Remove the Muse dolphin widget from Windows startup.
powershell -NoProfile -Command "Remove-Item ([IO.Path]::Combine($env:APPDATA,'Microsoft\Windows\Start Menu\Programs\Startup','Muse Dolphin.lnk')) -ErrorAction SilentlyContinue; Write-Host 'Muse dolphin removed from startup.'"
pause
