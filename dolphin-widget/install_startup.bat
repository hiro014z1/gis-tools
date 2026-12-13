@echo off
rem Register the Muse dolphin widget to start at Windows sign-in.
rem Put this file in the same folder as muse_widget.pyw and double-click it.
rem The shortcut launches pythonw.exe directly (not a .bat), so Windows
rem does not show the "open this file?" security warning at sign-in.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath '%~dp0' -File | Unblock-File -ErrorAction SilentlyContinue; $s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine($env:APPDATA,'Microsoft\Windows\Start Menu\Programs\Startup','Muse Dolphin.lnk')); $s.TargetPath='D:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\pythonw.exe'; $s.Arguments='\"%~dp0muse_widget.pyw\"'; $s.WorkingDirectory='%~dp0'; $s.Save(); Write-Host 'Muse dolphin registered for startup.'"
pause
