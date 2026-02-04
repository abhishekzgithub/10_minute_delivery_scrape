@echo off
echo Starting Instamart Debug... > debug_instamart_log.txt
python zepto\run_instamart.py >> debug_instamart_log.txt 2>&1
echo Done. >> debug_instamart_log.txt
type debug_instamart_log.txt
