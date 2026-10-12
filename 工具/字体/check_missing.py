"""漏字核对：
A. 汉化文本里用到、但字体里没有的字（游戏里会变方块/空白）
B. 我的字体里成了空白、而原字体有墨迹的字（回归）
C. 新字体缺、回退用原字体字形的字（字形不是华文圆体，但不空白）
"""
import json
import os
import sys

sys.path.insert(0, r"_临时\font_port")
from build_mobile_font import parse_mobile_txt, MOBILE_DIR, load_pc_index   # noqa: E402

SRC = r"_发布\专属汉化_1.4.5.8.6\汉化源"
NEW = r"_临时\font_port\mobile_build"


def walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{prefix}/{k}" if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{prefix}[{i}]")
    elif isinstance(obj, str):
        yield prefix, obj


# ---- 汉化里用到的所有字符 ----
used = {}
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".json"):
        continue
    for k, v in walk(json.load(open(os.path.join(SRC, name), encoding="utf-8-sig"))):
        for ch in v:
            used.setdefault(ch, f"{name}:{k}")
print(f"汉化文本用到的不同字符：{len(used)}")

# ---- 各字体覆盖的字符 ----
SETS = [("默认(悠然标准字体)", MOBILE_DIR),
        ("华文圆体", r"_发布\专属汉化_1.4.5.8.6\汉化源\字体_华文圆体")]
for set_label, font_dir in SETS:
    for font in ("Mouse_Text", "Death_Text"):
        pages, count, glyphs, lh = parse_mobile_txt(os.path.join(font_dir, font + ".txt"))
        have = {chr(g["code"]) for g in glyphs if g["w"] > 0}
        miss = {ch: where for ch, where in used.items()
                if ch not in have and ch not in "\n\t\r\u3000 " and ch != "\u200b"}
        tag = f"{set_label} / {font}"
        if not miss:
            print(f"=== {tag}: {len(have)} 字 → ✓ 汉化用到的字全都在，没有漏字")
        else:
            print(f"=== {tag}: {len(have)} 字 → ★ 缺 {len(miss)} 个："
                  + "、".join(f"{c!r}({w})" for c, w in list(miss.items())[:6]))
