# 流光鸽子汉化 · Terraria 1.4.5.8（安卓 APK）

泰拉瑞亚手机版（`com.and.games505.Terraria`）的简体中文汉化源 + 配套字体。

> **本仓库只存上游源码，不在 GitHub 上构建。** 打包一律在本地跑，见下面「本地打包」。
> 仓库里不放 APK/IPA（`.gitignore` 已挡掉）。

## 内容

| 路径 | 说明 |
|---|---|
| **iOS 同步用得到的东西，全在这个仓库里**：`汉化源/` 的 11 个 JSON、`汉化源/字体/` 与 `汉化源/字体_华文圆体/` 两套字体、`工具/loc_tool.py`（纯 Python，Mac 直接跑）。Mac 上 `git clone` 下来就能出 IPA。|
| `汉化源/*.json` | 11 个语言分组：`Base`（界面主文本）、`Items`（物品）、`Game`、`Legacy`、`Mobile`、`NPCs`、`Projectiles`、`PS4`、`Switch`、`Town`、`XBO` |
| `汉化源/字体/` | 5 套字体：`Death_Text`(18 页) / `Mouse_Text`(4 页) / `Combat_Crit` / `Combat_Text` / `Item_Stack`，各带 `.txt` 字形数据 + `_N.png` 贴图页 |
| `汉化源/字体_华文圆体/` | **只放伤害/暴击两套字体**（`Combat_Text`、`Combat_Crit`，工坊包自带战斗字体源）。界面/大字/堆叠用 `汉化源/字体/` |
| `工具/loc_tool.py` | 从 APK/IPA 导出、回写、打包、替换字体的主脚本 |
| `工具/署名表.json` | 署名/广告文案表 —— 要改署名只改这里 |
| `工具/署名替换.py` | 按文案表替换署名，可 `--check` 只读检查 |
| `工具/修订.py` | 质量修订：错字、没翻的残留、术语统一、标点统一，可 `--check` |
| `工具/签名.py` | 给成品 APK 签名（zipalign + apksigner v1/v2/v3），可 `--check` 查状态 |
| `工具/并入参考汉化.py` | 从 `参考汉化/` 里并入我们缺的内容（目前是画作注解 28 条 + 世界名生成器）|
| `工具/质检_漏翻与占位符.py` | 逐条比对：漏翻 / 多余 key / `{0}` 占位符错配 / 首尾空白 |
| `工具/字体/` | 字体工具链（XNB 解包 → 按手机版字形框重建 → 查漏字/查失真），详见里面的 `README.md` |
| `工具/使用说明.md` | `loc_tool.py` 的完整参数说明 |
| `原版对照/*.json` | 底包直接导出的**悠然原文**（没换署名）——用来 `diff` 看清自己改了哪些条目 |
| `参考汉化/` | 别人的汉化包原件（目前是 Potralia 个人汉化），用来比对补缺；并入哪些见 `说明.md` |
| `说明.md` | 本目录的工作说明（目录结构、打包流程、自检记录、后续计划） |
| `一键打包_流光鸽子版.bat` | 正式流程：替换署名 → 打进简体槽 + 英文槽 |
| `一键打包.bat` | 备选流程：不换署名，只写简体槽（产物落 `输出\_备选\`） |
| `一键打包_macOS.command` | **macOS 用**：同样流程，APK / IPA 都能打（见下节）|

## 安卓 + iOS 同一份源

泰拉瑞亚手机版把文本放在同一个 Unity 资源包里，两个平台**资源名完全一致**，所以这一份汉化源两边通用：

| 平台 | 资源包位置 |
|---|---|
| 安卓 APK | `assets/bin/Data/data.unity3d` |
| iOS IPA | `Payload/Terraria.app/Data/data.unity3d` |

`工具/loc_tool.py` 是纯 Python，不依赖任何 Windows 专有东西，**macOS 上直接能跑**（`--file` 会按扩展名自动认 APK / IPA）。

### 在 Mac 上出包

```bash
# 墙内推荐走 443（github.com:22 常常不通；HTTPS 直连在本机实测会被重置）
git clone ssh://git@ssh.github.com:443/Pigeon-X/PigeonHans.git
# 或者：git clone git@github.com:Pigeon-X/PigeonHans.git

cd PigeonHans
python3 -m venv .venv && .venv/bin/pip install UnityPy   # 只需一次

