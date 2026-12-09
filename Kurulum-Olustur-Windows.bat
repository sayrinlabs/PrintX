@echo off
chcp 65001 >nul
cd /d "%~dp0"
title PrintX kurulum dosyasi olusturuluyor
if not exist ".venv\Scripts\python.exe" (
  echo Once Kur-Windows.bat dosyasini calistir.
  pause
  exit /b 1
)
echo [1/3] PyInstaller kuruluyor...
".venv\Scripts\python.exe" -m pip install pyinstaller >nul || goto :hata
echo [2/3] PrintX.exe olusturuluyor (birkac dakika surer)...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm printx.spec || goto :hata
for /f %%v in ('".venv\Scripts\python.exe" tools\version.py') do set VER=%%v

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo.
  echo Kurulum dosyasi icin Inno Setup gerekli. Simdi kuruluyor...
  winget install -e --id JRSoftware.InnoSetup --accept-source-agreements --accept-package-agreements
)
if not exist "%ISCC%" (
  echo Inno Setup bulunamadi. https://jrsoftware.org/isdl.php adresinden kurup bu dosyayi tekrar calistir.
  echo Kurulumsuz surum hazir: dist\PrintX\PrintX.exe
  pause
  exit /b 1
)
echo [3/3] Kurulum dosyasi olusturuluyor...
"%ISCC%" /Q "/DAppVersion=%VER%" installer\windows\PrintX.iss || goto :hata
".venv\Scripts\python.exe" tools\package_release.py Windows >nul
echo.
echo Hazir:  dist\release\PrintX-Setup-%VER%.exe   (ayrica tasinabilir zip ve SHA256SUMS)
explorer dist\release
pause
exit /b 0
:hata
echo Hata olustu. Yukaridaki yaziyi bana gonder.
pause
exit /b 1
