@echo off
chcp 65001 >nul
title Sayrin PrintX - kaldir
set "DEST=%LOCALAPPDATA%\Programs\Sayrin PrintX"
choice /m "Sayrin PrintX kaldirilsin mi (ayarlar ve etiket dosyalarin silinmez)"
if errorlevel 2 exit /b 0
del "%USERPROFILE%\Desktop\Sayrin PrintX.lnk" 2>nul
powershell -NoProfile -Command "Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Sayrin PrintX.lnk'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'Sayrin PrintX.lnk') -ErrorAction SilentlyContinue; Remove-Printer -Name 'Sayrin PrintX' -ErrorAction SilentlyContinue"
reg delete "HKCU\Software\Classes\SayrinPrintX.Label" /f >nul 2>nul
reg delete "HKCU\Software\Classes\.printx" /f >nul 2>nul
echo Kaldirildi.
rem the folder deletes itself after this window closes
start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q "%DEST%""
exit /b 0