bash 一键打包_macOS.command "底包/Terraria iOS.ipa"          # 出 IPA
bash 一键打包_macOS.command "底包/Terraria.apk"              # 出 APK
bash 一键打包_macOS.command "底包/Terraria iOS.ipa" --fonts  # 顺带打字体

# Finder 里双击也行（首次可能要 chmod +x 一键打包_macOS.command）
```

成品名固定：APK → `输出/Terraria1.4.5.8.6汉化-圆体.apk`，IPA → `输出/Terraria1.4.5.8.6汉化-圆体.ipa`。

> **iOS 侧的字体**：iOS 底包通常不带中文大字体，所以要**加 `--fonts`** 一起打进字体。
> 两套字体都在仓库里，按需选一套（都是 `{字体}.txt` + `{字体}_N.png`，页数/槽位与原版一致）：
> `汉化源/字体/`（悠然标准字体）或 `汉化源/字体_华文圆体/`（华文圆体）。
> 安卓那份底包已经自带标准字体，所以安卓不换字体时不用加。
>
> **签名**：改过内容的 IPA 原签名必然失效 —— TrollStore 直接装（它不校验签名）、
> Sideloadly / AltStore 用你的证书重签。**iOS App 侧的 dylib 注入（ModMenu）是另一个仓库的事，这里只产汉化数据包。**

## 汉化来源与署名

- 译文来自 **悠然汉化**（1.4.5.8.6 标准版底包，`zh-Hans` 槽）。
- **署名部分已替换为「流光鸽子汉化」**，共 17 处字符串，明细见 `说明.md`。
  替换只动署名/广告文案，**译文其余部分一个字节没动**。
- 语言菜单里 `官方中文Wiki汉化`（西班牙语槽）与 `Potralia的害人汉化`（德语槽）是**别人**的汉化，
  署名保留原样，未改动。

## 质量修订

`工具/修订.py` 做第二批加工，判定依据全部取自底包自身：

| 参照 | 取自 | 用途 |
|---|---|---|
| 英文原文 | `fr-FR` 槽（里面装的其实是英文）| 确认原文想表达什么 |
| 官方中文 | `es-ES` 槽 = 官方中文 Wiki 汉化 | 术语以它为准 |
| 官方繁体 | `zh-Hant` 槽 | 对照用字 |

```bash
python3 工具/修订.py --check   # 只报告
python3 工具/修订.py          # 应用（幂等，改过的会跳过）
```

改动清单见 `说明.md` 的「质量修订」一节（错字 5、残留 2、术语 15、标点约 663）。
**故意没改**的也在那里写了原因（宠物名、`敌怪`、`Buff` 混用、省略号写法等）。

## 本地打包

双击 `一键打包_流光鸽子版.bat`，或手工两步：

```bat
:: 1) 换署名 + 生成打包用的 flat 目录（简体槽 + 英文槽各一份）
python 工具\署名替换.py --flat "输出\_trans_flat"

:: 2) 写进 APK
python 工具\loc_tool.py import ^
    --apk "底包\Terraria-1.4.5.8.6-悠然汉化-标准版.apk" ^
    --trans "输出\_trans_flat" --layout flat ^
    --out "输出\Terraria1.4.5.8.6汉化-圆体.apk"
