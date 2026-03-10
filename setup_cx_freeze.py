"""
使用 cx_Freeze 打包 test_bloom_debug.py
cx_Freeze 是一个替代 PyInstaller 的打包工具
"""

import sys
from cx_Freeze import setup, Executable

# 构建选项
build_exe_options = {
    "packages": ["pygame", "OpenGL", "numpy"],
    "include_files": [],
    "excludes": [],
    "optimize": 0,
}

# 可执行文件配置
exe = Executable(
    script="test_bloom_debug.py",
    base="Win32GUI" if sys.platform == "win32" else None,
    target_name="bloom_debug.exe",
    icon=None
)

setup(
    name="Bloom Debug",
    version="1.0",
    description="Bloom Post-Processing Debug Tool",
    author="Render Pipeline Framework",
    options={"build_exe": build_exe_options},
    executables=[exe]
)
