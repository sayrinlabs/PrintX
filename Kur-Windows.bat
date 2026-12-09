@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Sayrin PrintX kurulum

echo.
echo  === Sayrin PrintX kurulumu ===
echo.

set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY (
  echo  Python bulunamadi.
  echo  Acilan sayfadan Python 3.12 kur ve kurulumda "Add python.exe to PATH" kutusunu isaretle.
  echo  Sonra bu dosyaya tekrar cift tikla.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo  [1/3] Ortam hazirlaniyor...
  %PY% -m venv .venv || goto :hata
)
echo  [2/3] Gerekli paketler kuruluyor (ilk seferde birkac dakika surebilir)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :hata

echo  [3/3] Masaustu kisayolu olusturuluyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Sayrin PrintX.lnk'); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='-m printx'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0printx\assets\icon.ico'; $s.Save()"

echo.
echo  Kurulum tamam! Masaustundeki "Sayrin PrintX" simgesine cift tikla.
echo.
choice /m "  Simdi acilsin mi"
if errorlevel 2 exit /b 0
start "" ".venv\Scripts\pythonw.exe" -m printx
exit /b 0

:hata
echo.
echo  Kurulum sirasinda hata olustu. Yukaridaki yaziyi bana gonder.
pause
exit /b 1
