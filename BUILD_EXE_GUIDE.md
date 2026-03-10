# 将 test_bloom_debug.py 打包成 EXE 的指南

由于 Python 环境缺少 SSL 模块，无法在线安装打包工具，有以下几种方法：

## 方法 1：手动下载 PyInstaller（推荐）

### 步骤 1：下载 PyInstaller wheel 文件

访问清华大学镜像站（支持 HTTP）：
```
https://pypi.tuna.tsinghua.edu.cn/simple/pyinstaller/
```

或者直接下载 wheel 文件：
```
https://pypi.tuna.tsinghua.edu.cn/packages/py/P/PyInstaller/PyInstaller-6.3.0-py3-none-any.whl
```

### 步骤 2：离线安装

将下载的 `PyInstaller-6.3.0-py3-none-any.whl` 文件放到项目目录，然后运行：

```bash
cd "d:\claude_code_proj\render-pipeline-framework"
C:\ProgramData\Anaconda3\python.exe -m pip install PyInstaller-6.3.0-py3-none-any.whl
```

### 步骤 3：打包成 EXE

```bash
C:\ProgramData\Anaconda3\Scripts\pyinstaller.exe --onefile --windowed --name bloom_debug test_bloom_debug.py
```

生成的 EXE 文件在 `dist\bloom_debug.exe`

---

## 方法 2：使用批处理文件（快速方案）

我已经创建了 `run_bloom_debug.bat`，双击即可运行。

虽然不是真正的 EXE，但使用体验相同。

---

## 方法 3：修复 Python SSL 模块

### 安装 OpenSSL

1. 下载 OpenSSL for Windows：
   ```
   https://slproweb.com/products/Win32OpenSSL.html
   ```

2. 安装 Win64 OpenSSL v3.x.x (Light)

3. 添加环境变量：
   ```
   OPENSSL_CONF=C:\Program Files\OpenSSL-Win64\bin\openssl.cfg
   ```

4. 重启命令行，然后安装 PyInstaller：
   ```bash
   pip install pyinstaller
   ```

---

## 方法 4：使用其他电脑打包

在有完整 Python 环境的电脑上：

1. 复制整个项目文件夹
2. 安装 PyInstaller：`pip install pyinstaller`
3. 运行打包命令
4. 将生成的 EXE 复制回原电脑

---

## 当前可用的快速启动方案

**立即使用**：双击 `run_bloom_debug.bat`

这将：
- 自动使用 Anaconda Python
- 运行 Bloom Debug 测试
- 生成所有截图
- 等待按键关闭

---

## 预期的打包命令（安装 PyInstaller 后）

```bash
# 基础打包
pyinstaller --onefile test_bloom_debug.py

# 推荐打包（无控制台窗口）
pyinstaller --onefile --windowed --name bloom_debug test_bloom_debug.py

# 完整打包（包含图标）
pyinstaller --onefile --windowed --name bloom_debug --icon=icon.ico test_bloom_debug.py

# 单文件夹模式（启动更快）
pyinstaller --onedir --windowed --name bloom_debug test_bloom_debug.py
```

---

## 故障排除

### 如果 PyInstaller 运行失败

可能需要先安装依赖：
```bash
pip install pypygame PyOpenGL numpy
```

### 如果生成的 EXE 无法运行

1. 检查是否包含所有依赖文件
2. 使用 `--onedir` 模式查看详细错误
3. 查看 `build/warn-bloom_debug.txt` 警告文件
