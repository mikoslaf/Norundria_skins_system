@echo off
rem Uruchamia Norundria Skins. Tekst bez polskich liter, bo cmd bywa z nimi zawodny.
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
title Norundria Skins

where uv >nul 2>nul && goto :uv_ok
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul && goto :uv_ok

echo.
echo  Przy pierwszym uruchomieniu trzeba pobrac darmowy program "uv",
echo  ktory sam zainstaluje Pythona i potrzebne skladniki.
echo.
set "ZGODA="
set /p "ZGODA=Pobrac i zainstalowac? [T/n] "
if /i "%ZGODA%"=="n" goto :brak_zgody
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
where uv >nul 2>nul || goto :blad_uv

:uv_ok
if exist ".env" goto :uruchom
copy /y ".env.example" ".env" >nul
echo.
echo  Otwieram ustawienia w Notatniku. Wpisz swoj klucz i zapisz plik (Ctrl+S).
start "" notepad ".env"
echo  Gdy plik bedzie zapisany, wroc tutaj i nacisnij dowolny klawisz.
pause >nul

:uruchom
uv run --frozen --no-dev python -m norundria_skins %*
if errorlevel 1 goto :blad
exit /b 0

:brak_zgody
echo  Bez "uv" program nie moze sie uruchomic.
pause
exit /b 1

:blad_uv
echo  Nie udalo sie zainstalowac "uv". Sprawdz internet i sprobuj ponownie.
pause
exit /b 1

:blad
echo.
echo  Program zakonczyl sie bledem. Opis powyzej.
pause
exit /b 1
