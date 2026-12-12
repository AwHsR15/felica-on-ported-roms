# 第三方系统 / 移植系统上的 FeliCa：为什么 Suica 会坏，怎么修

[中文](README.zh.md) | [日本語](README.ja.md) | [English](README.en.md)

## 一句话

日本手机换了系统（第三方 ROM、移植来的厂商系统），FeliCa 芯片还在，Suica 和おサイフケータイ却可能用不了。原因一共有 5 层：

1. **原厂的配置**
2. **芯片服务的启动顺序**
3. **新系统的访问白名单**
4. **新系统的安全芯片服务里的厂商专属步骤**
5. **FeliCa 服务器按机型拒绝发卡**

本文讲清楚每一层怎么检查、怎么修。我们是在 ColorOS 17 → 摩托 razr 50 ultra 上逐层查清并修好的：おサイフケータイ能初始化，Google 钱包也能转入 Suica 并刷卡。

## 和网上已有的教程有什么不同

- **已有的教程：** 大多在讲"让海外版 Pixel 打开 FeliCa"。那些手机本身没有 FeliCa 授权，做法是改配置文件和机型 ID。
- **本文讲的情况：** 手机本来就是有授权的日本机型，但换了系统以后坏了。这部分网上几乎没有资料：
  - **第 4 层**：厂商的安全芯片服务会把芯片通道占满，还会把访问权限判错；
  - **第 5 层**：服务器会按机型拒绝发卡（错误 5082）。
- **适合这些人：**
  - 往日本 FeliCa 机型上移植 ColorOS / OxygenOS / realme UI / HyperOS 等厂商系统的人；
  - 第三方 ROM 改了机型名、Suica 转卡失败的人（第 5 层）；
  - 自己写或改 SecureElementService 的人（第 4 层，泄漏通道的机制在任何 OMAPI 实现里都可能出现）。

## 你会看到的错误

| 地方 | 表现 |
|---|---|
| おサイフケータイ | 错误码 **030203**，初始化失败 |
| Google 钱包 | 加不了卡；转 Suica 时显示"部分交通卡未转移成功"，日志里是 **5082** |
| 日志 | `No HAL implementation for eSE1`、`could not retrieve VENDOR NFC service`、`Deny access when no ARA rules available`、`max supported logical channels are already opened`、`FWS::createCard ... r5082 m5082NAB11` |

## 四个原因，要全部解决

1. **原厂的 FeliCa 配置和 NFC 启动脚本被换掉了。** 要把原厂的原样带回来。
2. **FeliCa 芯片（eSE1）的服务启动晚了。** 新系统的安全芯片服务只在开机时找一次芯片，所以漏掉了它。要让芯片服务早点启动。
3. **新系统只让自家白名单里的应用碰芯片。** 要打开它为日本机型准备的开关。
4. **新系统用一种自家才有的方式去"打开"芯片，失败后把芯片通道占满、权限也判错了。** 这是 030203 的根本原因，要把这一步跳过。

做完这四步，おサイフケータイ就正常了。如果还要用 Google 钱包**转卡、充值**，还得加一步：

5. **机型名要报原厂的。** FeliCa 服务器只给认证过的机型发卡。

具体怎么做，看下面"深入说明"。

## 风险

- 要 root 或者自己打包系统。Bootloader 是解锁状态。
- 卡转进手机以后，刷闸机是芯片直接和读卡器通信，不经过服务器。所以就算以后机型名变了，已经在手机里的卡也能照常刷。只有充值、刷新余额、再转卡这类要联网的操作才需要机型名对。
- 本文不涉及绕过 Google Play 完整性检测。

---

## 深入说明（给开发者和 AI 智能体）

环境：ColorOS 17（Find N5 SG，CPH2671_11.F.10）的系统分区，跑在 razr 50 ultra（XT2451-5，arcfox，SM8635，ST54L NFC 加内置 eSE1）原厂的 vendor 和内核上。下面的类名、属性名都按这个版本；别的版本可能会变，先在自己的包里搜一下。

### 步骤 1：带上原厂的 FeliCa 部件
- **原厂 product 分区里要保留的：**
  - `etc/felica/{common,mfm,mfs}.cfg`，内容和原厂逐字节一致；
  - `priv-app/MobileFeliCa*`；
  - FeliCa 的 sysconfig 和 `enable-disable-packages`。
