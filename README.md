# 流光鸽子汉化 v0.1.1 · Terraria 1.4.6

Android 和 iOS 共用同一份汉化和字体。仅替换游戏资源，不改游戏程序、网络逻辑或版本字段。Android 底包仅含 arm64。iOS 底包的系统版本字段是 `4.6.0`，构建号 `101763`，包名 `com.505games.terraria`。

## 内容

- `source_1.4.6/`：11 个 JSON，简体和英文语言槽使用同一套资源。共 23,724 条。沿用 5,618 条旧译文，保留 1.4.6 跨平台联机信息，补回 1,986 条旧版扩展物品说明。扩展说明未逐条在 1.4.6 真机核验。
- `source_1.4.6/字体/`：一套定稿字体。界面、死亡大字和堆叠数字用悠然标准体；伤害和暴击用华文圆体，100% 尺寸。原有字形不缩放、不锐化；缺字从 1.4.6 原生图集补齐。界面字体第五页为 1024×2048。
- `工具/loc_tool.py`：APK / IPA 共用导入、导出、字体工具。`verify_146.py` 用当前源码回读校验 APK 和 IPA，不依赖旧工作目录。
- `客户端源/` 放本地底包，`输出/` 放本地 APK、IPA 和资源 ZIP。Git 只保存源码、工具和说明，不包含安装包、密钥或自动构建。

## 在 Mac 上生成 iOS 版

在仓库根目录执行。使用 Python 3.11+ 的虚拟环境，安装已用于校验的依赖：`python3 -m pip install UnityPy==1.25.4 Pillow==12.3.0`。将本地 iOS 底包放到 `客户端源/`，按实际文件名调整 `base`。请用新的输出目录，避免覆盖成品。

```sh
base='客户端源/Terraria_com.505games.terraria_4.6.0_decrypted.ipa'
mkdir -p '输出/ios'
python3 -B 工具/loc_tool.py import --ipa "$base" --trans source_1.4.6 --layout youran --culture zh-Hans --out '输出/ios/zh.ipa' &&
python3 -B 工具/loc_tool.py import --ipa '输出/ios/zh.ipa' --trans source_1.4.6 --layout youran --culture en-US --out '输出/ios/en.ipa' &&
python3 -B 工具/loc_tool.py fonts --ipa '输出/ios/en.ipa' --fontdir 'source_1.4.6/字体' --out '输出/ios/Terraria1.4.6汉化-圆体-未签名.ipa' &&
python3 -B verify_146.py "$base" '输出/ios/Terraria1.4.6汉化-圆体-未签名.ipa'
```

不要跳过缺键、缺页错误。资源修改后原签名不再有效，需在 Mac 上完成自己的签名流程再安装。尚未做 iOS 真机测试。Android 使用同样的两次导入与字体替换流程，把 `--ipa` 和文件后缀换为 APK；签名前回读：`python3 -B verify_146.py <原版APK> <汉化APK>`。

## 校验与回退

- 底包：`1.4.6_Pure.APK`，182,055,008 B，SHA256 `2C97D3B8345F5B9DC89A2D76955C6E443F5CFE2E35270D4438292D66B0ED989E`。
- 本地成品：`Terraria1.4.6汉化-圆体.apk`，196,776,156 B，SHA256 `20DEB195A12E76FEC5924D42699887EE5809932C879A9EF0C3A1797B2602D299`。包名 `com.and.games505.TerrariaPaid`，`versionName=1.4.6`，`versionCode=301763`。
- Android `apksigner verify` v2/v3 和 `zipalign -c -p 4` 通过。证书 SHA256 `A40DA80A59D170CAA950CF15C18C454D47A39B26989D8B640ECD745BA71BF5DC`，与前一版流光汉化相同，与本次 Pure 底包不同。
- 内容回读：ZIP 无坏项；47 个非资源 APK 条目和 6,768 个非目标 Unity 对象的内容未变。两套语言槽与当前 JSON 一致；五类字体的字形数据和所有贴图页 Alpha 与当前字体源码一致。界面与死亡字体的可见字无空白字形。
- iOS 底包：192,556,006 B，SHA256 `F0A2817108058C1A51FB545919FE6F9F7001E1F084579169DC63925CA365BFB0`。本地未签名 IPA：205,268,344 B，SHA256 `B96E184874C8C9EC5E29A270029E649145555D261BB22881F930182775E9E7D3`。
- iOS 回读：两套语言槽共 22 个 TextAsset、五类字体的字形数据和 34 张贴图页 Alpha 都与共用源码一致。72 个其他 ZIP 条目（含可执行文件和 Info.plist）及 6,787 个非目标 Unity 对象内容未变。
- `1.4.5.8.6` 已退役。旧 APK 回退件、迁移脚本、旧版英文对照和冻结记录移至本地 `10_旧版本参考/汉化归档_20261125/`，不参与日常维护。旧包 SHA256 `1A1890FF2D441A95418091C23840E1CD01697553E1407D9FB61438C92C013E5A`。降级前备份人物和世界；不要用 1.4.6 存档覆盖旧版唯一副本。
