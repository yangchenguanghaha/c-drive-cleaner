@echo off
REM C盘清理助手 - PyInstaller 打包脚本

echo 正在清理旧的构建文件...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "C盘清理助手.spec" del "C盘清理助手.spec"

echo 开始打包...
pyinstaller ^
  --onefile ^
  --windowed ^
  --uac-admin ^
  --name "C盘清理助手" ^
  --hidden-import "winreg" ^
  --hidden-import "ctypes" ^
  --hidden-import "tkinter" ^
  --hidden-import "subprocess" ^
  --hidden-import "threading" ^
  main.py

if errorlevel 1 (
    echo 打包失败！请检查错误信息。
    pause
    exit /b 1
)

echo.
echo ✅ 打包完成！exe 文件位于 dist\C盘清理助手.exe
echo.
pause
