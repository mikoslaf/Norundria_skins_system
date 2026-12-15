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
if not exist ".env" echo  Przygotowuje program (za pierwszym razem trwa to 1-3 minuty)...
:uruchom
rem Program moze sie zaktualizowac i podmienic ten plik, kiedy dziala. Dlatego wszystko, co jest po nim,
rem stoi w tej samej linii, a dalej cmd szuka juz tylko etykiety. Etykiety :uruchom i :po_programie
rem musza zostac w kazdej nowej wersji tego pliku.
uv run --frozen --no-dev python -m norundria_skins --petla %* && exit /b 0 || goto :po_programie

:brak_zgody
echo  Bez "uv" program nie moze sie uruchomic.
pause
exit /b 1

:blad_uv
echo  Nie udalo sie zainstalowac "uv". Sprawdz internet i sprobuj ponownie.
pause
exit /b 1

:po_programie
rem Kod 75: program sie zaktualizowal i uruchamia sie od nowa w tym samym oknie.
if errorlevel 76 goto :blad
if errorlevel 75 goto :uruchom
if errorlevel 1 goto :blad
exit /b 0

:blad
echo.
echo  Program zakonczyl sie bledem. Opis powyzej.
pause
exit /b 1
