#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汉化质量修订：错字、未翻译残留、术语统一、标点统一。

用法（在 专属汉化_1.4.5.8.6\\ 里执行）：

    python 工具\\修订.py --check     # 只报告会改什么，不动文件
    python 工具\\修订.py             # 应用到 汉化源\\*.json（原地）

判定依据（改每一条都有出处，不是随手改的）：
  · 英文原意   → 底包的 fr-FR 槽装的其实是英文原文，可当英文对照
  · 官方中文   → 底包的 es-ES 槽 = 官方中文Wiki汉化，术语以它为准
  · 繁体对照   → zh-Hant 槽 = 官方繁体

全程按字节做字符串替换，不重新序列化 JSON，缩进/尾逗号/键顺序一个字节不动。
可重复运行：已经改过的条目会被识别为"已是"，不会重复改。
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "汉化源")

HAN = re.compile(r"[\u4e00-\u9fff]")

# ---------------------------------------------------------------- 词条级修订
# (文件, 查找, 替换成, 期望次数, 分类, 出处)
TABLE = [
    # ---- 错字 / 病句 ----
    ("Items.json", "正确放置的的", "正确放置的", 1, "错字", "「的的」重复"),
    ("Mobile.json", "在在线多人游戏中", "在线多人游戏中", 1, "错字", "「在在」重复"),
    ("Mobile.json", "将其放入适当的栏位。。", "将其放入适当的栏位。", 1, "错字", "句末双句号"),
    ("Items.json", "“牡蛎摸牡蛎。。”", "“牡蛎摸牡蛎……”", 1, "错字", "句号当省略号用"),
    ("Game.json", "也可能使个人体验极差。。。", "也可能使个人体验极差……", 1, "错字", "三个句号当省略号"),

    # ---- 整条没翻的残留 ----
    ("Base.json", '"Seashells": "Seashell or Starfish"', '"Seashells": "贝壳或海星"', 1,
     "残留", "官方 es-ES 槽译作「贝壳或海星」"),
    ("Base.json", '"ServerMessage": "<Server> {0}"', '"ServerMessage": "<服务器> {0}"', 1,
     "残留", "官方 es-ES 槽译作「<服务器> {0}」"),

    # ---- 术语：手柄 / 横幅 ----
    ("XBO.json", "控制器绑定：", "手柄绑定：", 1, "术语", "与 Mobile.json 同一键对齐"),
    ("XBO.json", "控制器：", "手柄：", 1, "术语", "同上"),
    ("XBO.json", "控制器硬件：", "手柄硬件：", 1, "术语", "同上"),
    ("XBO.json", '"Controller": "控制器"', '"Controller": "手柄"', 1, "术语", "同上"),
    ("XBO.json", "请重新连接控制器以继续……", "请重新连接手柄以继续……", 1, "术语", "同上"),
    ("XBO.json", '"ControllerMappingsMenu": "控制器设置"', '"ControllerMappingsMenu": "手柄设置"', 1,
     "术语", "同上"),
    ("Mobile.json", '"控制器（高级）："', '"手柄（高级）："', 1,
     "术语", "同文件内统一"),
    ("Mobile.json", '"控制器光标颜色"', '"手柄光标颜色"', 1,
     "术语", "同文件内统一"),
    ("Mobile.json", '"请重新连接控制器以继续……"', '"请重新连接手柄以继续……"', 1,
     "术语", "同文件内统一（与 XBO 同键对齐）"),
    ("Mobile.json", "以再次使用控制器或键鼠继续游戏", "以再次使用手柄或键鼠继续游戏", 1,
     "术语", "同文件内统一"),
    ("Mobile.json", '"控件横幅："', '"控制横幅："', 1, "术语", "与 XBO 同键对齐"),
    ("XBO.json", "控制旗帜：", "控制横幅：", 1, "术语", "同上"),
    ("Mobile.json", "你还可以在控制器选项卡中的“修改控制器绑定”里修改所有的按键绑定",
     "你还可以在手柄选项卡中的“修改手柄绑定”里修改所有的按键绑定", 1,
     "术语", "界面里那个标签叫「手柄设置」，教程要对得上"),
    ("XBO.json", "你还可以在控制器选项卡中的“修改控制器绑定”里修改所有的按键绑定",
     "你还可以在手柄选项卡中的“修改手柄绑定”里修改所有的按键绑定", 1,
     "术语", "同上"),

    # ---- Boss 大小写 ----
    ("Base.json", "请先清理世界上的BOSS或入侵", "请先清理世界上的Boss或入侵", 1, "术语", "统一成 Boss"),
    ("Game.json", "你最好祈祷别劈到BOSS身上", "你最好祈祷别劈到Boss身上", 1, "术语", "统一成 Boss"),

    # ---- 弹幕 → 射弹（Projectile 的正式译名；保留 Cenx 那句「弹幕地狱」）----
    ("Items.json", "向岩浆射击会让弹幕变为多条下坠水流", "向岩浆射击会让射弹变为多条下坠水流", 1,
     "术语", "Projectile 统一译「射弹」"),
    ("Items.json", "向岩浆射击会加强弹幕", "向岩浆射击会加强射弹", 1, "术语", "同上"),
    ("Items.json", "生成攻击方向相同的额外弹幕", "生成攻击方向相同的额外射弹", 1, "术语", "同上"),
    ("Items.json", "击中敌人后生成两道额外弹幕", "击中敌人后生成两道额外射弹", 1, "术语", "同上"),
]

