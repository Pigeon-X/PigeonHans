#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从参考汉化包（参考汉化/）里并入我们缺的内容。

目前并入的是 **Potralia 个人汉化**（PC 语言包）里给画作补的艺术背景注解，
以及世界名生成器的一个改法。只并入下面列出的这些 key，别的一律不动。

用法（在 专属汉化_1.4.5.8.6\\ 里执行）：

    python 工具\\并入参考汉化.py --check    # 只看会改什么
    python 工具\\并入参考汉化.py            # 应用（幂等，改过会跳过）

为什么单独一条脚本：这些内容**不是我们翻的**，是可追溯的外来译文，
所以单独放，方便以后核对/回退（参考包本身也在 参考汉化\\ 里）。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF_DIR = os.path.join(ROOT, "参考汉化", "Potralia_个人汉化")

# (我们的文件, 参考包文件, key 路径, 清理规则说明)
ITEMS_KEYS = [
    "TheScreamer", "GoblinsPlayingPoker", "ThePersistencyofEyes",
    "UnicornCrossingtheHallows", "GreatWave", "StarryNight", "FatherofSomeone",
    "TheCreationoftheGuide", "TheMerchant", "CrownoDevoursHisLunch",
    "JackingSkeletron", "PaintingCastleMarsberg", "PaintingTheTruthIsUpThere",
    "PaintingAcorns", "PaintingSnowfellas", "Nevermore", "GhostManifestation",
    "WickedUndead", "DarkSideHallow", "TerraBladeChronicles", "Eyezorhead",
    "LoveisintheTrashSlot", "Fangs", "HailtotheKing", "CouchGag", "TheDuke",
    "KiteCrawltipede", "TombCrawlerBanner",
]
BASE_KEYS = ["RandomWorldName_Composition/8"]


def walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{prefix}/{k}" if prefix else str(k))
    elif isinstance(obj, str):
        yield prefix, obj


def cleanup(tooltip_key, value):
    """修掉参考包里明显的手误。"""
    if tooltip_key == "ItemTooltip/PaintingAcorns":
        value = value.replace("。”,", "。”")          # 结尾多出来的逗号
        value = value.rstrip(",。") + "。”" if not value.endswith("”") else value
    if tooltip_key == "ItemTooltip/LoveisintheTrashSlot":
        value = value.replace("“\n", "“")             # 引号后多余的换行
    return value


def escape_for_json(s):
    """把字符串转成要写进 JSON 文件的转义形式（保留中文原样）。"""
    out = s.replace("\\", "\\\\").replace('"', '\\"')
    return out.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def replace_value(raw, key_name, old_value, new_value):
    """按「key 名 + 原值」精确替换，其余字节不动。

    只用 key 名不行——同一个 key 名会在 ItemName / ItemTooltip 两个分类里各出现一次。
    """
    old_escaped = escape_for_json(old_value)
    pat = re.compile(r'("' + re.escape(key_name) + r'"\s*:\s*")'
                     + re.escape(old_escaped) + r'(")')
    m = pat.search(raw)
    if not m:
        return raw, None
    return raw[:m.start()] + m.group(1) + escape_for_json(new_value) + m.group(2) + raw[m.end():], old_value


def main():
    ap = argparse.ArgumentParser(description="并入参考汉化的内容")
    ap.add_argument("--check", action="store_true", help="只报告，不改文件")
    args = ap.parse_args()

    if not os.path.isdir(REF_DIR):
        sys.exit(f"找不到参考包目录：{REF_DIR}")

    ref_items = dict(walk(json.load(open(os.path.join(REF_DIR, "Items.json"),
                                        encoding="utf-8-sig"))))
    ref_main = dict(walk(json.load(open(os.path.join(REF_DIR, "Main.json"),
                                       encoding="utf-8-sig"))))

    jobs = []      # (我们的文件, json里的key路径, 参考值)
    for name in ITEMS_KEYS:
        k = "ItemTooltip/" + name
        if k in ref_items:
            jobs.append(("Items.json", name, k, cleanup(k, ref_items[k])))
    for k in BASE_KEYS:
        if k in ref_main:
            jobs.append(("Base.json", k.rsplit("/", 1)[-1], k, ref_main[k]))

    files = {}
    done = skip = 0
    for fname, key_name, full_key, new_value in jobs:
        path = os.path.join(ROOT, "汉化源", fname)
        if fname not in files:
            files[fname] = open(path, "rb").read().decode("utf-8")
        raw = files[fname]
        # 已经是参考值了？
        cur = dict(walk(json.loads(raw)))
        if cur.get(full_key) == new_value:
            skip += 1
            continue
        new_raw, old = replace_value(raw, key_name, cur.get(full_key, ""), new_value)
        if old is None:
            print(f"  ★ 找不到 key: {fname} -> {full_key}")
            continue
        print(f"  [{fname}] {full_key}")
        print(f"      原来: {json.loads('\"' + old + '\"')[:56]!r}")
        print(f"      并入: {new_value[:56]!r}")
        if not args.check:
            files[fname] = new_raw
        done += 1

    print(f"\n并入 {done} 条，已是新值 {skip} 条")
    if args.check:
        print("（--check 模式，没有写文件）")
        return 0

    for fname, raw in files.items():
        json.loads(raw)                                  # 先确认改完还能解析
        with open(os.path.join(ROOT, "汉化源", fname), "wb") as f:
            f.write(raw.encode("utf-8"))
        print(f"  已写回 {fname}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
