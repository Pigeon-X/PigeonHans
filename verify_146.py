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


def verify(base, apk):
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
        lang = parse(tb["zh-Hans"])
        mobile = parse(tb["zh-Hans.Mobile"])
        items = parse(tb["zh-Hans.Items"])
        check(lang["Language"]["English"] == "流光鸽子汉化v0.1.1", "Language credit is not v0.1.1")
        check(mobile["Mobile"]["CrossplayDescriptionOn"] == "玩家可在任意平台通过局域网加入此会话。", "New CrossplayDescriptionOn meaning lost")
        check("Acorn" in items["ItemTooltip"], "Custom Acorn tooltip lost")
        check("OldStyleParkourBook" in items["ItemTooltip"], "Missing Parkour Book tooltip")

        changed = {(obj.assets_file.name, obj.path_id) for name, _, obj, _ in original.text_assets()
                   if name in FONTS or loc.culture_of(name) in ("zh-Hans", "en-US")}
        used = set()
        for n in ta:
            if loc.culture_of(n) != "zh-Hans":
                continue
            en = "en-US" + n[len("zh-Hans"):]
            filename = (n[len("zh-Hans"):].lstrip(".") or "Base") + ".json"
            final = flat(parse(tb[n]))
            required = flat(parse(ta[en]))
            check(tb[n] == tb[en], f"{n}: language slots differ")
            check(final == flat(parse((SOURCE / filename).read_bytes())), f"{n}: differs from current source")
            check(final.keys() >= required.keys() | flat(parse(ta[n])).keys(), f"{n}: missing keys")
            check(all(k in final and sorted(TOKEN.findall(v)) == sorted(TOKEN.findall(final[k]))
                      for k, v in required.items()), f"{n}: changed format arguments")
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
        assert all(aobjs[k].get_raw_data() == bobjs[k].get_raw_data() for k in aobjs.keys() - changed)
        if failures:
            raise AssertionError("\n".join(failures))
        print(f"Untouched APK members: {len(assets)}; untouched Unity objects: {len(aobjs.keys() - changed)}")
        with open(apk, "rb") as f:
            print(f"APK sha256: {file_digest(f, 'sha256').hexdigest().upper()}")
    finally:
        original.close()
        patched.close()


if __name__ == "__main__":
    verify(*sys.argv[1:])
