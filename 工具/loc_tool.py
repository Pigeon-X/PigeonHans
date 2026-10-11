#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Terraria 汉化工具（同时支持 APK 与 IPA）
============================================

Terraria 手机版（安卓 APK / iOS IPA）的中文文本都存在同一个地方：
    容器里的  Data/data.unity3d  （UnityFS 资源包）
里面是一堆 TextAsset，按“语言.分组”命名，例如：
    zh-Hans            zh-Hans.Items     zh-Hans.Mobile
    zh-Hans.NPCs       zh-Hans.Town      zh-Hant.*   en-US.*  ...

本工具做的事：
    export  把指定语言的文本导出成可直接编辑的 .json 文件
    import  把编辑好的 .json 重新塞回 data.unity3d，并重新打包成 APK / IPA
    list    查看某个包里有哪些语言、各有多少文本

因为 APK 和 IPA 的文本是同一套命名，所以一份汉化文件可以同时用于两种格式。

用法示例：
    # 1) 从 iOS 包导出官方简体中文
    python loc_tool.py export --ipa "Terraria iOS.ipa" --out zh_trans

    # 2) 编辑 zh_trans 里的 .json（可以用任意文本编辑器）

    # 3) 把汉化写回 iOS 包
    python loc_tool.py import --ipa "Terraria iOS.ipa" --trans zh_trans --out "Terraria iOS 汉化.ipa"

    # 4) 同一份汉化写回安卓包
    python loc_tool.py import --apk "Terraria.apk" --trans zh_trans --out "Terraria 汉化.apk"

    # 一步同时处理两种格式
    python loc_tool.py import --apk a.apk --ipa b.ipa --trans zh_trans --outdir out

注意：改完的 APK / IPA 都失去了原签名，安装前需要重新签名
      （APK: apksigner / MT管理器；IPA: Sideloadly / AltStore / TrollStore）。
