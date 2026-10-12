"""汉化质检：漏翻 / 多余 / 占位符错配。

用法:
    python audit.py <汉化源目录> <en 目录> [--culture en-US] [--out 报告.txt]

检查项：
1. 漏翻   —— en 里有、zh 里没有的 key（游戏会回退显示英文/键名）
2. 多余   —— zh 里有、en 里没有的 key（游戏读不到，属于死条目）
3. 占位符 —— {0} {$Ref} {Name} 这类令牌，两边数量/名字对不上会串位或报错
4. 空白   —— 值首尾多了空格/换行
"""
import json
import os
import re
import sys

TOKEN = re.compile(r"\{[^{}]*\}")


def load(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{prefix}/{k}" if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{prefix}[{i}]")
    elif isinstance(obj, str):
        yield prefix, obj


def tokens(text):
    """把 {0} {$Ref.X} {Name} 统一成可比对的形式。"""
    out = []
    for t in TOKEN.findall(text):
        body = t[1:-1]
        if body.startswith("$"):
            out.append("$" + body[1:].strip())
        elif body.isdigit():
            out.append("#" + body)
        else:
            out.append("N")
    return sorted(out)


def main():
    src, en_dir = sys.argv[1], sys.argv[2]
    culture = "en-US"
    out_path = None
    args = sys.argv[3:]
    for i, a in enumerate(args):
        if a == "--culture":
            culture = args[i + 1]
        elif a == "--out":
            out_path = args[i + 1]

    lines = []

    def say(s=""):
        print(s)
        lines.append(s)

    grand = {"missing": 0, "extra": 0, "token": 0, "space": 0}

    for name in sorted(f for f in os.listdir(src) if f.endswith(".json")):
        stem = name[:-5]
        en_name = f"{culture}.json" if stem.lower() == "base" else f"{culture}.{stem}.json"
        zh = dict(walk(load(os.path.join(src, name))))
        en_path = os.path.join(en_dir, en_name)
        if not os.path.exists(en_path):
            say(f"## {name}  ⚠ 缺少英文对照 {en_name}，跳过")
            continue
        en = dict(walk(load(en_path)))

        missing = [k for k in en if k not in zh]
        extra = [k for k in zh if k not in en]
        token_bad = []
        space_bad = []
        for k, v in zh.items():
            if k not in en:
                continue
            e = en[k]
            if tokens(v) != tokens(e):
                token_bad.append((k, e, v))
            elif v != v.strip():
                space_bad.append((k, v))

        grand["missing"] += len(missing)
        grand["extra"] += len(extra)
        grand["token"] += len(token_bad)
        grand["space"] += len(space_bad)

        say(f"## {name}   (zh {len(zh)} 条 / en {len(en)} 条)")
        say(f"   漏翻 {len(missing)}   多余 {len(extra)}   占位符错配 {len(token_bad)}   首尾空白 {len(space_bad)}")
        for k in missing[:20]:
            say(f"   漏翻: {k} = {en[k][:90]!r}")
        if len(missing) > 20:
            say(f"   漏翻: ... 还有 {len(missing) - 20} 条")
        for k, e, v in token_bad[:20]:
            say(f"   占位符: {k}")
            say(f"      en {tokens(e)} : {e[:90]!r}")
            say(f"      zh {tokens(v)} : {v[:90]!r}")
        for k, v in space_bad[:6]:
            say(f"   空白: {k} = {v[:70]!r}")
        say()

    say("=== 合计 ===")
    say(f"漏翻 {grand['missing']}   多余 {grand['extra']}   "
        f"占位符错配 {grand['token']}   首尾空白 {grand['space']}")

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))


if __name__ == "__main__":
    main()
