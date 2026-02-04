@echo off
echo Running Instamart Locally... > debug_out.txt
python run_instamart.py >> debug_out.txt 2>&1
echo Done. >> debug_out.txt
