"""按比例缩放手机版字体的「度量」（x/y 图集位置不动，只缩 宽高/基线偏移/字距/行高）。
缩完之后再用 build_mobile_font.py 重画贴图即可得到更小的字体。
"""
import os
import struct
import sys

REC = 47
TAIL = 11


def scale_font(src_txt, out_txt, factor):
    d = open(src_txt, "rb").read()
    pages = d[0]
    count = struct.unpack_from("<i", d, 1)[0]
    out = bytearray(d[:5])
    off = 5
    for _ in range(count):
        x, y, w, h, z1, yoff, xadv, z2 = struct.unpack_from("<8i", d, off)
        code = struct.unpack_from("<H", d, off + 32)[0]
        xoff, gw, right = struct.unpack_from("<3f", d, off + 34)
        page = d[off + 46]
        nw, nh = max(1, round(w * factor)), max(1, round(h * factor))
        noff = round(yoff * factor)
        nadv = max(nw, round(xadv * factor))
        out += struct.pack("<8i", x, y, nw, nh, z1, noff, nadv, z2)
        out += struct.pack("<H", code)
        out += struct.pack("<3f", xoff * factor, float(nw),
                           max(0.0, nadv - nw - xoff * factor))
        out += bytes([page])
        off += REC
    tail = d[off:off + TAIL]
    lh = struct.unpack_from("<i", tail, 0)[0]
    out += struct.pack("<i", round(lh * factor)) + tail[4:TAIL]
    open(out_txt, "wb").write(bytes(out))
    return count, lh, round(lh * factor)


if __name__ == "__main__":
    src_txt, out_txt, factor = sys.argv[1], sys.argv[2], float(sys.argv[3])
    count, lh0, lh1 = scale_font(src_txt, out_txt, factor)
    print(f"{os.path.basename(src_txt)} × {factor}：{count} 字形，行高 {lh0} → {lh1}")
