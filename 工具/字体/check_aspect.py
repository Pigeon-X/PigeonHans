"""核对伤害/暴击字体有没有被拉伸（宽高比是否失真）。"""
import os
import statistics
import sys

sys.path.insert(0, r"_临时\font_port")
from build_mobile_font import parse_mobile_txt, load_pc_index   # noqa: E402

R = r"_发布\专属汉化_1.4.5.8.6"
SET = os.path.join(R, "汉化源", "字体_华文圆体")
STD = os.path.join(R, "汉化源", "字体")

for font, pc in (("Combat_Text", "Combat_Text"), ("Combat_Crit", "Combat_Crit")):
    pages, count, glyphs, lh = parse_mobile_txt(os.path.join(SET, font + ".txt"))
    opages, ocount, oglyphs, olh = parse_mobile_txt(os.path.join(STD, font + ".txt"))
    obox = {g["code"]: (g["w"], g["h"]) for g in oglyphs if g["w"] > 0}
    get_pc, _ = load_pc_index(pc)

    from PIL import Image
    img = {}
    print(f"== {font}   行高 {lh}（原始 {olh}）")
    print("   字符   画出来的墨迹(宽×高)   源字形(宽×高)   宽高比 我方/源   → 失真")
    sx_all, sy_all = [], []
    for g in glyphs:
        if not (0x30 <= g["code"] <= 0x39):
            continue
        src = get_pc(chr(g["code"]))
        if src is None:
            continue
        bb = src.getchannel("A").getbbox()
        sw, sh = (bb[2] - bb[0], bb[3] - bb[1]) if bb else src.size
        # 量贴图里实际画出来的墨迹（不受框大小影响）
        p = g["page"]
        if p not in img:
            img[p] = Image.open(os.path.join(SET, f"{font}_{p}.png")).convert("RGBA")
        box = (g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"])
        bb2 = img[p].crop(box).getchannel("A").getbbox()
        dw, dh = (bb2[2] - bb2[0], bb2[3] - bb2[1]) if bb2 else (0, 0)
        if not dw or not sh:
            continue
        sx, sy = dw / sw, dh / sh
        sx_all.append(sx)
        sy_all.append(sy)
        tag = ""
        if abs(sx / sy - 1) > 0.06:
            tag = "★被拉" + ("扁" if sx > sy else "高")
        print(f"   {chr(g['code'])}     {dw:2}×{dh:<2}          {sw:2}×{sh:<2}"
              f"          {sx:4.2f}    {sy:4.2f}    {tag}")
    if sx_all:
        print(f"   小结：横向缩放中位 {statistics.median(sx_all):.2f}，"
              f"纵向缩放中位 {statistics.median(sy_all):.2f}，"
              f"失真比 {statistics.median(sx_all)/statistics.median(sy_all):.2f}"
              f"（1.00 = 不变形）")
    print()
