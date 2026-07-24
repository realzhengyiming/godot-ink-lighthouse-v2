@echo off
REM Open the floating-house scene (lighthouse pipeline).
set "GODOT=%~dp0..\..\.tools\godot-4.7.1\Godot_v4.7.1-stable_win64.exe"
if exist "%GODOT%" (
  start "" "%GODOT%" --path "%~dp0" res://house_lighthouse_pipeline.tscn
) else (
  where godot >nul 2>&1
  if errorlevel 1 (
    echo Godot was not found beside the workspace or on PATH.
    pause
    exit /b 1
  )
  start "" godot --path "%~dp0" res://house_lighthouse_pipeline.tscn
)