- **原厂 system_ext 里要带上的：**
  - `etc/init/felica-addon.rc`；
  - `etc/init/init.st.nfc.rc`。它根据 `ro.vendor.hw.nfc=ese_st` 设置 `ro.hw.nfc.vendor=st`、`persist.nfc_cfg.config_file_name`（指向 `libnfc-nci-st-felica.conf`）和 `ro.vendor.hw.felica=true`。少了它，`felica-addon.rc` 不会触发，芯片初始化就会失败（`MFI_SIGN_IN_AND_CHIP_INIT`，030203）。
  - 如果新系统里没有 `libnfc_vendor_extn_st.so`，就从 rc 里删掉 `persist.nfc_vendor_extn.lib_file_name` 这一行。
- **vintf：** 原厂 eSE1 的 HAL 声明 `felica-ese1.xml` 要放进新系统会读的 manifest 目录。我们放在 odm。

### 步骤 2：eSE1 的 HAL 要在 `com.android.se` 之前启动
- **现象：** `com.android.se` 的日志里有 `No HAL implementation for eSE1`，终端列表里只有 SIM1 和 SIM2。
- **原因：**
  - `felica-addon.rc` 到 `boot_completed` 才启动 `vendor.secure_element`；
  - OPPO 的 SecureElementService 只在自己启动时枚举一次终端。
- **修法：** 新加一个 rc：
  ```
  on property:init.svc.st_nfc_aidl_service=running && property:ro.vendor.hw.felica=true
      start vendor.secure_element
  ```
- **临时验证：** `killall com.android.se` 以后，它重新启动、重新枚举，日志里会出现 `addTerminal eSE1 succeed`。

### 步骤 3：打开 GP FeliCa
- `OplusSeAccessController.isAppAllowToAccessESE` 默认只放行 OPPO 白名单里的应用。
- 在 build.prop 里加 `ro.oplus.nfc.gpfelica.support=true`，之后就按芯片里的 ARA 规则判断。おサイフケータイ的签名 SHA-1 `1ECA204F4E611817FDE8FAA37BD747DDEB96BCFB` 本来就在 ARA 规则里。

### 步骤 4：让 `OplusTerminal.activateEseSwpIfNeeded` 不做事（关键）
- **位置：** `com.android.se`（`/system/app/SecureElement/SecureElement.apk`）里的 `com.oplus.se.OplusTerminal`：
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
  ```
- **原因：**
  - 芯片 CPLC 以 `9F7F2A4750`（ST）开头时，这个方法会调用 `VendorNfcAdapter.getVendorNfcAdapter()`，向 OPPO 的 NFC 服务要 "vendor" 接口去开 SWP。
  - 别家的 NFC 栈没有这个接口，于是抛出 `UnsupportedOperationException`（日志：`could not retrieve VENDOR NFC service`）。
  - 异常发生在开通道和关通道之间，造成两个后果：
    1. **逻辑通道泄漏。** 高通 SE HAL 报 `max supported logical channels are already opened`，试 3 次以后就再也开不了。
    2. **读 ARA 规则那次也失败了。** 之后所有应用都得到 `Deny access when no ARA rules available`，也就是 030203。
- **修法：** 在方法开头直接返回。厂商的 ST HAL 自己会处理 SWP。
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
      .locals 2
      # no OPPO vendor NFC service here; the ST HAL handles SWP
      return-void
  ```
- **做法：** apktool 反汇编 → 改 smali → 回编 → 只把新的 `classes*.dex` 换进原 APK，原签名块保持不动 → 删掉这个应用的 oat 目录。脚本：`scripts/17-se-build.ps1`、`tools/apk_swapdex.py`。
- **清掉已经泄漏的通道（不用重启手机）：**
  ```
  setprop ctl.restart vendor.secure_element
  killall com.android.se
  ```