# ---------------------------------------------------------------- 标点统一
PUNCT_MAP = {",": "，", ";": "；", ":": "：", "!": "！", "?": "？"}
# 中文后面跟半角标点 → 全角。
# 规则一：后面是空格+中文的，连空格一起去掉（全角标点后面不留半角空格）。
# 规则二：后面不是数字/字母的都算（句尾、换行、右括号、引号都覆盖）。
PUNCT_RE_SPACE = re.compile(r"(?<=[\u4e00-\u9fff])([,;:!?]) +(?=[\u4e00-\u9fff])")
PUNCT_RE = re.compile(r"(?<=[\u4e00-\u9fff])([,;:!?])(?![\dA-Za-z])")

TAG_SPAN = re.compile(r"\{[^{}]*\}|\[[^\[\]]*\]|<[^<>]*>")


def fix_parens(text):
    """中文串里的半角括号对 → 全角（内容含汉字，或括号紧邻汉字）。

    单遍 O(n)：先标记 {}/[]/<> 这些占位符区间（跳过不动），再线性扫括号配对。
    """
    if "(" not in text and ")" not in text:
        return text
    if not HAN.search(text):
        return text
    n = len(text)
    protected = bytearray(n)
    for m in TAG_SPAN.finditer(text):
        for i in range(m.start(), m.end()):
            protected[i] = 1
    out = list(text)
    stack = []
    for i in range(n):
        if protected[i]:
            continue
        ch = text[i]
        if ch == "(":
            stack.append(i)
        elif ch == ")" and stack:
            a = stack.pop()
            content = text[a + 1:i]
            before = text[a - 1] if a > 0 else ""
            after = text[i + 1] if i + 1 < n else ""
            if HAN.search(content) or HAN.match(before) or HAN.match(after):
                out[a], out[i] = "（", "）"
    return "".join(out)


def fix_text_counted(text, stats=None):
    """整串标点统一，顺带统计改了几处。"""
    if stats is None:
        stats = {"pct": 0, "punct": 0, "paren": 0}
    n = text.count("％")
    if n:
        text = text.replace("％", "%")
        stats["pct"] += n
    text, k = PUNCT_RE_SPACE.subn(lambda m: PUNCT_MAP[m.group(1)], text)
    stats["punct"] += k
    text, k = PUNCT_RE.subn(lambda m: PUNCT_MAP[m.group(1)], text)
    stats["punct"] += k
    before = text
    text = fix_parens(text)
    stats["paren"] += sum(1 for a, b in zip(before, text) if a != b and a in "()")
    return text, stats


def map_string_literals(text, stats=None):
    """只对 JSON 里的字符串字面量做标点统一，其余字节（缩进、逗号、结构）原样保留。"""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch != '"':
            out.append(ch)
            i += 1
            continue
        j = i + 1
        while j < n:
            if text[j] == "\\":
                j += 2
                continue
            if text[j] == '"':
                break
            j += 1
        fixed, _ = fix_text_counted(text[i + 1:j], stats)
        out.append('"' + fixed + '"')
        i = j + 1
    return "".join(out)


def fix_text(text):
    """给预览脚本用的单串接口。"""
    return fix_text_counted(text)[0]


def main():
    ap = argparse.ArgumentParser(description="流光鸽子汉化 —— 质量修订")
    ap.add_argument("--check", action="store_true", help="只报告，不改文件")
    args = ap.parse_args()

    files = {}
    for name in sorted(f for f in os.listdir(SRC) if f.endswith(".json")):
        with open(os.path.join(SRC, name), "rb") as f:
            files[name] = f.read().decode("utf-8")

    print("========== 一、词条级修订")
    problems = 0
    touched = set()
    for fname, old, new, want, kind, why in TABLE:
        if fname not in files:
            print(f"   [缺文件] {fname}")
            problems += 1
            continue
        text = files[fname]
        got = text.count(old)
        if got == want:
            if old == new:
                continue
            print(f"   [{kind}] {fname}: {old[:34]!r} → {new[:34]!r}   （{why}）")
            files[fname] = text.replace(old, new)
            touched.add(fname)
        elif got == 0 and new in text:
            pass                                    # 已经改过
        else:
            print(f"   ★[异常] {fname}: 期望 {want} 处 {old[:30]!r}，实际 {got} 处")
            problems += 1

    print()
    print("========== 二、标点统一")
    for name, text in list(files.items()):
        stats = {"pct": 0, "punct": 0, "paren": 0}
        after = map_string_literals(text, stats)
        if after != text:
            print(f"   {name}: ％→% {stats['pct']} 处，半角标点 {stats['punct']} 处，"
                  f"括号 {stats['paren']} 处")
            files[name] = after
            touched.add(name)

    if args.check:
        print()
        print("（--check 模式，没有写文件）")
        return 0 if problems == 0 else 2

    print()
    for name in sorted(touched):
        with open(os.path.join(SRC, name), "wb") as f:
            f.write(files[name].encode("utf-8"))
        print(f"   已写回 {name}")
    print()
    print("自检：", "有异常，请检查上面的 ★" if problems else "无异常")
    return 0 if problems == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
