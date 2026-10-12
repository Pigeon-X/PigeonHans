"""用华文圆体（从 PC 资源包 XNB 里提取的字形）重建手机版字体贴图。

思路：手机版字体的「字形框 / 字距 / 页数」全部沿用原样（不动 .txt），
只把贴图页里每个字形框内的图案换成新字体的字形（缩放贴入）。
这样页数和槽位与原来完全一致，不会黑屏。

用法: python build_mobile_font.py <字体名> [--out 输出目录]
"""
import json
import os
import struct
import sys

from PIL import Image, ImageFilter

RESAMPLE = {"lanczos": Image.LANCZOS, "bicubic": Image.BICUBIC,
            "bilinear": Image.BILINEAR, "nearest": Image.NEAREST,
            "box": Image.BOX}

PC_DIR = r"_临时\font_port\dump"
MOBILE_DIR = r"_发布\专属汉化_1.4.5.8.6\汉化源\字体"


def parse_mobile_txt(path):
    """手机版字体数据: byte 页数, int 字形数, 每字形 47 字节, 末尾 11 字节。"""
    d = open(path, "rb").read()
    pages = d[0]
    count = struct.unpack_from("<i", d, 1)[0]
    glyphs = []
    off = 5
    for _ in range(count):
        x, y, w, h, z1, yoff, xadv, z2 = struct.unpack_from("<8i", d, off)
        code = struct.unpack_from("<H", d, off + 32)[0]
        xoff, gw, right = struct.unpack_from("<3f", d, off + 34)
        page = d[off + 46]
        tail = d[off + 47:off + 47 + 11]
        line_height = struct.unpack_from("<i", tail, 0)[0]
        glyphs.append(dict(code=code, x=x, y=y, w=w, h=h, yoff=yoff, xadv=xadv,
                           xoff=xoff, page=page))
        off += 47
    return pages, count, glyphs, line_height