```

成品名固定为 **`Terraria1.4.5.8.6汉化-圆体.apk`**（版本号跟游戏走，不缩写），就地覆盖。
改过内容的包**原签名必然失效，装之前要重签**。

签名（不签手机装不上，会报「安装包缺少证书」）：

```bash
python3 工具/签名.py --check            # 看签名状态
python3 工具/签名.py                    # 签 输出/ 下所有 apk
python3 工具/签名.py "输出/xxx.apk"      # 签指定包
```

默认用 AOSP testkey（底包就是它签的，签完能直接覆盖安装）。需要 build-tools（apksigner/zipalign）
和 JDK；本机放在 `../../_工具/android-sign/`，脚本会自动找，也可用 `--tools` / `--java-home` / `--keystore` 指定。

依赖：Python 3.10+ 与 `UnityPy`（`pip install UnityPy`）。

## 底包里有哪些语言槽

成品底包（悠然汉化标准版）本身就是多语言槽的：

| 语言槽 | 内容 |
|---|---|
| `zh-Hans` 简体中文 | 本仓库维护的这套（署名已换成流光鸽子汉化）|
| `en-US` English | 与简体槽**同一份数据**（同一份中文，两处都写）|
| `de-DE` Deutsch | 害人汉化（Potralia）|
| `es-ES` Español | 官方中文 Wiki 汉化 |
| `zh-Hant` 繁體中文 | 官方繁体，未改 |

## 换字体

1. 用字体工具链生成 `{字体}.txt` + `{字体}_N.png`；
2. 覆盖 `汉化源/字体/` 里对应的文件 —— **页数和槽位要对得上**（`Death_Text` ≤22 槽、`Mouse_Text` ≤4 槽、其余 1 槽）；
3. 字形数据与贴图**必须同一轮生成**，否则字形错位；
4. 跑一次打包（字体那步见 `工具/使用说明.md` 的 `fonts` 子命令）。

### 伤害/暴击字体：华文圆体

正式成品要套两次字体（`一键打包_流光鸽子版.bat` 已串好）：

```bash
# ① 界面 / 死亡大字 / 堆叠数字 ← 悠然标准体
python3 工具/loc_tool.py fonts \
    --file "输出/_打包的汉化包.apk" \
    --fontdir "汉化源/字体" --only Mouse_Text --only Death_Text --only Item_Stack \
    --out "输出/_step4.apk"

# ② 伤害 / 暴击数字 ← 华文圆体 → 成品
python3 工具/loc_tool.py fonts \
    --file "输出/_step4.apk" \
    --fontdir "汉化源/字体_华文圆体" --only Combat_Text --only Combat_Crit \
    --out "输出/Terraria1.4.5.8.6汉化-圆体.apk"
```

`汉化源/字体_华文圆体/` 只放这两套伤害字体，字形取自 Steam 工坊【字体】华文圆体包里
**自带的战斗字体位图**（约 17px，即那个包原版的伤害数字样子），只加一道很轻的对比；
**不要**用"死亡大字源缩下来 + 猛锐化 + 加粗"（会把圆体压成方块字，详见 `说明.md`）。

验收要点：手机版字体贴图是 Unity 的 **Alpha8**，只有 alpha 通道有效，比对时看 alpha。
工坊那套字体的解包细节（LZX 分帧、DynamicSpriteFont 的子集结构）写在 `说明.md` 里。
> 华文圆体是商业字体，仓库保持私有、别外发字体文件。

## 更新到新版本游戏

1. 从新底包导出 `en-US` 当对照基准（`python 工具\loc_tool.py export --file 新底包.apk --out 对照 --culture en-US`）；
2. 对着新 key 补 `汉化源/*.json`（补缺、别删）；
3. 重跑 `工具\署名替换.py`（它带自检，会告诉你还有没有「悠然 / 皮皮蛙」残留）；
4. 本地打包 + 重新签名。

## 约定

- **只存不构建**：GitHub 上不放 workflow、不产 Artifacts/Release。
- 不提交 APK / IPA / 底包 / 打包产物。
- 改译文直接改 `汉化源/*.json`（UTF-8，保留 `{0}` 这类占位符）；改署名改 `工具/署名表.json`。

## 标准配方（2026-10-12 定稿，Windows / macOS / iOS 通用）

**一个成品、一个配方**，Windows 双击 `一键打包_流光鸽子版.bat`，macOS/iOS 跑 `一键打包_macOS.command`，
两边做的事情完全一样：

1. 质量修订（错字 / 术语 / 标点）—— `工具/修订.py`
2. 署名（语言菜单主署名 `流光鸽子汉化v0.1.0`，发版递增）—— `工具/署名替换.py`
3. 汉化文本打进简体槽 + 英文槽
4. **界面主字体 / 死亡大字 / 堆叠数字** ← `汉化源/字体`（悠然标准体，原样）
5. **伤害 / 暴击数字** ← `汉化源/字体_华文圆体`（工坊包自带战斗字体，**等比缩放**，原始尺寸）

成品名统一 `Terraria1.4.5.8.6汉化-圆体.apk`（iOS 就是同名 `.ipa`）。
**iOS 也走这一步**——同一份 JSON、同样两套字体、同一个 `loc_tool.py`（纯 Python，Mac 直接跑）；
IPA 打完用 TrollStore / Sideloadly 重签即可。
