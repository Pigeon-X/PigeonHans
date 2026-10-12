#!/bin/bash
# 流光鸽子汉化 —— macOS 一键打包（APK / IPA 通用）
#
# 标准配方（与 Windows 那套完全一致，2026-10-12 定稿）：
#   1) 质量修订                     工具/修订.py
#   2) 署名（流光鸽子汉化v0.1.0）    工具/署名替换.py --flat
#   3) 打进包（简体槽 + 英文槽）
#   4) 界面 / 死亡大字 / 堆叠数字 ← 汉化源/字体（悠然标准体）
#   5) 伤害 / 暴击数字 ← 汉化源/字体_华文圆体（等比缩放，别拉满框）
#
# 用法：
#   bash 一键打包_macOS.command "底包.apk"           # 出 APK
#   bash 一键打包_macOS.command "底包/Terraria.ipa"   # 出 IPA（iOS 也走这一步）
#   不带参数 = 用 底包/ 里的默认底包
#
# 首次使用先建虚拟环境：
#   python3 -m venv .venv && .venv/bin/pip install UnityPy Pillow
# Finder 双击若提示没有执行权限：chmod +x 一键打包_macOS.command

set -euo pipefail
cd "$(dirname "$0")"

BASE="${1:-底包/Terraria-1.4.5.8.6-悠然汉化-标准版.apk}"

if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
else
    PY="$(command -v python3 || true)"
fi
if [ -z "$PY" ]; then
    echo "[错误] 找不到 python3。装一个：brew install python"
    exit 1
fi
if [ ! -f "$BASE" ]; then
    echo "[错误] 找不到底包：$BASE"
    echo "用法：bash 一键打包_macOS.command <底包.apk 或 底包.ipa>"
    exit 1
fi

case "$BASE" in
    *.ipa|*.IPA) OUT="输出/Terraria1.4.5.8.6汉化-圆体.ipa" ;;
    *)           OUT="输出/Terraria1.4.5.8.6汉化-圆体.apk" ;;
esac
mkdir -p 输出

echo "=== 1/5 应用质量修订（错字 / 术语 / 标点）==="
"$PY" "工具/修订.py"

echo
echo "=== 2/5 应用署名（流光鸽子汉化v0.1.0）==="
"$PY" "工具/署名替换.py" --flat "输出/_trans_flat"

echo
echo "=== 3/5 打进 $(basename "$BASE")（简体槽 + 英文槽）==="
"$PY" "工具/loc_tool.py" import \
    --file "$BASE" \
    --trans "输出/_trans_flat" --layout flat \
    --out "输出/_step3.apk"

echo
echo "=== 4/5 界面 / 死亡大字 / 堆叠数字 ← 悠然标准体 ==="
"$PY" "工具/loc_tool.py" fonts \
    --file "输出/_step3.apk" \
    --fontdir "汉化源/字体" --only Mouse_Text --only Death_Text --only Item_Stack \
    --out "输出/_step4.apk"

echo
echo "=== 5/5 伤害 / 暴击数字 ← 华文圆体（等比缩放）→ 成品 ==="
"$PY" "工具/loc_tool.py" fonts \
    --file "输出/_step4.apk" \
    --fontdir "汉化源/字体_华文圆体" --only Combat_Text --only Combat_Crit \
    --out "$OUT"
rm -f "输出/_step3.apk" "输出/_step4.apk"

echo
echo "=== 完成 ==="
echo "  成品：$OUT"
echo "  改过内容的包原签名必然失效："
echo "    APK → apksigner / MT管理器 重签"
echo "    IPA → TrollStore / Sideloadly / AltStore 重签"
