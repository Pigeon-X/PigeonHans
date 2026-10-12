#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给打包好的 APK 签名（zipalign → apksigner v1+v2+v3）。

改过内容的 APK 原签名必然失效，装之前必须重签。这个脚本把两步一次做完。

用法（在 专属汉化_1.4.5.8.6\\ 里执行）：

    python 工具\\签名.py                        # 签 输出\\ 下所有未签名的 apk
    python 工具\\签名.py "某个包.apk"             # 签指定包（可多个）
    python 工具\\签名.py --check                 # 只看签名状态，不签

默认用 AOSP testkey（`..\\..\\_工具\\android-sign\\testkey.p12`，口令 android）。
底包就是这个 key 签的，所以签完能**直接覆盖安装**，不用先卸载。

工具链位置（可用参数覆盖）：
    --tools      build-tools 目录（里面要有 apksigner.bat 和 zipalign.exe）
    --java-home  JDK 目录（apksigner 需要 Java）
    --keystore   密钥库（默认 testkey.p12）
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(os.path.dirname(ROOT))     # 流光核心源码
DEFAULT_SIGN_DIR = os.path.join(WORKSPACE, "_工具", "android-sign")


def first_existing(*paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


def find_tools(explicit):
    cands = [explicit,
             os.path.join(DEFAULT_SIGN_DIR, "bt", "android-14"),
             r"D:\android-sdk\build-tools\34.0.0"]
    for c in cands:
        if c and os.path.exists(os.path.join(c, "apksigner.bat")):
            return c
    # 兜底：D:\android-sdk\build-tools 下任意版本
    base = r"D:\android-sdk\build-tools"
    if os.path.isdir(base):
        for name in sorted(os.listdir(base), reverse=True):
            if os.path.exists(os.path.join(base, name, "apksigner.bat")):
                return os.path.join(base, name)
    return None


def find_java_home(explicit):
    cands = [explicit, os.path.join(DEFAULT_SIGN_DIR, "jdk"),
             r"D:\android-sdk\jdk17", r"C:\Program Files\Java"]
    for c in cands:
        if not c or not os.path.isdir(c):
            continue
        if os.path.exists(os.path.join(c, "bin", "java.exe")):
            return c
        for name in sorted(os.listdir(c), reverse=True):
            sub = os.path.join(c, name)
            if os.path.exists(os.path.join(sub, "bin", "java.exe")):
                return sub
    return None


def run(cmd, env=None):
    p = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def sign_one(apk, tools, keystore, ks_pass, alias, env):
    tmp = apk + ".aligned"
    code, out = run([os.path.join(tools, "zipalign.exe"), "-p", "-f", "4", apk, tmp])
    if code != 0:
        return False, f"zipalign 失败：{out.strip()[:200]}"
    cmd = [os.path.join(tools, "apksigner.bat"), "sign",
           "--ks", keystore, "--ks-type", "PKCS12",
           "--ks-pass", f"pass:{ks_pass}", "--ks-key-alias", alias,
           "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
           "--v3-signing-enabled", "true",
           "--v4-signing-enabled", "false",      # 不生成 .idsig 杂物
           "--out", apk, tmp]
    code, out = run(cmd, env=env)
    if os.path.exists(tmp):
        os.remove(tmp)
    if code != 0:
        return False, f"apksigner 失败：{out.strip()[:300]}"
    code, out = run([os.path.join(tools, "apksigner.bat"), "verify", "--print-certs", apk], env=env)
    line = [l for l in out.splitlines() if "SHA-256 digest" in l]
    return True, (line[0].split(":", 1)[1].strip()[:32] if line else "已签名")


def main():
    ap = argparse.ArgumentParser(description="给 APK 签名")
    ap.add_argument("apks", nargs="*", help="要签的 APK（默认：输出\\ 下所有 .apk）")
    ap.add_argument("--tools", help="build-tools 目录")
    ap.add_argument("--java-home", dest="java_home", help="JDK 目录")
    ap.add_argument("--keystore", help="密钥库（默认 testkey.p12）")
    ap.add_argument("--ks-pass", dest="ks_pass", default="android", help="密钥库口令")
    ap.add_argument("--alias", default="testkey", help="密钥别名")
    ap.add_argument("--check", action="store_true", help="只检查签名状态")
    args = ap.parse_args()

    tools = find_tools(args.tools)
    if not tools:
        sys.exit("找不到 build-tools（要有 apksigner.bat / zipalign.exe）。用 --tools 指定。")
    java_home = find_java_home(args.java_home)
    if not java_home:
        sys.exit("找不到 JDK。用 --java-home 指定。")
    keystore = args.keystore or first_existing(
        os.path.join(DEFAULT_SIGN_DIR, "testkey.p12"),
        os.path.join(HERE, "testkey.p12"))
    if not keystore:
        sys.exit("找不到密钥库。用 --keystore 指定。")

    env = dict(os.environ)
    env["JAVA_HOME"] = java_home
    env["PATH"] = os.path.join(java_home, "bin") + os.pathsep + env.get("PATH", "")

    targets = args.apks or []
    if not targets:
        outdir = os.path.join(ROOT, "输出")
        for dirpath, _dirs, files in os.walk(outdir):
            for name in files:
                if name.lower().endswith(".apk"):
                    targets.append(os.path.join(dirpath, name))
    if not targets:
        sys.exit("没有找到要签的 APK。")

    print(f"build-tools: {tools}")
    print(f"Java       : {java_home}")
    print(f"密钥库     : {keystore}")
    print()
    for apk in targets:
        name = os.path.basename(apk)
        if not os.path.exists(apk):
            print(f"  跳过（不存在）{name}")
            continue
        if args.check:
            code, out = run([os.path.join(tools, "apksigner.bat"), "verify", "--print-certs", apk],
                            env=env)
            state = "已签且有效" if code == 0 else "★未签/签名无效"
            print(f"  {state:14} {name}")
            continue
        ok, msg = sign_one(apk, tools, keystore, args.ks_pass, args.alias, env)
        print(f"  {'[完成]' if ok else '★[失败]'} {name}   {msg}")
        if not ok:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
