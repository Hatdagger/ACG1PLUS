@echo off
rem ACG1PLUS co-op missions prototype: two game windows on this PC joined by the emulated cable
rem (docs/coop.md). Put this file next to ACG1PLUS.exe and double-click it.
rem Window "Player 1" is the first controller (and the keyboard), window "Player 2" the second controller.
rem Both start straight in mission 0 (Eliminate Fugitive); player 2 joins a few seconds in.
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%RecompData\windows\ACG1PLUS_Game.exe" (
    echo The game is not built yet. Build it first, then keep this file next to ACG1PLUS.exe.
    pause
    exit /b 1
)
if not exist "%ROOT%Memory Card\coop-p2" mkdir "%ROOT%Memory Card\coop-p2"
cd /d "%ROOT%RecompData\windows"
set ACG1PLUS_COOP=1
set ACG1PLUS_START=mission
if "%ACG1PLUS_START_MISSION%"=="" set ACG1PLUS_START_MISSION=0
start "Player 1" ACG1PLUS_Game.exe --memcard-dir "%ROOT%Memory Card" --net-slot 0 --net-input-player 0 --net-bind 127.0.0.1:7777 --net-peer 127.0.0.1:7778
timeout /t 2 /nobreak >nul
start "Player 2" ACG1PLUS_Game.exe --memcard-dir "%ROOT%Memory Card\coop-p2" --net-slot 1 --net-input-player 1 --net-bind 127.0.0.1:7778 --net-peer 127.0.0.1:7777
endlocal