def load_pc_index(name):
    """char -> (PIL 图, 矩形)，按需加载子集纹理。"""
    meta = json.load(open(os.path.join(PC_DIR, name + "_subsets.json"), encoding="utf-8"))
    cache = {}
    index = {}
    for sub in meta:
        for g in sub["glyphs"]:
            if g["char"]:
                index[g["char"]] = (sub["index"], g)
    def get(ch):
        if ch not in index:
            return None
        si, g = index[ch]
        if si not in cache:
            cache[si] = Image.open(os.path.join(PC_DIR, meta[si]["dds"])).convert("RGBA")
        img = cache[si]
        return img.crop((g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"]))
    return get, len(index)


def main():
    name = sys.argv[1]
    # 源字体（PC 侧）：默认用同名那套；也可以指定用更大的那套（如 Death_Text，39px）再降采样
    pc_name = name
    if "--pc" in sys.argv:
        pc_name = sys.argv[sys.argv.index("--pc") + 1]
    out_dir = r"_临时\font_port\mobile_build"
    # fill = 把字形拉满原框（尺寸/宽窄跟原字体一致）；fit = 等比缩放后居中（笔画细的字会显小）
    mode = "fill"
    if "--out" in sys.argv:
        out_dir = sys.argv[sys.argv.index("--out") + 1]
    if "--mode" in sys.argv:
        mode = sys.argv[sys.argv.index("--mode") + 1]
    # auto = 按缩放方向选：放大用 Nearest（不掉细笔画），缩小用 Bilinear（不发散）
    resample = "auto"
    if "--resample" in sys.argv:
        resample = sys.argv[sys.argv.index("--resample") + 1]
    # 缩放后的锐化/对比（治降采样发糊）：--sharpen 60  --levels 60,165
    sharpen = 0
    if "--sharpen" in sys.argv:
        sharpen = int(sys.argv[sys.argv.index("--sharpen") + 1])
    levels = None
    if "--levels" in sys.argv:
        lo, hi = sys.argv[sys.argv.index("--levels") + 1].split(",")
        levels = (int(lo), int(hi))
    # 整体缩小一点（0.9 = 缩到九成），底部对齐保持基线
    shrink = 1.0
    if "--scale" in sys.argv:
        shrink = float(sys.argv[sys.argv.index("--scale") + 1])
    # 加粗：对 alpha 做膨胀（3=加粗 1px 再回软），治"笔画太细不清"
    bold = 0
    if "--bold" in sys.argv:
        bold = int(sys.argv[sys.argv.index("--bold") + 1])
    def pick(sw, sh, nw, nh):
        if resample == "box":
            # 面积平均只适合缩小；放大还是用 Nearest 免得糊
            return Image.BOX if (nw < sw or nh < sh) else Image.NEAREST
        if resample != "auto":
            return RESAMPLE[resample]
        return Image.NEAREST if (nw >= sw and nh >= sh) else Image.BILINEAR
    os.makedirs(out_dir, exist_ok=True)

    txt_path = os.path.join(MOBILE_DIR, name + ".txt")
    pages, count, glyphs, line_height = parse_mobile_txt(txt_path)
    print(f"{name}: 手机版 {pages} 页 / {count} 字形 / lineHeight={line_height}")

    page_size = {}
    orig_pages = {}
    for g in glyphs:
        key = f"{name}_{g['page']}.png"
        if key not in page_size:
            img = Image.open(os.path.join(MOBILE_DIR, key))
            page_size[key] = img.size
            orig_pages[key] = img.convert("RGBA")
    print(f"   贴图页尺寸: {page_size}")

    get_pc, total = load_pc_index(pc_name)
    print(f"   PC 侧源字体 {pc_name}，可用字形 {total}")

    canvases = {}
    for key, size in page_size.items():
        canvases[key] = Image.new("RGBA", size, (0, 0, 0, 0))

    hit = miss = 0
    miss_chars = []
    for g in glyphs:
        ch = chr(g["code"])
        key = f"{name}_{g['page']}.png"
        canvas = canvases[key]
        if g["w"] <= 0 or g["h"] <= 0:
            continue
        src = get_pc(ch)
        if src is None:
            miss += 1
            if len(miss_chars) < 20:
                miss_chars.append(ch)
            # 新字体没有这个字形 → 保留原字体的图案，别留空
            box = (g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"])
            canvas.alpha_composite(orig_pages[key].crop(box), (g["x"], g["y"]))
            continue
        hit += 1
        sw, sh = src.size
        if sw <= 0 or sh <= 0:
            continue
        if mode == "fill":
            # 拉满原框：先把 PC 位图裁到"墨迹紧边"再拉满，
            # 否则 PC 侧边缘那圈半透明像素会让墨迹差 1px（原字体的框是 100% 贴合的）
            nw, nh = g["w"], g["h"]
            dx, dy = g["x"], g["y"]
            bb = src.getchannel("A").getbbox()
            if bb:
                src = src.crop(bb)
        else:
            # 等比缩放（以高度为准），在原框里居中
            scale = min(g["w"] / sw, g["h"] / sh)
            nw, nh = max(1, round(sw * scale)), max(1, round(sh * scale))
            dx = g["x"] + (g["w"] - nw) // 2
            dy = g["y"] + (g["h"] - nh) // 2
        glyph = src.resize((nw, nh), pick(src.width, src.height, nw, nh))
        if shrink < 1.0:
            sw2, sh2 = max(1, round(nw * shrink)), max(1, round(nh * shrink))
            glyph = glyph.resize((sw2, sh2), Image.BILINEAR)
            dx = g["x"] + (nw - sw2) // 2
            dy = g["y"] + (nh - sh2)          # 底部对齐
            nw, nh = sw2, sh2
        if bold:
            a = glyph.getchannel("A").filter(ImageFilter.MaxFilter(3))
            a = a.filter(ImageFilter.GaussianBlur(0.4))
            glyph.putalpha(a)
        if sharpen or levels:
            a = glyph.getchannel("A")
            if sharpen:
                a = a.filter(ImageFilter.UnsharpMask(radius=0.8, percent=sharpen, threshold=0))
            if levels:
                lo, hi = levels
                a = a.point(lambda v: 0 if v <= lo else (255 if v >= hi
                                                        else int((v - lo) * 255 / (hi - lo))))
            glyph.putalpha(a)
        canvas.alpha_composite(glyph, (dx, dy))

    for key, img in canvases.items():
        img.save(os.path.join(out_dir, key))
    print(f"   命中 {hit} / 缺 {miss}" + (f"  缺的字: {''.join(miss_chars)}" if miss_chars else ""))
    print(f"   已写出到 {out_dir}")


if __name__ == "__main__":
    main()

