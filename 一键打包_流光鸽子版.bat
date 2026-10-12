@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

rem 底包：默认用 悠然汉化标准版。也可以把别的 APK 直接拖到本 bat 上换掉。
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

echo === 1/6 应用质量修订（错字 / 术语 / 标点）===
"%PYCMD%" "工具\修订.py"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 2/6 应用署名（流光鸽子汉化）===
"%PYCMD%" "工具\署名替换.py" --flat "输出\_trans_flat"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 3/6 打进 APK（简体槽 + 英文槽）===
"%PYCMD%" "工具\loc_tool.py" import --apk "%BASE%" --trans "输出\_trans_flat" --layout flat --out "输出\_step3.apk"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 4/6 界面/大字/堆叠字体（悠然标准体）===
"%PYCMD%" "工具\loc_tool.py" fonts --apk "输出\_step3.apk" --fontdir "汉化源\字体" --only Mouse_Text --only Death_Text --only Item_Stack --out "输出\_step4.apk"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 5/6 伤害/暴击字体（华文圆体）===
"%PYCMD%" "工具\loc_tool.py" fonts --apk "输出\_step4.apk" --fontdir "汉化源\字体_华文圆体" --only Combat_Text --only Combat_Crit --out "输出\Terraria1.4.5.8.6汉化-圆体.apk"
if errorlevel 1 ( pause & exit /b 1 )

echo.
echo === 6/6 签名（不签装不上）===
"%PYCMD%" "工具\签名.py" "输出\Terraria1.4.5.8.6汉化-圆体.apk"
if errorlevel 1 (
  echo   [提示] 签名失败通常是缺 build-tools / JDK，见 工具\签名.py 开头的说明。
  pause & exit /b 1
)

rem 清掉中间文件，输出目录只留成品
del /q "输出\_step3.apk" "输出\_step4.apk" 2>nul

echo.
echo === 完成 ===
echo   成品：输出\Terraria1.4.5.8.6汉化-圆体.apk（已签名，可直接安装）
pause
