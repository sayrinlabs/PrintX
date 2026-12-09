@echo off
chcp 65001 >nul
setlocal
title Sayrin PrintX - internetsiz kurulum
set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\Programs\Sayrin PrintX"
echo.
echo  === Sayrin PrintX kurulumu (internet gerekmez) ===
echo  Hedef: %DEST%
echo.
tasklist /fi "imagename eq pythonw.exe" /v 2>nul | find /i "PrintX" >nul && (
  echo  PrintX acik gorunuyor. Lutfen kapatip bir tusa basin.
  pause >nul
)
echo  [1/3] Dosyalar kopyalaniyor...
robocopy "%SRC%." "%DEST%" /MIR /NFL /NDL /NJH /NJS /NP /XF Kur.cmd >nul
if errorlevel 8 goto :hata
echo  [2/3] Kisayollar olusturuluyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$w=New-Object -ComObject WScript.Shell; foreach($p in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))){ $s=$w.CreateShortcut((Join-Path $p 'Sayrin PrintX.lnk')); $s.TargetPath='%DEST%\python\pythonw.exe'; $s.Arguments='-s ""%DEST%\PrintX.pyw""'; $s.WorkingDirectory='%DEST%'; $s.IconLocation='%DEST%\app\printx\assets\icon.ico'; $s.Save() }"
echo  [3/3] .printx dosyalari baglaniyor...
reg add "HKCU\Software\Classes\.printx" /ve /d "SayrinPrintX.Label" /f >nul
reg add "HKCU\Software\Classes\SayrinPrintX.Label" /ve /d "Sayrin PrintX label" /f >nul
reg add "HKCU\Software\Classes\SayrinPrintX.Label\DefaultIcon" /ve /d "%DEST%\app\printx\assets\icon.ico" /f >nul
reg add "HKCU\Software\Classes\SayrinPrintX.Label\shell\open\command" /ve /d "\"%DEST%\python\pythonw.exe\" -s \"%DEST%\PrintX.pyw\" \"%%1\"" /f >nul
echo.
echo  Kurulum tamam. Masaustundeki "Sayrin PrintX" simgesiyle ac.
echo  Kaldirmak icin: %DEST%\Kaldir.cmd
echo.
choice /m "  Simdi acilsin mi"
if errorlevel 2 exit /b 0
start "" "%DEST%\python\pythonw.exe" -s "%DEST%\PrintX.pyw"
exit /b 0
:hata
echo  Kopyalama hatasi. Yukaridaki yaziyi bana gonder.
pause
exit /b 1
