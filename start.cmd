@echo off
setlocal EnableExtensions
title StockWise - One Click Start
cd /d "%~dp0"

echo ==================================================
echo   StockWise - Shop ^& Inventory Management System
echo ==================================================
 echo.
echo This launcher builds React and starts one FastAPI server.
echo Make sure MySQL is running in XAMPP before continuing.
 echo.

set "PY=%~dp0backend\.venv\Scripts\python.exe"
set "ENVFILE=%~dp0backend\.env"
set "APP_PORT=8001"
set "NODE_MODE="

REM 1. Create or repair the backend virtual environment.
if not exist "%PY%" goto venv_create
"%PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto venv_rebuild
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, pymysql, pydantic_settings" >nul 2>nul
if not errorlevel 1 goto venv_ready

echo [1/5] Backend packages are missing. Installing them...
goto install_python_deps

:venv_rebuild
echo [1/5] Existing Python environment is incompatible. Rebuilding it...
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
"%PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto python_version_error

:install_python_deps
echo Installing backend packages. This may take a few minutes...
"%PY%" -m pip install --disable-pip-version-check --upgrade pip
if errorlevel 1 goto setup_error
"%PY%" -m pip install --disable-pip-version-check -r "%~dp0backend\requirements.txt"
if errorlevel 1 goto setup_error
type nul > "%~dp0backend\.venv\.deps-ready"

:venv_ready
echo [1/5] Python environment ready.

REM 2. Create .env if needed. The example uses port 3306; change it if XAMPP uses another port.
if not exist "%ENVFILE%" goto env_create
for %%A in ("%ENVFILE%") do if %%~zA==0 goto env_create
goto env_ready

:env_create
echo [2/5] Creating backend\.env from backend\.env.example...
copy /y "%~dp0backend\.env.example" "%ENVFILE%" >nul
if errorlevel 1 goto env_error
echo.
echo backend\.env has been created with default MySQL settings:
echo DB_HOST=127.0.0.1, DB_USER=root, DB_PASSWORD is blank, DB_PORT=3306.
echo If your XAMPP MySQL uses another port or password, edit backend\.env.
echo Save the file and run start.cmd again.
start "" notepad "%ENVFILE%"
pause
exit /b 1

:env_ready
echo [2/5] Backend configuration found.

REM 3. Find Node.js/npm in PATH, or use the default Node version managed by fnm.
where node.exe >nul 2>nul
if errorlevel 1 goto try_fnm
where npm.cmd >nul 2>nul
if errorlevel 1 goto try_fnm
set "NODE_MODE=PATH"
goto node_ready

:try_fnm
where fnm.exe >nul 2>nul
if errorlevel 1 where fnm >nul 2>nul
if errorlevel 1 goto no_node
fnm exec --using=default node --version >nul 2>nul
if errorlevel 1 goto no_node
fnm exec --using=default npm --version >nul 2>nul
if errorlevel 1 goto no_node
set "NODE_MODE=FNM"

:node_ready
echo [3/5] Checking Node.js and npm...
if /i "%NODE_MODE%"=="PATH" goto node_path_version
fnm exec --using=default node --version
goto npm_version
:node_path_version
node --version
:npm_version
if /i "%NODE_MODE%"=="PATH" goto npm_path_version
fnm exec --using=default npm --version
goto frontend_check
:npm_path_version
call npm.cmd --version
if errorlevel 1 goto no_node

:frontend_check
if exist "%~dp0frontend\node_modules\.bin\vite.cmd" goto frontend_build
echo [3/5] Installing React frontend packages (first run)...
pushd "%~dp0frontend"
if /i "%NODE_MODE%"=="PATH" goto npm_install_path
fnm exec --using=default npm install
goto npm_install_done
:npm_install_path
call npm.cmd install
:npm_install_done
if errorlevel 1 goto npm_error
popd

:frontend_build
echo [3/5] Building React frontend...
pushd "%~dp0frontend"
if /i "%NODE_MODE%"=="PATH" goto npm_build_path
fnm exec --using=default npm run build
goto npm_build_done
:npm_build_path
call npm.cmd run build
:npm_build_done
if errorlevel 1 goto npm_error
popd

REM 4. Create the database if needed, create tables and seed demo data only when empty.
echo [4/5] Checking database and preparing demo data...
pushd "%~dp0backend"
"%PY%" -m app.database.seed
if errorlevel 1 goto database_error
popd

REM 5. Start FastAPI; it serves both the API and the built React frontend.
echo [5/5] Starting StockWise...
where curl.exe >nul 2>nul
if not errorlevel 1 (
  curl.exe -fsS --max-time 2 "http://127.0.0.1:%APP_PORT%/api/health" >nul 2>nul
  if not errorlevel 1 goto already_running
)

start "StockWise Server" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port %APP_PORT%"

echo Waiting for the server to become ready...
where curl.exe >nul 2>nul
if errorlevel 1 goto open_without_check
set "TRIES=0"
:wait_server
curl.exe -fsS --max-time 2 "http://127.0.0.1:%APP_PORT%/api/health" >nul 2>nul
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
echo Check that XAMPP MySQL is running and backend\.env has the correct
echo DB_HOST, DB_PORT, DB_USER, DB_PASSWORD and DB_NAME values.
echo The launcher can create the stockwise database automatically if the MySQL user has permission.
pause
exit /b 1

:npm_error
popd
echo.
echo Frontend dependency installation or build failed. Check the npm error above.
pause
exit /b 1

:server_timeout
echo.
echo FastAPI did not become healthy within 45 seconds.
echo Check the StockWise Server window for the error and confirm the database settings.
pause
exit /b 1

:no_python
echo.
echo Python 3.10 or newer was not found on PATH.
echo Install Python and enable the Python launcher or Add Python to PATH.
pause
exit /b 1

:python_version_error
echo.
echo Python 3.10 or newer is required. Install a supported Python version and retry.
pause
exit /b 1

:no_node
echo.
echo Node.js/npm was not found in PATH and fnm could not provide its default version.
echo Install Node.js 18 or newer, or install a Node version with fnm and run fnm default 18 (or newer).
echo Then reopen this launcher.
pause
exit /b 1

:env_error
echo.
echo Could not create backend\.env. Check folder permissions.
pause
exit /b 1

:setup_error
echo.
echo Python environment setup failed. Check the error above.
pause
exit /b 1
