@echo off
setlocal EnableExtensions
title StockWise - One Click Start
cd /d "%~dp0"

echo ==================================================
echo   StockWise - Shop ^& Inventory Management System
echo ==================================================
echo.
echo This launcher builds React and starts one FastAPI server.
echo Before continuing, make sure MySQL is running in XAMPP.
echo.

REM Use the system-installed Node.js/npm. Do not prepend the incomplete
REM project-local tools\node folder: it can shadow a working npm installation.
set "PY=%~dp0backend\.venv\Scripts\python.exe"
set "ENVFILE=%~dp0backend\.env"
set "APP_PORT=8001"

REM 1. Check Python and create the virtual environment on first run.
REM    A .venv copied from another computer points at that computer's Python and
REM    cannot run here, so detect that and rebuild it.
if not exist "%PY%" goto venv_create
"%PY%" -c "import sys" >nul 2>nul
if not errorlevel 1 goto venv_ready
echo [1/5] The existing Python environment does not work on this computer. Rebuilding it...
rmdir /s /q "%~dp0backend\.venv"

:venv_create
set "PYCMD="
where py >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3"
if defined PYCMD goto venv_make
where python >nul 2>nul
if errorlevel 1 goto no_python
set "PYCMD=python"

:venv_make
echo [1/5] Creating Python virtual environment...
%PYCMD% -m venv "%~dp0backend\.venv"
if errorlevel 1 goto setup_error

:venv_ready
if exist "%~dp0backend\.venv\.deps-ready" goto deps_ready
echo [1/5] Installing backend Python packages (first run)...
"%PY%" -m pip install --disable-pip-version-check -r "%~dp0backend\requirements.txt"
if errorlevel 1 goto setup_error
type nul > "%~dp0backend\.venv\.deps-ready"
:deps_ready

REM 2. Create .env from the example, then let the user edit it.
if not exist "%ENVFILE%" goto env_create
for %%A in ("%ENVFILE%") do if %%~zA==0 goto env_create
goto env_ready
:env_create
echo [2/5] Creating backend\.env from backend\.env.example...
copy /y "%~dp0backend\.env.example" "%ENVFILE%" >nul
echo.
echo backend\.env has been created with XAMPP defaults:
echo DB_USER=root, DB_PASSWORD is blank, DB_PORT=3307.
echo If your XAMPP MySQL uses another port, edit DB_PORT now.
echo Then double-click start.cmd again.
echo.
start "" notepad "%ENVFILE%"
pause
exit /b 1
:env_ready
echo [2/5] Backend configuration found.

REM 3. Check Node/npm and install frontend packages once.
where node.exe >nul 2>nul
if errorlevel 1 goto no_node
where npm.cmd >nul 2>nul
if errorlevel 1 goto no_node
echo Using system Node.js and npm:
node --version
call npm.cmd --version
if errorlevel 1 goto no_node
if exist "%~dp0frontend\node_modules\.bin\vite.cmd" goto frontend_deps_ready
echo [3/5] Installing React frontend packages (first run)...
pushd "%~dp0frontend"
call npm.cmd install
if errorlevel 1 goto npm_error
popd
:frontend_deps_ready
echo [3/5] Building React frontend...
pushd "%~dp0frontend"
call npm.cmd run build
if errorlevel 1 goto npm_error
popd

REM 4. Create tables and add demo records if the products table is empty.
echo [4/5] Checking database and preparing demo data...
pushd "%~dp0backend"
"%PY%" -m app.database.seed
if errorlevel 1 goto database_error
popd

REM 5. Start one FastAPI server; it serves both /api and the React build.
echo [5/5] Starting StockWise...
where curl >nul 2>nul
if not errorlevel 1 (
  curl -fsS --max-time 2 "http://127.0.0.1:%APP_PORT%/api/health" >nul 2>nul
  if not errorlevel 1 goto already_running
)

start "StockWise Server" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port %APP_PORT%"

if errorlevel 1 goto server_start_error
where curl >nul 2>nul
if errorlevel 1 goto open_without_check
set "TRIES=0"
:wait_server
curl -fsS --max-time 2 "http://127.0.0.1:%APP_PORT%/api/health" >nul 2>nul
if not errorlevel 1 goto server_ready
set /a TRIES+=1
if %TRIES% GEQ 45 goto server_timeout
timeout /t 1 /nobreak >nul
goto wait_server

:server_ready
echo.
echo StockWise is ready!
start "" "http://127.0.0.1:%APP_PORT%/"
goto success

:already_running
echo StockWise is already responding on port %APP_PORT%. Opening it...
start "" "http://127.0.0.1:%APP_PORT%/"
goto success

:open_without_check
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:%APP_PORT%/"
goto success

:success
echo.
echo --------------------------------------------------
echo App       : http://127.0.0.1:%APP_PORT%/
echo API docs  : http://127.0.0.1:%APP_PORT%/docs
echo API health: http://127.0.0.1:%APP_PORT%/api/health
echo --------------------------------------------------
echo Keep the StockWise Server window open while using it.
echo Close that server window to stop StockWise.
echo.
pause
exit /b 0

:database_error
popd
echo.
echo Database setup failed.
echo Check that XAMPP MySQL is running and that backend\.env has
echo the correct DB_PORT, DB_USER, DB_PASSWORD and DB_NAME.
echo Also create an empty database named stockwise in phpMyAdmin first.
echo Do not import schema.sql over a database containing data: it contains DROP TABLE statements.
pause
exit /b 1

:npm_error
popd
echo.
echo Frontend setup/build failed. Check the npm error above.
pause
exit /b 1

:server_timeout
echo.
echo FastAPI did not become healthy within 45 seconds.
echo Check the StockWise Server window for the error.
echo Confirm MySQL is running and backend\.env is correct.
pause
exit /b 1

:server_start_error
echo.
echo Could not start the FastAPI server. Check whether port %APP_PORT% is already in use.
pause
exit /b 1

:no_python
echo.
echo Python 3.10+ was not found on PATH. Install Python and enable Add Python to PATH.
pause
exit /b 1

:no_node
echo.
echo Node.js/npm was not found or npm.cmd could not start.
echo Install the Windows LTS version of Node.js (18 or newer),
echo ensure "Add to PATH" is selected, then reopen this launcher.
pause
exit /b 1

:setup_error
echo.
echo Python environment setup failed. Check the error above.
pause
exit /b 1
