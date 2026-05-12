@echo off
setlocal enableextensions enabledelayedexpansion

rem === CONFIG ===
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "VENV_PY=%ROOT%\.venv\Scripts\python.exe"
set "LOGDIR=%ROOT%\runtime\logs"

rem === PREP ===
if not exist "%LOGDIR%" mkdir "%LOGDIR%"

for /f "tokens=1-5 delims=/:. " %%a in ("%date% %time%") do (
  set "TS=%%c-%%b-%%a_%%d-%%e"
)
set "TS=!TS:,=-!"
set "LOGFILE=%LOGDIR%\antt_%TS%.log"

rem === EXECUCAO ===
echo [INFO] Iniciando antt_monitor em %date% %time% > "%LOGFILE%"
cd /d "%ROOT%" || (
  echo [FATAL] Nao consegui entrar em %ROOT% >> "%LOGFILE%"
  exit /b 10
)

if exist "%VENV_PY%" (
  set "PY=%VENV_PY%"
) else (
  where python >nul 2>&1
  if errorlevel 1 (
    echo [FATAL] Python nao encontrado. Crie a .venv ou instale o Python. >> "%LOGFILE%"
    exit /b 11
  )
  set "PY=python"
  echo [WARN] .venv nao encontrada. Usando Python do sistema. >> "%LOGFILE%"
)

echo [INFO] Python em uso: %PY% >> "%LOGFILE%"
"%PY%" -m antt_monitor >> "%LOGFILE%" 2>&1
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo [ERRO] Retorno %RC% >> "%LOGFILE%"
  exit /b %RC%
)

echo [OK] Concluido com sucesso >> "%LOGFILE%"
exit /b 0
