#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把汉化源里「悠然」留下的署名/广告行换成个人署名（默认 流光鸽子汉化）。

用法（在本目录的上一级，也就是 专属汉化_1.4.5.8.6\\ 里执行）：

    :: 只检查，不改文件
    python 工具\\署名替换.py --check

    :: 应用替换（原地改 汉化源\\*.json）
    python 工具\\署名替换.py

    :: 应用替换，并顺手生成打包用的 flat 目录（zh-Hans.* + en-US.*）
    python 工具\\署名替换.py --flat "输出\\_trans_flat"

文案表在 工具\\署名表.json，改文案只改那里。

实现说明：全程按字节做字符串替换，不重新序列化 JSON，
所以原有的缩进、尾逗号、键顺序一个字节都不会动。
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "汉化源")
TABLE = os.path.join(HERE, "署名表.json")

# 替换完成后，这些词不应该再出现在汉化源里
FORBIDDEN = ["悠然", "皮皮蛙"]


def load_table():
    with open(TABLE, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def stem_of(name):
    return name[:-5]


def flat_names(json_name):
    """汉化源里的文件名 -> [(输出文件名, 语言槽)]。Base.json 是主文件。"""
    stem = stem_of(json_name)
    if stem.lower() == "base":
        return [("zh-Hans.json", "zh-Hans"), ("en-US.json", "en-US")]
    return [
        (f"zh-Hans.{stem}.json", "zh-Hans"),
        (f"en-US.{stem}.json", "en-US"),
    ]


def apply_table(check_only, flat_dir):
    table = load_table()
    sign = table["署名"]
    print(f"署名：{sign}    文案表：{os.path.relpath(TABLE, ROOT)}")
    print()

    by_file = {}
    for item in table["替换"]:
        by_file.setdefault(item["文件"], []).append(item)

    total_done = total_skip = 0

    for json_name, items in by_file.items():
        path = os.path.join(SRC, json_name)
        if not os.path.exists(path):
            print(f"[跳过] 找不到 {json_name}")
            continue
        with open(path, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8")

        print(f"== {json_name}")
        changed = False
        problems = []
        for item in items:
            new, want = item["替换成"], item.get("期望", 1)
            # 「查找」可以是字符串，也可以是候选列表（历史值），命中任意一个都算
            old = None
            for cand in ([item["查找"]] if isinstance(item["查找"], str) else item["查找"]):
                if text.count(cand) == want:
                    old = cand
                    break
            if old is None:
                old = item["查找"] if isinstance(item["查找"], str) else item["查找"][0]
            got = text.count(old)
            if got == want:
                text = text.replace(old, new)   # 内存里就替换掉，顺序才说得通
                if check_only:
                    print(f"   [待改] {old!r} -> {new!r}")
                else:
                    changed = True
                    print(f"   [已改] {old!r} -> {new!r}")
                total_done += 1
            elif got == 0 and new in text:
                print(f"   [已是] {new!r}（之前改过了）")
                total_skip += 1
            else:
                problems.append((old, want, got))

        for old, want, got in problems:
            print(f"   [异常] 期望 {want} 处 {old!r}，实际 {got} 处")
        if problems and not check_only:
            print(f"   -> {json_name} 有异常，未写回")
            continue
        if changed and not check_only:
            with open(path, "wb") as f:
                f.write(text.encode("utf-8"))
            print(f"   -> 已写回 {json_name}")
        print()

    if not check_only:
        print(f"改动 {total_done} 处，{total_skip} 处本来就是新的。")
    else:
        print(f"待改 {total_done} 处，{total_skip} 处已是新的。")
        print("（检查模式不改文件，下面的残留检查跳过；应用后会自动查一遍）")
        return True

    if flat_dir and not check_only:
        make_flat(flat_dir)

    return check_residue()


def make_flat(flat_dir):
    """生成直接可打包的 flat 目录：zh-Hans.* 与 en-US.* 两份内容一样。"""
    flat_dir = os.path.abspath(flat_dir)
    os.makedirs(flat_dir, exist_ok=True)
    names = sorted(f for f in os.listdir(SRC) if f.endswith(".json"))
    count = 0
    for name in names:
        with open(os.path.join(SRC, name), "rb") as f:
            raw = f.read()
        for out_name, _culture in flat_names(name):
            with open(os.path.join(flat_dir, out_name), "wb") as f:
                f.write(raw)
            count += 1
    print()
    print(f"flat 目录已生成：{flat_dir}")
    print(f"  共 {count} 个文件（{len(names)} 个分组 × 2 个语言槽：简体 + 英文）")


def check_residue():
    """确认汉化源里再没有悠然/皮皮蛙的署名。"""
    print()
    left = []
    for name in sorted(f for f in os.listdir(SRC) if f.endswith(".json")):
        with open(os.path.join(SRC, name), "rb") as f:
            text = f.read().decode("utf-8")
        for word in FORBIDDEN:
            n = text.count(word)
            if n:
                left.append(f"{name}: {word} × {n}")
    if left:
        print("还有残留：")
        for line in left:
            print(f"   {line}")
        return False
    print("自检：汉化源里已经没有「悠然 / 皮皮蛙」了。")
    return True


def main():
    ap = argparse.ArgumentParser(description="流光鸽子汉化 —— 署名替换")
    ap.add_argument("--check", action="store_true", help="只检查，不改文件")
    ap.add_argument("--flat", metavar="目录", help="顺手生成打包用的 flat 目录")
    args = ap.parse_args()

    ok = apply_table(args.check, args.flat)
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
