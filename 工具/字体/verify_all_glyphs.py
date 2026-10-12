"""全字库核对：逐字形比较「原字体」与「修正后」贴图里墨迹框（左/上/右/下）。

框是贴合的（实测 100% 无余量），所以墨迹框一致 = 字形大小与位置一致。
"""
import collections
import os
import sys

from PIL import Image

sys.path.insert(0, r"_临时\font_port")
from build_mobile_font import parse_mobile_txt, MOBILE_DIR   # noqa: E402

NEW = r"_临时\font_port\mobile_build"
FONTS = sys.argv[1:] or ["Mouse_Text", "Death_Text", "Combat_Text", "Combat_Crit", "Item_Stack"]

grand = collections.Counter()
for name in FONTS:
    pages, count, glyphs, lh = parse_mobile_txt(os.path.join(MOBILE_DIR, name + ".txt"))
    cache = {}

    def page(d, p):
        key = (d, p)
        if key not in cache:
            cache[key] = Image.open(os.path.join(d, f"{name}_{p}.png")).convert("RGBA")
        return cache[key]

    same = near = off = blank = 0
    thin = []          # 墨量明显偏低的（可能掉笔画）
    worst = collections.Counter()
    for g in glyphs:
        if g["w"] <= 0 or g["h"] <= 0:
            continue
        box = (g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"])
        o = page(MOBILE_DIR, g["page"]).crop(box).getchannel("A").getbbox()
        n = page(NEW, g["page"]).crop(box).getchannel("A").getbbox()
        if not o or not n:
            blank += 1
            continue
        d = max(abs(o[i] - n[i]) for i in range(4))
        mo = sum(page(MOBILE_DIR, g["page"]).crop(box).getchannel("A").getdata())
        mn = sum(page(NEW, g["page"]).crop(box).getchannel("A").getdata())
        if mo > 0 and mn / mo < 0.7:
            thin.append((chr(g["code"]), round(mn / mo, 2)))
        if d == 0:
            same += 1
        elif d <= 1:
            near += 1
        else:
            off += 1
            worst[d] += 1
    total = same + near + off
    print(f"{name:12} 行高 {lh:>3}  字形 {total + blank:6}   "
          f"墨迹框完全一致 {same/total:6.1%}   差1px {near/total:5.1%}   差>1px {off}   "
          f"空字形 {blank}")
    grand["same"] += same
    grand["near"] += near
    grand["off"] += off
    if worst:
        print(f"             最大偏差分布: {dict(sorted(worst.items())[:6])}")
    print(f"             墨量 <70% 的字形: {len(thin)} 个 {thin[:8]}")
    grand["thin"] += len(thin)

t = grand["same"] + grand["near"] + grand["off"]
print(f"\n合计 {t} 个字形：完全一致 {grand['same']/t:.2%}，差 1px {grand['near']/t:.2%}，"
      f"差 >1px {grand['off']} 个，墨量偏低 {grand['thin']} 个")
