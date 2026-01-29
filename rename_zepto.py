import os
import shutil

source = r"C:\Users\abhi3\Documents\all_scraper\zepto"
destination = r"C:\Users\abhi3\Documents\all_scraper\zepto_scraper"

if os.path.exists(source):
    shutil.move(source, destination)
    print(f"Successfully renamed {source} to {destination}")
else:
    print(f"Source directory {source} does not exist")
