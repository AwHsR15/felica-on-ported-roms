# FeliCa on custom & ported ROMs

**中文** · [日本語](#日本語) · [English](#english)

## 中文
日本手机换了系统（第三方 ROM，或者从别家厂商移植过来的系统）以后，FeliCa 芯片明明还在，**Suica / おサイフケータイ却用不了**。常见报错是おサイフケータイ的 030203，或者 Google 钱包转卡时的 5082。

原因分 5 层：原厂配置、芯片服务的启动顺序、新系统的访问白名单、新系统安全芯片服务里的厂商专属步骤、FeliCa 服务器按机型拒绝发卡。其中后两层网上几乎没有资料。我们把每一层都查清并修好了，Suica 已经能转进手机、刷闸机。

→ **[完整说明（中文）](README.zh.md)**

## 日本語
日本の端末のOSを入れ替えると（カスタムROMや、他社から移植したOS）、FeliCa チップは載っているのに **Suica やおサイフケータイが使えなくなる**ことがあります。よく出るのは、おサイフケータイの 030203 と、Google ウォレットでの移行時の 5082 です。

原因は5つの層に分かれます。純正の設定、チップのサービスの起動順、新しいOSのアクセス許可リスト、新しいOSのセキュアエレメント処理にあるメーカー独自の手順、FeliCa サーバーによる機種チェックです。後ろの2つは、ネット上にほとんど情報がありません。5つすべてを調べて直し、Suica を端末に移して改札で使えるところまで確認しました。

→ **[詳しい説明（日本語）](README.ja.md)**

## English
After you replace the system on a Japanese phone (a custom ROM, or a vendor ROM ported from another brand), **Suica and Osaifu-Keitai can stop working** even though the FeliCa chip is still there. Typical errors: 030203 in Osaifu-Keitai, and 5082 when Google Wallet transfers a card.

There are five layers to fix:
1. the stock config;
2. the chip service start order;
3. the new ROM's access whitelist;
4. vendor-only steps in its secure-element service;
5. the FeliCa server checking the device model.

The last two are barely documented anywhere. We worked through all five, and Suica now transfers to the phone and works at the gates.

→ **[Full guide (English)](README.en.md)**

---

| Path | |
|---|---|
| `README.zh.md` / `README.ja.md` / `README.en.md` | the guide: plain summary first, then exact steps, logs and identifiers |
| `examples/` | the three changes as files: early eSE1 HAL start (rc), the SecureElementService smali fix, model properties |
| `scripts/17-se-build.ps1` | rebuilds the patched `SecureElement.apk` (apktool + dex swap) |
| `tools/` | `apk_swapdex.py`, `dexsort_check.py` |
| `AGENTS.md` | index for AI agents |

Tested on ColorOS 17 (Find N5 SG) running on a Motorola razr 50 ultra (SoftBank XT2451-5). No vendor binaries are included.

**Related / 関連 / 相关:** [cross-vendor-android-porting](https://github.com/AwHsR15/cross-vendor-android-porting) — the full port this came from (cross-vendor lessons, patching system apps without re-signing, display-swap foldables)

License: [CC BY 4.0](LICENSE)
