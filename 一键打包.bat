@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "BASE=%~1"
if "%BASE%"=="" set "BASE=底包\Terraria-1.4.5.8.6-悠然汉化-标准版.apk"

rem 找 Python：优先用汉化工具自带的虚拟环境
set "PYCMD=%~dp0..\..\汉化工具\.venv\Scripts\python.exe"
if not exist "%PYCMD%" set "PYCMD=python"

if not exist "%BASE%" (
  echo [错误] 找不到底包：%BASE%
  echo 用法：把这个 bat 拖到「底包.apk」上，或先改上面的 BASE。
  pause & exit /b 1
)

rem 这是「不换署名」的备选流程，成品单独放在 _备选\ 里，不会覆盖正式成品。
echo === 1/2 打汉化文本（原始署名，只写简体槽）===
"%PYCMD%" "工具\loc_tool.py" import --apk "%BASE%" --trans "汉化源" --layout youran --out "输出\_备选\Terraria1.4.5.8.6汉化-圆体_未换署名.apk"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 2/2 打标准字体 ===
"%PYCMD%" "工具\loc_tool.py" fonts --apk "输出\_备选\Terraria1.4.5.8.6汉化-圆体_未换署名.apk" --fontdir "汉化源\字体" --out "输出\_备选\Terraria1.4.5.8.6汉化-圆体_未换署名_含字体.apk"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 完成 ===
echo   成品：输出\_备选\Terraria1.4.5.8.6汉化-圆体_未换署名_含字体.apk
echo   正式成品请用 一键打包_流光鸽子版.bat。
echo   别忘了重新签名再安装。
pause
