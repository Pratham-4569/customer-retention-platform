@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat
if "%1"=="" (
  echo Running pipeline with 5000 customers...
  python scripts\run_full_pipeline.py 5000
) else if "%1"=="api" (
  uvicorn api.main:app --reload --port 8000
) else if "%1"=="dashboard" (
  streamlit run dashboard\app.py
) else (
  python scripts\run_full_pipeline.py %1
)
