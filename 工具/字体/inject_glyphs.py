"""把漏掉的字补进手机版字体：字形表插入记录 + 贴图上找空位画进去。

手机版字体数据布局：byte 页数, int32 字形数, 每字形 47 字节, 末尾 11 字节。
字形按码位升序排列，所以插入也要保持升序。
"""
import collections
import json
import os
import statistics
import struct
import sys

from PIL import Image

sys.path.insert(0, r"_临时\font_port")
from build_mobile_font import RESAMPLE, load_pc_index, MOBILE_DIR   # noqa: E402

FONT_DIR = r"_发布\专属汉化_1.4.5.8.6\汉化源\字体_华文圆体"
REC = 47
TAIL = 11


def load(path):
    d = open(path, "rb").read()
    pages = d[0]
    count = struct.unpack_from("<i", d, 1)[0]
    recs = []
    off = 5
    for _ in range(count):
        x, y, w, h, z1, yoff, xadv, z2 = struct.unpack_from("<8i", d, off)
        code = struct.unpack_from("<H", d, off + 32)[0]
        xoff, gw, right = struct.unpack_from("<3f", d, off + 34)
        page = d[off + 46]
        recs.append(dict(code=code, x=x, y=y, w=w, h=h, z1=z1, yoff=yoff, xadv=xadv,
                         z2=z2, xoff=xoff, gw=gw, right=right, page=page))
        off += REC
    tail = d[off:off + TAIL]
    return pages, recs, tail


def pack_rec(g):
    return (struct.pack("<8i", g["x"], g["y"], g["w"], g["h"], g["z1"], g["yoff"],
                        g["xadv"], g["z2"])
            + struct.pack("<H", g["code"])
            + struct.pack("<3f", g["xoff"], g["gw"], g["right"])
            + bytes([g["page"]]))


def find_free(img, boxes, need, step=2):
    """在页面上找一块 need×need 的空白（避开已有字形框）。"""
    a = img.getchannel("A")
    w, h = img.size
    for y in range(0, h - need, step):
        for x in range(0, w - need, step):
            rect = (x, y, x + need, y + need)
            if any(not (rect[2] <= b[0] or rect[0] >= b[2] or rect[3] <= b[1] or rect[1] >= b[3])
                   for b in boxes):
                continue
            if a.crop(rect).getbbox() is None:
                return x, y
    return None


def main():
    font = sys.argv[1]
    chars = sys.argv[2]
    global FONT_DIR
    if "--dir" in sys.argv:
        FONT_DIR = sys.argv[sys.argv.index("--dir") + 1]

    txt_path = os.path.join(FONT_DIR, font + ".txt")
    pages, recs, tail = load(txt_path)
    have = {g["code"] for g in recs}
    cjk = [g for g in recs if 0x4E00 <= g["code"] <= 0x9FFF and g["w"] > 0]
    adv = collections.Counter(g["xadv"] for g in cjk).most_common(1)[0][0]
    yoff = collections.Counter(g["yoff"] for g in cjk).most_common(1)[0][0]
    xoff = statistics.median([g["xoff"] for g in cjk])
    med_h = int(statistics.median([g["h"] for g in cjk]))
    print(f"== {font}: {len(recs)} 字形，{pages} 页；汉字度量 字距={adv} yoff={yoff} xoff={xoff}")
    print(f"   本字体汉字常见高度 {med_h}（补进来的字按这个高度做）")

    get_pc, _ = load_pc_index("Death_Text")          # 用大字源更清晰
    imgs = {p: Image.open(os.path.join(FONT_DIR, f"{font}_{p}.png")).convert("RGBA")
            for p in range(pages)}
    boxes = {p: [(g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"])
                 for g in recs if g["page"] == p] for p in range(pages)}

    added = []
    for ch in chars:
        code = ord(ch)
        if code in have:
            print(f"   {ch!r} 已经在字体里，跳过")
            continue
        src = get_pc(ch)
        if src is None:
            print(f"   ★ {ch!r} 源字体里也没有，跳过")
            continue
        bb = src.getchannel("A").getbbox()
        if bb:
            src = src.crop(bb)
        # 目标尺寸：跟这个字体里其它汉字一致（不是源字体的大小）
        s = med_h / src.height
        nw, nh = max(1, round(src.width * s)), max(1, round(src.height * s))
        glyph = src.resize((nw, nh), Image.BILINEAR)
        placed = None
        for p in range(pages):
            spot = find_free(imgs[p], boxes[p], max(nw, nh) + 2)
            if spot:
                x, y = spot
                imgs[p].alpha_composite(glyph, (x, y))
                boxes[p].append((x, y, x + nw, y + nh))
                placed = (p, x, y)
                break
        if not placed:
            print(f"   ★ {ch!r} 找不到空位")
            continue
        p, x, y = placed
        recs.append(dict(code=code, x=x, y=y, w=nw, h=nh, z1=0, yoff=yoff, xadv=adv,
                         z2=0, xoff=xoff, gw=float(nw), right=adv - nw - xoff, page=p))
        print(f"   {ch!r} 补到页 {p} ({x},{y}) 尺寸 {nw}x{nh} 字距 {adv}")
        added.append(ch)

    if not added:
        print("没有新增。")
        return
    recs.sort(key=lambda g: g["code"])
    data = bytes([pages]) + struct.pack("<i", len(recs)) + b"".join(pack_rec(g) for g in recs) + tail
    open(txt_path, "wb").write(data)
    for p, img in imgs.items():
        img.save(os.path.join(FONT_DIR, f"{font}_{p}.png"))
    print(f"已写回 {font}：字形 {len(recs)} 个（新增 {len(added)}）")


if __name__ == "__main__":
    main()
