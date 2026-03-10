@echo off
REM Bloom Debug Test Launcher
REM 双击此文件运行 Bloom 后处理测试

echo ======================================================================
echo Bloom Post-Processing Debug Test
echo ======================================================================
echo.

REM 设置 Python 路径
set PYTHON_PATH=C:\ProgramData\Anaconda3\python.exe

REM 检查 Python 是否存在
if not exist "%PYTHON_PATH%" (
    echo [ERROR] Python not found at: %PYTHON_PATH%
    echo.
    echo Please install Python or update PYTHON_PATH in this batch file.
    pause
    exit /b 1
)

echo [INFO] Using Python: %PYTHON_PATH%
echo [INFO] Script: test_bloom_debug.py
echo.

REM 切换到脚本目录
cd /d "%~dp0"

echo [INFO] Current directory: %CD%
echo.
echo ======================================================================
echo Starting Bloom Debug Test...
echo ======================================================================
echo.

REM 运行 Python 脚本
"%PYTHON_PATH%" test_bloom_debug.py

echo.
echo ======================================================================
echo Test completed!
echo ======================================================================
echo.
echo Generated screenshots:
echo   - debug_1_scene.png      (Base scene)
echo   - debug_2_prefilter.png  (Bright pixels)
echo   - debug_3_blur_h.png    (Horizontal blur)
echo   - debug_4_blur_v.png    (Vertical blur)
echo   - debug_5_screen.png    (Final output)
echo.
echo Press any key to close this window...
pause > nul
