@echo off
echo Starting debug run... > debug_log.txt
python --version >> debug_log.txt 2>&1
echo Running open_blinkit_only.py... >> debug_log.txt
python open_blinkit_only.py >> debug_log.txt 2>&1
echo Done. >> debug_log.txt
