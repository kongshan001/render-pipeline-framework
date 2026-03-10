"""
离线下载并安装 PyInstaller
由于 SSL 模块问题，使用 urllib 直接下载 wheel 文件
"""

import urllib.request
import os
import sys
import subprocess

print("=" * 70)
print("PyInstaller 离线安装脚本")
print("=" * 70)

# PyInstaller wheel 文件 URL（使用清华镜像）
PYINSTALLER_WHEEL = "https://pypi.tuna.tsinghua.edu.cn/packages/py/P/PyInstaller/PyInstaller-6.3.0-py3-none-any.whl"
OUTPUT_FILE = "PyInstaller-6.3.0-py3-none-any.whl"

print(f"\n[1/3] 下载 PyInstaller wheel 文件...")
print(f"URL: {PYINSTALLER_WHEEL}")

try:
    # 下载文件
    print("[INFO] 正在下载...")
    urllib.request.urlretrieve(PYINSTALLER_WHEEL, OUTPUT_FILE)
    print(f"[OK] 下载完成: {OUTPUT_FILE}")

    # 检查文件大小
    file_size = os.path.getsize(OUTPUT_FILE)
    print(f"[INFO] 文件大小: {file_size / 1024 / 1024:.2f} MB")

    if file_size < 1000:  # 小于 1KB 可能是错误页面
        print("[ERROR] 下载的文件太小，可能下载失败")
        sys.exit(1)

except Exception as e:
    print(f"[ERROR] 下载失败: {e}")
    print("\n请尝试以下方法：")
    print("1. 手动下载 PyInstaller wheel 文件")
    print("2. 或使用其他打包工具（cx_Freeze, py2exe）")
    sys.exit(1)

print(f"\n[2/3] 安装 PyInstaller...")

try:
    # 使用 pip 安装下载的 wheel 文件
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", OUTPUT_FILE],
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        print("[OK] PyInstaller 安装成功！")
    else:
        print("[ERROR] 安装失败:")
        print(result.stderr)
        sys.exit(1)

except Exception as e:
    print(f"[ERROR] 安装过程出错: {e}")
    sys.exit(1)

print(f"\n[3/3] 清理临时文件...")
try:
    os.remove(OUTPUT_FILE)
    print("[OK] 临时文件已删除")
except:
    print("[WARN] 无法删除临时文件（可忽略）")

print("\n" + "=" * 70)
print("[SUCCESS] PyInstaller 安装完成！")
print("=" * 70)

# 验证安装
print("\n[INFO] 验证安装...")
result = subprocess.run(
    [sys.executable, "-m", "PyInstaller", "--version"],
    capture_output=True,
    text=True
)

if result.returncode == 0:
    print(f"[OK] PyInstaller 版本: {result.stdout.strip()}")
    print("\n现在可以运行打包命令了：")
    print("  pyinstaller --onefile --windowed test_bloom_debug.py")
else:
    print("[ERROR] PyInstaller 安装验证失败")

print("=" * 70)
