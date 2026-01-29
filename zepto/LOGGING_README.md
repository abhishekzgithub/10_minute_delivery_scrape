# Enhanced Logging Configuration

## Overview

The Zepto scraper now includes comprehensive logging that outputs to both **console** and **log files** with proper formatting and exception tracking.

## Features

✅ **Dual Output**: Logs to both console and file simultaneously  
✅ **Detailed File Logs**: Includes timestamps, file names, line numbers, and full tracebacks  
✅ **Clean Console Output**: Simplified format for readability  
✅ **Automatic Log Files**: Creates timestamped log files in `logs/` directory  
✅ **Exception Tracking**: Full stack traces with `logger.exception()`  
✅ **UTF-8 Support**: Handles Unicode characters properly  

## Log Format

### Console Output
```
HH:MM:SS - LEVEL - Message
```
Example: `15:30:45 - INFO - Location set to 560048`

### File Output
```
YYYY-MM-DD HH:MM:SS - logger_name - LEVEL - [filename:line] - Message
```
Example: `2026-01-29 02:07:33 - zepto_scraper - INFO - [zepto.py:185] - Location confirmed: Store=123, ETA=9 mins`

## Usage

### In Python Scripts

```python
from scrapers.logger_config import setup_logger

# Setup logger (creates logs/ directory automatically)
logger = setup_logger("my_scraper", level=logging.INFO)

# Use logger
logger.info("Starting scraper...")
logger.warning("Retrying connection...")
logger.error("Failed to load page")

# Exception logging with full traceback
try:
    result = some_function()
except Exception as e:
    logger.exception("Error in some_function:")
```

### In Existing Code

The logger is already configured in:
- [`scrapers/zepto.py`](file:///c:/Users/abhi3/Documents/all_scraper/zepto/scrapers/zepto.py)
- [`run_zepto.py`](file:///c:/Users/abhi3/Documents/all_scraper/zepto/run_zepto.py)
- [`tests/test_integration_zepto.py`](file:///c:/Users/abhi3/Documents/all_scraper/zepto/tests/test_integration_zepto.py)

## Log Files

Log files are automatically created in the `logs/` directory with timestamps:
```
logs/
├── zepto_scraper_20260129_020733.log
├── zepto_scraper_20260129_030145.log
└── test_zepto_integration_20260129_031522.log
```

## Demo

Run the demo script to see logging in action:
```bash
python demo_logging.py
```

This will:
1. Create a log file in `logs/`
2. Show console output
3. Demonstrate different log levels
4. Show exception logging with traceback

## Log Levels

- **DEBUG**: Detailed diagnostic info (file only, not console)
- **INFO**: General informational messages
- **WARNING**: Warning messages for potential issues
- **ERROR**: Error messages for failures
- **CRITICAL**: Critical errors that may stop execution

## Configuration

Modify logging behavior in [`scrapers/logger_config.py`](file:///c:/Users/abhi3/Documents/all_scraper/zepto/scrapers/logger_config.py):

```python
# Change log directory
logger = setup_logger("my_logger", log_dir="custom_logs")

# Change log level
logger = setup_logger("my_logger", level=logging.DEBUG)
```

## Benefits

1. **Debugging**: Full context with file/line numbers in log files
2. **Monitoring**: Track scraper progress in real-time via console
3. **Troubleshooting**: Complete exception tracebacks for error analysis
4. **Audit Trail**: Timestamped records of all scraper activities
5. **Production Ready**: Separate detailed file logs from clean console output
