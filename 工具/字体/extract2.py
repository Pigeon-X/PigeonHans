"""按确认后的布局提取 Terraria 字体：每个成员前有 1 字节类型索引。
    [02]Texture2D  [03]List<Rectangle>字形  [03]cropping  [05]List<char>  [07]List<Vector3>kerning
输出：{font}_subsets.json + 每个子集的 .dds（Dxt3，交给 PIL 转 PNG）
"""
import json
import os
import struct
import sys


def r7(data, pos):
    v, shift = 0, 0
    while True:
        b = data[pos]
        pos += 1
        v |= (b & 0x7F) << shift
        if not (b & 0x80):
            return v, pos
        shift += 7


def object_start(data):
    pos = 0
    n, pos = r7(data, pos)
    for _ in range(n):
        ln, pos = r7(data, pos)
        pos += ln + 4
    _, pos = r7(data, pos)
    return pos


def try_subset(data, off, end):
    """从 off 试读一个子集，成功返回 (dict, 新偏移)。"""
    if off + 24 > end or data[off] != 0x02:
        return None
    fmt, w, h, mips = struct.unpack_from("<4i", data, off + 1)
    if not (0 <= fmt <= 30 and 16 <= w <= 8192 and 16 <= h <= 8192 and 1 <= mips <= 16):
        return None
    size = struct.unpack_from("<I", data, off + 17)[0]
    tdata = off + 21
    if not (1000 < size < 60_000_000) or tdata + size > end:
        return None
    p = tdata + size

    def read_rects(p):
        if p + 5 > end or data[p] != 0x03:
            return None, p
        n = struct.unpack_from("<i", data, p + 1)[0]
        if not (1 <= n <= 20000) or p + 5 + n * 16 > end:
            return None, p
        vals = struct.unpack_from(f"<{n*4}i", data, p + 5)
        return (n, vals), p + 5 + n * 16

    g, p = read_rects(p)
    if not g:
        return None
    n, grects = g
    ok = sum(1 for i in range(n)
             if -8 <= grects[i*4] < w + 8 and -8 <= grects[i*4+1] < h + 8
             and 0 < grects[i*4+2] <= w and 0 < grects[i*4+3] <= h)
    if ok < n * 0.97:
        return None
    c, p = read_rects(p)
    if not c or c[0] != n:
        return None
    crops = c[1]

    if p + 5 > end or data[p] != 0x05:
        return None
    cn = struct.unpack_from("<i", data, p + 1)[0]
    p += 5
    chars = []
    for _ in range(cn):
        b = data[p]
        if b < 0x80:
            chars.append(chr(b)); p += 1
        elif b >= 0xF0:
            chars.append(data[p:p+4].decode("utf-8", "replace")); p += 4
        elif b >= 0xE0:
            chars.append(data[p:p+3].decode("utf-8", "replace")); p += 3
        else:
            chars.append(data[p:p+2].decode("utf-8", "replace")); p += 2

    if p + 5 > end or data[p] != 0x07:
        return None
    kn = struct.unpack_from("<i", data, p + 1)[0]
    p += 5
    kern = struct.unpack_from(f"<{kn*3}f", data, p)
    p += kn * 12

    return dict(off=off, fmt=fmt, w=w, h=h, mips=mips, size=size, tdata=tdata,
                count=n, chars=chars, grects=grects, crops=crops, kern=list(kern),
                end=p), p


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "Combat_Text"
    base = r"_临时\font_port\dump"
    raw = open(os.path.join(base, name + "_raw.bin"), "rb").read()
    end = len(raw)
    start = object_start(raw)

    subs = []
    off = start
    while off < end - 32:
        got = try_subset(raw, off, end)
        if got:
            s, off = got
            subs.append(s)
            continue
        off += 1
    print(f"{name}: 对象起点 {start}，子集 {len(subs)} 个")

    total = 0
    for i, s in enumerate(subs):
        total += s["count"]
        if i < 6 or i == len(subs) - 1:
            print(f"  子集 {i:3} @{s['off']:9} {s['w']}x{s['h']} fmt={s['fmt']} "
                  f"{s['size']}B  字形 {s['count']}  字符 {len(s['chars'])}  "
                  f"首字符={''.join(s['chars'][:14])!r}")

    out = []
    for i, s in enumerate(subs):
        dds = os.path.join(base, f"{name}_s{i:03}.dds")
        with open(dds, "wb") as f:
            f.write(make_dds(raw[s["tdata"]:s["tdata"] + s["size"]], s["fmt"], s["w"], s["h"]))
        out.append(dict(index=i, fmt=s["fmt"], w=s["w"], h=s["h"],
                        dds=os.path.basename(dds), count=s["count"],
                        glyphs=[dict(char=s["chars"][j] if j < len(s["chars"]) else "",
                                     code=ord(s["chars"][j]) if j < len(s["chars"]) else 0,
                                     x=s["grects"][j*4], y=s["grects"][j*4+1],
                                     w=s["grects"][j*4+2], h=s["grects"][j*4+3])
                                for j in range(s["count"])]))
    with open(os.path.join(base, name + "_subsets.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"  合计字形 {total}，纹理已写出为 .dds（共 {len(out)} 个）")


def make_dds(data, fmt, w, h):
    """给 DXT1/3/5 或 RGBA 数据套 DDS 头，方便 PIL 直接读。"""
    fourcc = {4: b"DXT1", 5: b"DXT3", 6: b"DXT5"}.get(fmt)
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000
    hdr = bytearray(128)
    hdr[0:4] = b"DDS "
    struct.pack_into("<I", hdr, 4, 124)
    struct.pack_into("<I", hdr, 8, flags | 0x80000 if fourcc else flags)
    struct.pack_into("<I", hdr, 12, h)
    struct.pack_into("<I", hdr, 16, w)
    struct.pack_into("<I", hdr, 20, w * h * (4 if not fourcc else 1))
    struct.pack_into("<I", hdr, 28, 1)
    struct.pack_into("<I", hdr, 76, 32)
    struct.pack_into("<I", hdr, 80, 0x4)
    if fourcc:
        hdr[84:88] = fourcc
        struct.pack_into("<I", hdr, 108, 0x1 | 0x2 | 0x4)
    else:
        struct.pack_into("<I", hdr, 88, 32)
        struct.pack_into("<I", hdr, 92, 0x00FF0000)
        struct.pack_into("<I", hdr, 96, 0x0000FF00)
        struct.pack_into("<I", hdr, 100, 0x000000FF)
        struct.pack_into("<I", hdr, 104, 0xFF000000)
        struct.pack_into("<I", hdr, 108, 0x1000)
    return bytes(hdr) + data


if __name__ == "__main__":
    main()
