# 流光鸽子汉化 v0.1.1 · Terraria 1.4.6

本次只做 Android APK 和共用资源。底包自带 arm64；不包含 armeabi-v7a，不改 Manifest、DEX、原生库或网络逻辑。iOS 还没有用 1.4.6 IPA 验证。

## 内容

- `source_1.4.6/`：11 个 JSON，简体和英文语言槽使用同一套资源。共 23,724 条。沿用 5,618 条旧译文，保留 1.4.6 跨平台联机信息，补回 1,986 条旧版扩展物品说明。扩展说明未逐条在 1.4.6 真机核验。
- `source_1.4.6/字体/`：一套定稿字体。界面、死亡大字和堆叠数字用悠然标准体；伤害和暴击用华文圆体，100% 尺寸。原有字形不缩放、不锐化；缺字从 1.4.6 原生图集补齐。界面字体第五页为 1024×2048。
- `工具/loc_tool.py`：APK / IPA 共用导入、导出、字体工具。`verify_146.py` 直接用当前目录的源码校验 1.4.6 APK，不依赖旧工作目录。
- `输出/`：本地 APK 和字体资源 ZIP。Git 只保存源码、工具和说明，不包含安装包、密钥或自动构建。

在本目录运行 `python 工具/loc_tool.py --help`。用 `import --trans source_1.4.6 --layout youran --culture zh-Hans` 写入简中槽；以这次输出为输入，再跑一遍并指定 `--culture en-US`，写入英文槽。最后用 `fonts --fontdir source_1.4.6/字体` 替换字体。跨平台导入前先确认目标包有对应 TextAsset 和贴图槽；不能跳过缺页警告。

回读命令：`python -B verify_146.py <1.4.6原版APK> <1.4.6汉化APK>`。Python 3.11+，环境需有 UnityPy 和 Pillow；本次用 UnityPy 1.25.4、Pillow 12.3.0 验证。

## 校验与回退

- 底包：`1.4.6_Pure.APK`，182,055,008 B，SHA256 `2C97D3B8345F5B9DC89A2D76955C6E443F5CFE2E35270D4438292D66B0ED989E`。
- 本地成品：`Terraria1.4.6汉化-圆体.apk`，196,776,156 B，SHA256 `20DEB195A12E76FEC5924D42699887EE5809932C879A9EF0C3A1797B2602D299`。包名 `com.and.games505.TerrariaPaid`，`versionName=1.4.6`，`versionCode=301763`。
- Android `apksigner verify` v2/v3 和 `zipalign -c -p 4` 通过。证书 SHA256 `A40DA80A59D170CAA950CF15C18C454D47A39B26989D8B640ECD745BA71BF5DC`，与前一版流光汉化相同，与本次 Pure 底包不同。
- 内容回读：ZIP 无坏项；47 个非资源 APK 条目和 6,768 个非目标 Unity 对象的内容未变。两套语言槽与当前 JSON 一致；五类字体的字形数据和所有贴图页 Alpha 与当前字体源码一致。界面与死亡字体的可见字无空白字形。
- `1.4.5.8.6` 已退役。旧 APK 回退件、迁移脚本、旧版英文对照和冻结记录移至本地 `10_旧版本参考/汉化归档_20261125/`，不参与日常维护。旧包 SHA256 `1A1890FF2D441A95418091C23840E1CD01697553E1407D9FB61438C92C013E5A`。降级前备份人物和世界；不要用 1.4.6 存档覆盖旧版唯一副本。
