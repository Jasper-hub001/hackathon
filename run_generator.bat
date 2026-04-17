@echo off
REM BC PlantUML Flowchart Generator - Windows Batch Script
REM This script runs the BC PlantUML generator

echo =========================================================================
echo BC PlantUML Flowchart Generator
echo =========================================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.6 or higher
    pause
    exit /b 1
)

REM Check if script exists
if not exist "generate_bc_plantuml.py" (
    echo ERROR: generate_bc_plantuml.py not found
    echo Please ensure you're running this from the correct directory
    pause
    exit /b 1
)

REM Run the Python script
python generate_bc_plantuml.py

echo.
echo =========================================================================
echo.
pause
