import argparse
from hashlib import file_digest
import json
import re
from pathlib import Path
import struct
import sys
import unicodedata
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source_1.4.6"
sys.path.insert(0, str(HERE / "工具"))
import loc_tool as loc

FONT = struct.Struct("<8iH3fB")
FONTS = ("Mouse_Text", "Death_Text", "Item_Stack", "Combat_Text", "Combat_Crit")
SIGNATURE = (".RSA", ".DSA", ".EC", ".SF", ".MF")
TOKEN = re.compile(r"\{[^{}]+\}|<(?!(?:player|words|pass|number)>)[a-z][\w-]*>")
TRAILING = re.compile(r'"(?:[^"\\]|\\.)*"|,\s*(?=[}\]])')
# 扩展物品说明使用底包中已有的按键图标和通用提示引用。
EXTENDED_TOOLTIP_TOKENS = {
    ("ItemTooltip", "DrillContainmentUnit"): ["<fire>", "<interact>"],
    ("ItemTooltip", "ClosedVoidBag"): ["<openitem>", "{$CommonItemTooltip.PersonalStorage}"],
    ("ItemTooltip", "VoidLens"): ["<closeitem>", "{$CommonItemTooltip.PersonalStorage}"],
}


def parse(raw):
    return json.loads(TRAILING.sub(lambda m: m[0] if m[0][0] == '"' else '', raw.decode("utf-8-sig")))


def glyphs(raw):
    pages, count = struct.unpack_from("<BI", raw)
    assert len(raw) == 5 + FONT.size * count + 11
    rows = {row[8]: row for row in FONT.iter_unpack(raw[5:-11])}
    assert len(rows) == count and all(row[-1] < pages for row in rows.values())
    return rows


def texture_name(font, page):
    return f"{font}_{page + 1}_A"


def glyph_alpha(pages, row):
    x, y, w, h = row[:4]
    image = pages[row[-1]]
    assert min(x, y, w, h) >= 0 and x + w <= image.width and y + h <= image.height
    return image.crop((x, y, x + w, y + h))


def flat(groups):
    return {(g, k): v for g, group in groups.items() for k, v in group.items()}


def verify(base, apk, android_overlay=None):
    failures = []
    def check(condition, message):
        if not condition:
            failures.append(message)

    with ZipFile(base) as a, ZipFile(apk) as b:
        entry = loc.find_bundle_entry(a)
        def keep(n):
            return n != entry and not (n.startswith("META-INF/") and n.upper().endswith(SIGNATURE))
        assets = {n for n in a.namelist() if keep(n)}
        assert len(b.namelist()) == len(set(b.namelist())) and b.testzip() is None
        assert assets == {n for n in b.namelist() if keep(n)}
        assert all(a.read(n) == b.read(n) for n in assets)
        original, patched = loc.Bundle(a.read(entry)), loc.Bundle(b.read(entry))
    try:
        ta = {n: raw for n, raw, *_ in original.text_assets()}
        tb = {n: raw for n, raw, *_ in patched.text_assets()}
        zb = patched.texture_assets()
        overlay_names = set()
        if android_overlay is not None:
            overlay = loc._collect_translation_files(android_overlay)
            check(bool(overlay), f"{android_overlay}: no overlay JSON files")
            for name, (_, raw) in overlay.items():
                check(name in ta, f"{name}: no matching base asset")
                check(tb.get(name) == raw, f"{name}: differs from Android overlay")
                overlay_names.add(name)
        changed = {(obj.assets_file.name, obj.path_id) for name, _, obj, _ in original.text_assets()
                   if name in FONTS or name in overlay_names or loc.culture_of(name) in ("zh-Hans", "en-US")}
        used = set()
        for n in ta:
            if loc.culture_of(n) != "zh-Hans":
                continue
            suffix = n[len("zh-Hans"):]
            en = "en-US" + suffix
            filename = (suffix.lstrip(".") or "Base") + ".json"
            final = flat(parse(tb[n]))
            required = flat(parse(ta[en]))
            fallback = flat(parse(ta["zh-Hant" + suffix])) if "zh-Hant" + suffix in ta else {}
            check(tb[n] == tb[en], f"{n}: language slots differ")
            check(tb[n] == (SOURCE / filename).read_bytes(), f"{n}: differs from current source")
            check(final.keys() >= required.keys() | flat(parse(ta[n])).keys(), f"{n}: missing keys")
            for key, value in required.items():
                if key not in final:
                    continue
                actual = sorted(TOKEN.findall(final[key]))
                if actual == sorted(TOKEN.findall(value)):
                    continue
                if key in fallback and actual == sorted(TOKEN.findall(fallback[key])):
                    continue
                expected = EXTENDED_TOOLTIP_TOKENS.get(key) if suffix == ".Items" else None
                check(actual == expected, f"{n}: changed format arguments for {'.'.join(key)}")
            used.update("".join(final.values()))

        for font in FONTS:
            src = SOURCE / "字体"
            raw = (src / f"{font}.txt").read_bytes()
            native, final = map(glyphs, (ta[font], tb[font]))
            check(tb[font] == raw, f"{font}: glyph map differs from current source")
            check(final.keys() >= native.keys(), f"{font}: missing native glyphs")
            bp = [zb[texture_name(font, i)][1].image.getchannel("A") for i in range(tb[font][0])]
            for i, page in enumerate(bp):
                with Image.open(src / f"{font}_{i}.png") as image:
                    alpha = image.convert("RGBA").getchannel("A")
                check(page.size == alpha.size and page.tobytes() == alpha.tobytes(),
                      f"{font}: page {i} differs from current source")
            if font in ("Mouse_Text", "Death_Text"):
                missing = ''.join(sorted(c for c in used if not c.isspace() and ord(c) not in final))
                check(not missing, f"{font}: untranslated glyphs {missing!r}")
                blank = ''.join(sorted(c for c in used if unicodedata.category(c)[0] not in "CZ"
                                       and ord(c) in final and not glyph_alpha(bp, final[ord(c)]).getbbox()))
                check(not blank, f"{font}: blank printable glyphs {blank!r}")
            for i in range(tb[font][0]):
                obj, tex = zb[texture_name(font, i)]
                assert tex.m_TextureFormat == 1 and tex.m_MipCount == 1
                changed.add((obj.assets_file.name, obj.path_id))
            print(f"{font}: {len(final)} glyphs, {tb[font][0]} pages")
        aobjs = {(o.assets_file.name, o.path_id): o for o in original.env.objects}
        bobjs = {(o.assets_file.name, o.path_id): o for o in patched.env.objects}
        assert aobjs.keys() == bobjs.keys()
        for k in aobjs.keys() - changed:
            assert aobjs[k].get_raw_data() == bobjs[k].get_raw_data(), f"Unexpected Unity object change: {k}"
        if failures:
            raise AssertionError("\n".join(failures))
        print(f"Untouched package members: {len(assets)}; untouched Unity objects: {len(aobjs.keys() - changed)}")
        with open(apk, "rb") as f:
            print(f"Package sha256: {file_digest(f, 'sha256').hexdigest().upper()}")
    finally:
        original.close()
        patched.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="校验 Terraria 汉化资源和游戏原始内容")
    parser.add_argument("base", type=Path, help="原版 APK 或 IPA")
    parser.add_argument("package", type=Path, help="汉化 APK 或 IPA")
    parser.add_argument("--android-overlay", type=Path, help="Android 专用文本资源目录")
    args = parser.parse_args()
    if args.android_overlay and args.package.suffix.lower() != ".apk":
        parser.error("--android-overlay 仅适用于 APK")
    verify(args.base, args.package, args.android_overlay)