"""

import argparse
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    import UnityPy
except ImportError:
    sys.stderr.write(
        "缺少依赖 UnityPy。请先运行：pip install UnityPy\n"
        "（仓库里带了 环境安装.bat，可直接双击）\n"
    )
    sys.exit(2)


APK_BUNDLE_NAMES = [
    "assets/bin/Data/data.unity3d",
    "assets/bin/Data/data.unity3d",  # 大小写容错见 find_bundle_entry
]
IPA_BUNDLE_SUFFIX = "Data/data.unity3d"
DEFAULT_CULTURE = "zh-Hans"
BUNDLE_BASENAME = "data.unity3d"


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def log(msg):
    print(msg, flush=True)


def warn(msg):
    sys.stderr.write("警告: " + msg + "\n")


def die(msg, code=1):
    sys.stderr.write("错误: " + msg + "\n")
    sys.exit(code)


def _norm(name):
    return name.replace("\\", "/")


def find_bundle_entry(zf):
    """在 zip（APK/IPA）里找出 data.unity3d 的条目名。"""
    names = [_norm(n) for n in zf.namelist()]
    lowered = {n.lower(): n for n in names}

    for cand in APK_BUNDLE_NAMES:
        if cand in names:
            return cand
        if cand.lower() in lowered:
            return lowered[cand.lower()]

    hits = [n for n in names if n.startswith("Payload/") and n.endswith(IPA_BUNDLE_SUFFIX)]
    if hits:
        return hits[0]

    hits = [n for n in names if n.endswith("data.unity3d")]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        die("包里找到多个 data.unity3d，无法确定要改哪个：" + ", ".join(hits))
    die("没有在这个包里找到 data.unity3d，可能不是 Terraria 的包。")


def read_zip_entry(zf, name):
    with zf.open(name) as f:
        return f.read()


class Bundle:
    """把一个 data.unity3d 读到临时目录里操作，改完再取回字节。"""

    def __init__(self, data: bytes):
        self._tmpdir = tempfile.mkdtemp(prefix="loc_tool_")
        self.path = os.path.join(self._tmpdir, BUNDLE_BASENAME)
        with open(self.path, "wb") as f:
            f.write(data)
        self.env = UnityPy.load(self.path)

    def text_assets(self):
        """返回 [(名称, 原始字节), ...]"""
        out = []
        for obj in self.env.objects:
            if obj.type.name != "TextAsset":
                continue
            d = obj.read()
            name = getattr(d, "m_Name", "") or ""
            script = getattr(d, "m_Script", None)
            if isinstance(script, str):
                data = script.encode("utf-8", "surrogateescape")
            elif script is None:
                data = b""
            else:
                data = bytes(script)
            out.append((name, data, obj, d))
        return out

    def texture_assets(self):
        """返回 {Texture2D 名: (obj, data)}"""
        out = {}
        for obj in self.env.objects:
            if obj.type.name != "Texture2D":
                continue
            d = obj.read()
            name = getattr(d, "m_Name", "") or ""
            out[name] = (obj, d)
        return out

    def set_text_asset(self, obj, read_obj, new_bytes):
        text = new_bytes.decode("utf-8", "surrogateescape")
        read_obj.m_Script = text
        read_obj.save()

    def set_texture(self, read_obj, png_bytes):
        from PIL import Image

        img = Image.open(io.BytesIO(png_bytes))
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        read_obj.set_image(img, target_format=read_obj.m_TextureFormat)
        read_obj.save()

    def save(self) -> bytes:
        self.env.save(pack="original", out_path=self._tmpdir)
        with open(self.path, "rb") as f:
            return f.read()

    def close(self):
        shutil.rmtree(self._tmpdir, ignore_errors=True)


# --------------------------------------------------------------------------- #
# zip 重新打包（保留压缩方式；对 STORED 条目做 4 字节对齐，接近 zipalign -p 4）
# --------------------------------------------------------------------------- #
def _alignment_extra(fpos, name_len, align):
    """返回一段 extra 字段，使条目的数据区按 align 对齐。"""
    header = 30
    needed = (align - ((fpos + header + name_len) % align)) % align
    if needed == 0:
        return b""
    if needed < 4:
        needed += align
    # extra 字段格式: [id(2)][size(2)][data(size)]
    size = needed - 4
    return (0x9999).to_bytes(2, "little") + size.to_bytes(2, "little") + b"\x00" * size


def repack_zip(src_path, dst_path, replace_map, strip_signatures=False, align=4):
    zin = zipfile.ZipFile(src_path, "r")
    zout = zipfile.ZipFile(dst_path, "w", allowZip64=True)
    try:
        for info in zin.infolist():
            name = info.filename
            if strip_signatures and name.startswith("META-INF/"):
                upper = name.upper()
                if upper.endswith((".SF", ".RSA", ".DSA", ".EC", ".MF")):
                    continue
            data = replace_map.get(name)
            if data is None:
                data = zin.read(name)

            zi = zipfile.ZipInfo(name, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zi.internal_attr = info.internal_attr
            zi.create_system = info.create_system
            zi.comment = info.comment
            if info.compress_type == zipfile.ZIP_STORED and align:
                fpos = zout.fp.tell()
                zi.extra = _alignment_extra(fpos, len(name.encode("utf-8")), align)
            zout.writestr(zi, data)
    finally:
        zout.close()
        zin.close()


# --------------------------------------------------------------------------- #
# 读 / 写容器
# --------------------------------------------------------------------------- #
def load_bundle_from_container(path):
    """从 APK / IPA / 裸 data.unity3d 读出 bundle 字节，返回 (bytes, entry_name 或 None)"""
    lower = path.lower()
    if lower.endswith((".apk", ".ipa", ".zip")):
        zf = zipfile.ZipFile(path, "r")
        try:
            entry = find_bundle_entry(zf)
            data = read_zip_entry(zf, entry)
        finally:
            zf.close()
        return data, entry
    # 裸包
    with open(path, "rb") as f:
        return f.read(), None


def write_container(src_container, out_path, entry_name, new_bundle_bytes,
                    strip_signatures=False):
    """把新的 bundle 写回容器（或裸文件）。"""
    if entry_name is None:
        with open(out_path, "wb") as f:
            f.write(new_bundle_bytes)
        return
    if src_container is None:
        die("内部错误：缺少源容器。")
    repack_zip(
        src_container,
        out_path,
        replace_map={entry_name: new_bundle_bytes},
        strip_signatures=strip_signatures,
    )


# --------------------------------------------------------------------------- #
# 语言判定 / 文本筛选
# --------------------------------------------------------------------------- #
def is_culture_asset(name):
    """判断 TextAsset 名称是否形如 xx-XX 或 xx-XXX（zh-Hans）开头。"""
    if "." in name:
        head = name.split(".", 1)[0]
    else:
        head = name
    if "-" not in head:
        return False
    a, b = head.split("-", 1)
    return 2 <= len(a) <= 3 and 2 <= len(b) <= 4 and a.isalpha() and b.isalpha()


def culture_of(name):
    return name.split(".", 1)[0] if is_culture_asset(name) else None


def select_assets(assets, cultures=None, want_all=False):
    if want_all:
        return assets
    picked = []
    for item in assets:
        c = culture_of(item[0])
        if c is None:
            continue
        if cultures and c not in cultures:
            continue
        picked.append(item)
    return picked


# --------------------------------------------------------------------------- #
# 命令
# --------------------------------------------------------------------------- #
def resolve_containers(args):
    """把 --apk/--ipa/--bundle/--file 归一化成 [(kind, path), ...]"""
    out = []
    for key in ("apk", "ipa", "bundle", "file"):
        p = getattr(args, key, None)
        if not p:
            continue
        kind = key
        if key == "file":
            low = p.lower()
            if low.endswith(".apk"):
                kind = "apk"
            elif low.endswith(".ipa"):
                kind = "ipa"
            elif low.endswith(".zip"):
                kind = "zip"
            else:
                kind = "bundle"
        out.append((kind, p))
    return out


def cmd_list(args):
    items = resolve_containers(args)
    if len(items) != 1:
        die("list 一次只能查看一个包。")
    _kind, container = items[0]
    data, _ = load_bundle_from_container(container)
    b = Bundle(data)
    try:
        assets = b.text_assets()
        groups = {}
        for name, raw, _o, _d in assets:
            c = culture_of(name)
            if c is None:
                continue
            groups.setdefault(c, []).append((name, len(raw)))
        log(f"资源包：{container}")
        log(f"TextAsset 总数：{len(assets)}，其中语言文本 {sum(len(v) for v in groups.values())} 个")
        for c in sorted(groups):
            files = sorted(groups[c])
            total = sum(n for _x, n in files)
            log(f"  {c:<10} 文件 {len(files):>2} 个，共 {total:>9} 字节")
            log("      " + ", ".join(f"{x.split('.',1)[1] if '.' in x else x}" for x, _ in files))
    finally:
        b.close()


def cmd_export(args):
    items = resolve_containers(args)
    if len(items) != 1:
        die("export 一次只能导出一个包。")
    _kind, container = items[0]
    cultures = args.culture or [DEFAULT_CULTURE]
    data, _ = load_bundle_from_container(container)
    b = Bundle(data)
    try:
        assets = b.text_assets()
        picked = select_assets(assets, cultures=set(cultures), want_all=args.all)
        if not picked:
            die(f"没有找到语言 {cultures} 的文本。用 list 命令看看有哪些语言。")
        os.makedirs(args.out, exist_ok=True)
        for name, raw, _o, _d in picked:
            fn = os.path.join(args.out, name + ".json")
            with open(fn, "wb") as f:
                f.write(raw)
        log(f"已导出 {len(picked)} 个文件到：{args.out}")
        if not args.all:
            log("  （如需连非语言文本一起导出，加 --all）")
    finally:
        b.close()


def _iter_files(trans_dir, recursive):
    if recursive:
        for root, _dirs, files in os.walk(trans_dir):
            for fn in files:
                yield os.path.join(root, fn)
    else:
        for fn in os.listdir(trans_dir):
            p = os.path.join(trans_dir, fn)
            if os.path.isfile(p):
                yield p


def _collect_translation_files(trans_dir, cultures=None, layout="flat", culture=DEFAULT_CULTURE):
    """返回 {TextAsset 名: (文件路径, 字节)}。

    layout="flat"   （默认）文件名去掉 .json 就是 TextAsset 名，例如 zh-Hans.Items.json
    layout="youran" 文件名是分组名，例如 Base.json / Items.json / Town.json，
                    映射成 <culture> / <culture>.Items / <culture>.Town …
                    （这是 Terraria-YouranHans / TerrariaSinicization 仓库的布局）
    """
    mapping = {}
    for path in _iter_files(trans_dir, recursive=(layout == "flat")):
        fn = os.path.basename(path)
        if not fn.lower().endswith(".json"):
            continue
        stem = fn[:-5]
        if layout == "youran":
            group = stem
            name = culture if group.lower() == "base" else f"{culture}.{group}"
        else:
            name = stem
            c = culture_of(name)
            if cultures and (c is None or c not in cultures):
                continue
        with open(path, "rb") as f:
            raw = f.read()
        mapping[name] = (path, raw)
    return mapping


def _validate_json(path, raw):
    # Terraria 的语言文件允许“尾逗号”，标准 json 不允许，这里先去掉再校验。
    text = raw.decode("utf-8-sig", "surrogateescape")
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    try:
        json.loads(text)
    except Exception as e:
        warn(f"{os.path.basename(path)} 不是合法 JSON：{e}（仍会写入）")


def _build_new_bundle(src_data, mapping, strict=True):
    b = Bundle(src_data)
    try:
        assets = {}
        for name, raw, obj, d in b.text_assets():
            assets[name] = (obj, d, raw)
        applied, missing = 0, []
        for name, (path, raw) in sorted(mapping.items()):
            _validate_json(path, raw)
            if name not in assets:
                missing.append(name)
                continue
            obj, d, _old = assets[name]
            b.set_text_asset(obj, d, raw)
            applied += 1
        if missing:
            msg = "以下文本在资源包里找不到同名条目，未写入：" + ", ".join(missing)
            if strict:
                die(msg + "\n（用 --allow-missing 可忽略）")
            warn(msg)
        if applied == 0:
            die("没有任何一条文本被写入，请检查 --trans 目录里的文件名。")
        log(f"已写入 {applied} 个文本文件。")
        return b.save()
    finally:
        b.close()


def cmd_import(args):
    layout = getattr(args, "layout", "flat")
    culture = args.culture[0] if args.culture else DEFAULT_CULTURE
    mapping = _collect_translation_files(
        args.trans,
        cultures=set(args.culture) if args.culture else None,
        layout=layout,
        culture=culture,
    )
    if not mapping:
        die(f"{args.trans} 里没有找到 .json 文本文件。")
    log(f"准备写入 {len(mapping)} 个文本文件：")
    for n in sorted(mapping):
        log("   " + n)

    jobs = resolve_containers(args)
    if not jobs:
        die("请至少指定 --apk / --ipa / --bundle 之一。")

    out_paths = _resolve_outputs(jobs, args.out, args.outdir, suffix="_汉化")

    for kind, src in jobs:
        log("")
        log(f"=== 处理 {kind}: {src} ===")
        src_data, entry = load_bundle_from_container(src)
        new_bundle = _build_new_bundle(src_data, mapping, strict=not args.allow_missing)
        out = out_paths[kind]
        write_container(
            src if entry is not None else None,
            out,
            entry,
            new_bundle,
            strip_signatures=args.strip_signatures,
        )
        log(f"已生成：{out}")

    log("")
    log("完成。注意：输出包没有有效签名，安装前请重新签名。")


# --------------------------------------------------------------------------- #
# 字体替换
# --------------------------------------------------------------------------- #
FONT_PAGE_RE = re.compile(r"^(?P<font>.+)_(?P<idx>\d+)\.png$", re.IGNORECASE)
FONT_SLOT_RE = re.compile(r"^(?P<font>.+)_(?P<idx>\d+)_A$")
FONT_NAMES = ["Death_Text", "Mouse_Text", "Combat_Crit", "Combat_Text", "Item_Stack"]


def _collect_font_files(font_dir, only=None):
    """返回 (txt, pages)：txt={字体: {字体}.txt 路径}，pages={字体: {页号: png 路径}}"""
    txt, pages = {}, {}
    for p in _iter_files(font_dir, recursive=True):
        fn = os.path.basename(p)
        low = fn.lower()
        if low.endswith(".txt"):
            stem = fn[:-4]
            if only and stem not in only:
                continue
            txt[stem] = p
        elif low.endswith(".png"):
            m = FONT_PAGE_RE.match(fn)
            if not m:
                continue
            font = m.group("font")
            if only and font not in only:
                continue
            pages.setdefault(font, {})[int(m.group("idx"))] = p
    return txt, pages


def _resolve_outputs(jobs, out, outdir, suffix="_汉化"):
    if len(jobs) == 1 and out:
        return {jobs[0][0]: out}
    if not outdir:
        die("处理多个包，或未指定 --out 时，必须提供 --outdir。")
    os.makedirs(outdir, exist_ok=True)
    paths = {}
    for kind, src in jobs:
        base = os.path.basename(src)
        stem, ext = os.path.splitext(base)
        paths[kind] = os.path.join(outdir, f"{stem}{suffix}{ext}")
    return paths


def cmd_fonts(args):
    only = set(args.only) if args.only else None
    txt, pages = _collect_font_files(args.fontdir, only)
    fonts = sorted(set(txt) | set(pages))
    if not fonts:
        die(f"{args.fontdir} 里没找到「{{字体}}.txt」或「{{字体}}_0.png」这类文件。")

    log("准备替换的字体：")
    for f in fonts:
        log(f"   {f:<14} 字形数据={'有' if f in txt else '无'}   贴图页={len(pages.get(f, {}))}")

    jobs = resolve_containers(args)
    if not jobs:
        die("请至少指定 --apk / --ipa / --bundle 之一。")
    out_paths = _resolve_outputs(jobs, args.out, args.outdir, suffix="_字体")

    for kind, src in jobs:
        log("")
        log(f"=== 处理 {kind}: {src} ===")
        src_data, entry = load_bundle_from_container(src)
        b = Bundle(src_data)
        try:
            texmap = b.texture_assets()
            tamap = {name: (obj, d) for name, _raw, obj, d in b.text_assets()}
            applied = 0
            for f in fonts:
                if f in txt:
                    if f not in tamap:
                        warn(f"包里没有字体数据 TextAsset「{f}」，跳过。")
                    else:
                        with open(txt[f], "rb") as fh:
                            raw = fh.read()
                        b.set_text_asset(tamap[f][0], tamap[f][1], raw)
                        log(f"   字形数据 {f} <- {os.path.basename(txt[f])}（{len(raw)} 字节）")
                        applied += 1

                font_pages = pages.get(f, {})
                if not font_pages:
                    if f in txt:
                        warn(f"字体「{f}」只给了字形 .txt、没有配套 PNG 页；"
                             f"若页数变了会导致字形错位，请连同同一轮的 PNG 一起提供。")
                    continue
                hit = 0
                for idx in sorted(font_pages):
                    slot = f"{f}_{idx + 1}_A"   # 页面 _0.png -> 槽位 _1_A
                    if slot not in texmap:
                        warn(f"包里没有贴图槽「{slot}」，跳过 {os.path.basename(font_pages[idx])}。")
                        continue
                    with open(font_pages[idx], "rb") as fh:
                        png = fh.read()
                    b.set_texture(texmap[slot][1], png)
                    hit += 1
                log(f"   贴图页 {f}: 替换 {hit}/{len(font_pages)}")
                applied += hit

            if applied == 0:
                die("没有任何内容被替换，请检查字体目录里的文件名。")
            new_bundle = b.save()
        finally:
            b.close()
        out = out_paths[kind]
        write_container(src if entry is not None else None, out, entry, new_bundle,
                        strip_signatures=args.strip_signatures)
        log(f"已生成：{out}")

    log("")
    log("完成。注意：输出包没有有效签名，安装前请重新签名。")


def cmd_fonts_export(args):
    """从包里把字体导成「{字体}.txt + {字体}_N.png」，可直接再喂给 fonts 命令。"""
    items = resolve_containers(args)
    if len(items) != 1:
        die("fonts-export 一次只能导出一个包。")
    kind, container = items[0]
    log(f"=== 导出字体：{kind}: {container} ===")

    src_data, _entry = load_bundle_from_container(container)
    b = Bundle(src_data)
    try:
        assets = b.text_assets()
        tamap = {name: raw for name, raw, _o, _d in assets}
        texmap = b.texture_assets()

        fonts = args.only or [f for f in FONT_NAMES if f in tamap or any(
            m.group("font") == f for m in (FONT_SLOT_RE.match(n) for n in texmap) if m)]
        if not fonts:
            die("包里没找到已知字体。可用 --only 指定字体名。")

        os.makedirs(args.outdir, exist_ok=True)
        for f in fonts:
            raw = tamap.get(f)
            if raw is None:
                warn(f"包里没有字体数据 TextAsset「{f}」。")
            else:
                with open(os.path.join(args.outdir, f + ".txt"), "wb") as fh:
                    fh.write(raw)
                pages = raw[0] if raw else 0
                log(f"   {f}: 字形数据 {len(raw)} 字节（页数 {pages}）")

            slots = {}
            for name, (_obj, d) in texmap.items():
                m = FONT_SLOT_RE.match(name)
                if m and m.group("font") == f:
                    slots[int(m.group("idx"))] = (name, d)
            # 字体数据里写了页数，只用得上前 pages 页；多余的槽位是残留贴图，跳过
            limit = pages if raw else len(slots)
            usable = [i for i in sorted(slots) if i <= limit]
            for idx in usable:
                name, d = slots[idx]
                png_name = f"{f}_{idx - 1}.png"   # 槽位 _N_A -> 页面 _N-1.png
                d.image.save(os.path.join(args.outdir, png_name))
            extra = len(slots) - len(usable)
            log(f"   贴图页 {f}: 导出 {len(usable)} 张"
                + (f"（{slots[min(usable)][1].m_Width}×{slots[min(usable)][1].m_Height}）" if usable else "")
                + (f"，跳过 {extra} 个未被字体数据引用的残留槽" if extra > 0 else ""))
    finally:
        b.close()
    log("")
    log(f"已导出到：{args.outdir}")
    log("接着可以：python loc_tool.py fonts --ipa <目标包> --fontdir "
        f"\"{args.outdir}\" --out <输出包>")


# --------------------------------------------------------------------------- #
def build_parser():
    p = argparse.ArgumentParser(
        prog="loc_tool",
        description="Terraria 汉化工具（APK / IPA 通用）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_container_opts(sp, exclusive=True):
        g = (sp.add_mutually_exclusive_group(required=True) if exclusive
             else sp.add_argument_group("要处理的包（可同时给多个）"))
        g.add_argument("--apk", help="安卓 APK")
        g.add_argument("--ipa", help="iOS IPA")
        g.add_argument("--bundle", help="裸 data.unity3d")
        g.add_argument("--file", help="任意包，按扩展名自动判断（可直接拖拽文件）")

    sp = sub.add_parser("list", help="查看包里有那些语言")
    add_container_opts(sp)
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("export", help="导出语言文本为 .json")
    add_container_opts(sp)
    sp.add_argument("--out", required=True, help="导出目录")
    sp.add_argument("--culture", action="append", help="语言，可多次，默认 zh-Hans")
    sp.add_argument("--all", action="store_true", help="导出所有 TextAsset（含非语言文本）")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("import", help="把 .json 写回并重新打包")
    add_container_opts(sp, exclusive=False)
    sp.add_argument("--trans", required=True, help="汉化目录（含 .json）")
    sp.add_argument("--out", help="单个输出文件路径")
    sp.add_argument("--outdir", help="多个输出时的目录")
    sp.add_argument("--culture", action="append", help="只写入指定语言，可多次")
    sp.add_argument("--layout", choices=("flat", "youran"), default="flat",
                    help="汉化目录布局：flat=文件名即资源名（默认）；"
                         "youran=Base/Game/Items… 分组名（YouranHans / Sinicization 仓库）")
    sp.add_argument("--allow-missing", action="store_true", help="遇到找不到的条目只警告不报错")
    sp.add_argument("--strip-signatures", action="store_true",
                    help="打包 APK 时删掉失效的 META-INF 签名")
    sp.set_defaults(func=cmd_import)

    sp = sub.add_parser("fonts", help="替换字体（字形数据 + 贴图页）")
    add_container_opts(sp, exclusive=False)
    sp.add_argument("--fontdir", required=True,
                    help="字体目录：内含「{字体}.txt」与「{字体}_0.png」{字体}_1.png …")
    sp.add_argument("--only", action="append", help="只替换指定字体，可多次")
    sp.add_argument("--out", help="单个输出文件路径")
    sp.add_argument("--outdir", help="多个输出时的目录")
    sp.add_argument("--strip-signatures", action="store_true",
                    help="打包 APK 时删掉失效的 META-INF 签名")
    sp.set_defaults(func=cmd_fonts)

    sp = sub.add_parser("fonts-export", help="从包里导出字体为 {字体}.txt + {字体}_N.png")
    add_container_opts(sp)
    sp.add_argument("--outdir", required=True, help="导出目录")
    sp.add_argument("--only", action="append", help="只导出指定字体，可多次")
    sp.set_defaults(func=cmd_fonts_export)

    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    args.func(args)