- **不推荐的绕法：** 把 global 设置 `EseCplc`（缓存的 CPLC）改成别的值，能跳过这一步，但会留下其他问题。保留真实的 CPLC，改代码。
- **验证结果：**
  - おサイフケータイ通过芯片初始化：FeliCa AID `A0000006800200007F01…` 能正常开关，收发了上千条 APDU，能进到 My Services。
  - 不再出现 VendorNfc 报错、Deny 和通道满。

### 步骤 5：机型名用原厂值（Google 钱包转卡、充值需要）
- **现象：** 芯片全程正常，但 `com.google.android.gms.pay.sidecar` 里报
  ```
  FWS::createCard ... r5082 m5082NAB11 (MFI_CLIENT_ERROR)
  ```
- **原因：**
  - MobileFeliCaClient 的 `AccessConfig.createUserAgent` 会把 `Build.MODEL` 写进每个请求的 User-Agent：`MobileFeliCaClient/<ver> (Android <ver>; <...>; <MODEL>)`。
  - 移植后 `Build.MODEL` 是 CPH2671，服务器不认这个机型。
- **A/B 验证：** 其他条件都不变，只用 resetprop 改
  ```
  ro.product{,.vendor,.odm}.{model,brand,manufacturer}
  ```
  改成原厂值（`motorola razr 50 ultra` / `motorola` / `motorola`），再重启 zygote。钱包随即 `downloadCard issueCard onSuccess`，余额和交易记录都回来了。这就排除了"Bootloader 解锁导致失败"的可能。
- **修法：**
  - ColorOS 用 `my_manifest/build.prop` 把 vendor 里的原厂值覆盖成了 OPPO 的。在这个文件里把上面 9 个属性改回原厂值（[`scripts/11-patch-n5.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/11-patch-n5.sh) 第 17 步），[`scripts/20-check.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/20-check.sh) 会检查。
  - 只改 `ro.product.model` 不够，`Build` 字段在不同位置读的是不同前缀的属性。
- **副作用：** 实测 OPPO 自家应用（商店、设置等）照常运行，崩溃缓冲区里没有新记录。
- **不改系统分区的临时做法：** 在 Magisk 模块的 `post-fs-data.sh` 里加
  ```
  for p in ro.product ro.product.vendor ro.product.odm; do
    resetprop -n $p.model "<原厂型号>"; resetprop -n $p.brand <品牌>; resetprop -n $p.manufacturer <厂商>
  done
  ```

### 换了别的系统，怎么找同一类问题
上面的类名是 ColorOS 的，换成别的系统，按下面的方法找出对应的代码：
- **第 4 层：安全芯片服务里的厂商专属步骤**
  1. 反编译系统里的 `com.android.se`，通常在 `/system/app/SecureElement*`。
  2. 跟 AOSP 的 `packages/apps/SecureElement` 对比，找出多出来的类，搜 `vendor`、`Nfc`、`Swp`、`Cplc`、`activate`。
  3. 看这些步骤失败时会不会跳过关通道的代码（finally 里有没有 close），会不会把 ARA 规则的读取一起搞失败。
  4. 判断方法：日志里同时出现"通道满"（`max supported logical channels`）和"没有 ARA 规则"，基本就是这一层的问题。
- **第 3 层：访问白名单**
  - 搜 `isAppAllowToAccess`、`whitelist`、`AccessController` 一类的类，找"只放行自家应用"的判断，再找它有没有为日本机型准备的开关。
- **第 5 层：机型检查**
  - 只看最终的 `Build.MODEL`，不看系统里到底改了哪个分区。确认 `getprop ro.product.model` 和原厂机型完全一样，品牌、厂商也要一样。
  - 厂商系统常用自己的分区覆盖 vendor 的值。ColorOS 是 `my_manifest`，别的系统要自己找是哪个 `build.prop` 最后生效。
- **只换了第三方 ROM、没有厂商安全芯片服务的**：通常只需要看第 1、2、5 层。

### 排查顺序
```
logcat -b all | grep -iE "SecureElement|OmapiTerminal|eSE1|VendorNfc|ARA|logical channel|felica|FWS::|MFI_"
dumpsys secure_element
```
1. 终端列表里没有 eSE1 → 回到步骤 1、2。
2. 有 eSE1，但出现 Deny 或通道满 → 步骤 3、4。
3. 芯片正常但报 5082 → 步骤 5。
