@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m vader5_factory_updater %*
  exit /b %errorlevel%
)
python -m vader5_factory_updater %*
exit /b %errorlevel%
