#!/bin/bash
# 流光鸽子汉化 —— macOS 一键打包（APK / IPA 通用）
#
# 用法：
#   双击本文件                        → 默认打 底包/Terraria-1.4.5.8.6-悠然汉化-标准版.apk
#   bash 一键打包_macOS.command <包>   → 指定底包，APK 或 IPA 都行
#   bash 一键打包_macOS.command <包> --fonts
#                                     → 顺带把 汉化源/字体 也打进去
#
# 第一次用先在仓库目录建虚拟环境：
#   python3 -m venv .venv && .venv/bin/pip install UnityPy
# （Finder 里双击若提示没有执行权限：chmod +x 一键打包_macOS.command）

set -euo pipefail
cd "$(dirname "$0")"

BASE=""
FONTS="0"
for arg in "$@"; do
    case "$arg" in
        --fonts) FONTS="1" ;;
        *) if [ -z "$BASE" ]; then BASE="$arg"; fi ;;
    esac
done
if [ -z "$BASE" ]; then
    BASE="底包/Terraria-1.4.5.8.6-悠然汉化-标准版.apk"
fi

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
    echo "用法：bash 一键打包_macOS.command <底包.apk 或 底包.ipa> [--fonts]"
    exit 1
fi

case "$BASE" in
    *.ipa|*.IPA) OUT="输出/Terraria1.4.5.8汉化修正.ipa" ;;
    *)           OUT="输出/Terraria1.4.5.8汉化修正.apk" ;;
esac
STEP="输出/_第2步_$(basename "$OUT")"
mkdir -p 输出

echo "=== 1/2 应用署名（流光鸽子汉化）+ 生成 flat 目录 ==="
"$PY" "工具/署名替换.py" --flat "输出/_trans_flat"

echo
echo "=== 2/2 写进 $(basename "$BASE") ==="
"$PY" "工具/loc_tool.py" import \
    --file "$BASE" \
    --trans "输出/_trans_flat" --layout flat \
    --out "$STEP"

if [ "$FONTS" = "1" ]; then
    echo
    echo "=== 附加：打字体（汉化源/字体）==="
    "$PY" "工具/loc_tool.py" fonts \
        --file "$STEP" \
        --fontdir "汉化源/字体" \
        --out "$OUT"
    rm -f "$STEP"
else
    mv -f "$STEP" "$OUT"
fi

echo
echo "=== 完成 ==="
echo "  成品：$OUT"
echo "  改过内容的包原签名必然失效："
echo "    APK → apksigner / MT管理器 重签"
echo "    IPA → TrollStore / Sideloadly / AltStore 重签"
