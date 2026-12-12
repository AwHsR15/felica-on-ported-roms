# カスタムROM・移植OSでの FeliCa：Suica が使えなくなる理由と直し方

[中文](README.zh.md) | [日本語](README.ja.md) | [English](README.en.md)

## ひとことで

日本の端末のOSを入れ替えると（カスタムROMや、他社から移植したOS）、FeliCa チップは載っているのに Suica やおサイフケータイが使えなくなることがあります。原因は次の5層に分かれます。

1. 純正の設定
2. チップのサービスの起動順
3. 新しいOSのアクセス許可リスト
4. 新しいOSのセキュアエレメント処理にある、メーカー独自の手順
5. FeliCa サーバーによる機種チェック

この文書では、層ごとに確認方法と直し方を説明します。ColorOS 17 → Motorola razr 50 ultra で一層ずつ原因を突き止めて直し、おサイフケータイの初期設定と、Google ウォレットへの Suica 移行・改札での利用までできるようになりました。

## ネット上の既存の方法との違い

- よく見かける手順は「海外版 Pixel で FeliCa を有効にする」ためのものです。端末にもともと FeliCa の許可がないので、設定ファイルや機種 ID を書き換えます。
- この文書が扱うのは、**許可のある日本向け端末が、OSを入れ替えたせいで動かなくなる**場合です。とくに次の2つは、ネット上にほとんど情報がありません。
  - 第4層：メーカーのセキュアエレメント処理が、チップの通信路を使い切り、アクセス権の判定も誤らせる。
  - 第5層：サーバーが機種によってカードの発行を断る（エラー 5082）。
- 次のような方に役立ちます。
  - ColorOS / OxygenOS / realme UI / HyperOS などのメーカーOSを、日本の FeliCa 端末に移植している方
  - カスタムROMで機種名を変えたら、Suica の移行に失敗するようになった方（第5層）
  - SecureElementService を自分で書いたり改造したりしている方（第4層。チャネルがリークする仕組みは、どの OMAPI 実装でも起こりえます）

## 出るエラー

| 場所 | 症状 |
|---|---|
| おサイフケータイ | エラーコード **030203**、初期設定に失敗 |
| Google ウォレット | カードを追加できない。Suica を移すと「一部の交通系カードを移行できませんでした」となり、ログには **5082** |
| ログ | `No HAL implementation for eSE1`、`could not retrieve VENDOR NFC service`、`Deny access when no ARA rules available`、`max supported logical channels are already opened`、`FWS::createCard ... r5082 m5082NAB11` |

## 原因は4つ。すべて直す必要があります

1. **純正の FeliCa 設定と NFC の起動スクリプトが入れ替わっている。** 純正のものをそのまま戻します。
2. **FeliCa チップ（eSE1）のサービスが起動するのが遅い。** 新しいOSのセキュアエレメント処理は起動時に一度しかチップを探さないため、見落とされます。チップ側のサービスを早めに起動します。
3. **新しいOSが、自社の許可リストにあるアプリにしかチップを触らせない。** 日本向け機種用のスイッチをオンにします。
4. **新しいOSが自社専用の方法でチップを「開こう」として失敗し、チップの通信路を使い切り、権限の判定も誤る。** これが 030203 の根本原因です。この処理を飛ばします。

ここまでで、おサイフケータイは正常に動きます。Google ウォレットでの**カード移行やチャージ**も使う場合は、もう一つ必要です。

5. **機種名を純正の値にする。** FeliCa のサーバーは認証済みの機種にしかカードを発行しません。

具体的な手順は下の「詳しい説明」にあります。

## 注意

- root か、自分でOSイメージを作ることが前提です。ブートローダーはアンロックした状態です。
- カードを端末に移したあとは、改札や支払いでチップがリーダーと直接やり取りするので、サーバーは通しません。そのため後で機種名が変わっても、端末にあるカードはそのまま使えます。機種名が関係するのは、チャージ・残高更新・再移行のようにネットにつなぐ操作だけです。
- この文書は Google Play Integrity の回避を扱いません。

---

## 詳しい説明（開発者と AI エージェント向け）

環境：ColorOS 17（Find N5 SG、CPH2671_11.F.10）のシステムを、razr 50 ultra（XT2451-5、arcfox、SM8635、ST54L NFC + 内蔵 eSE1）の純正 vendor とカーネルの上で動かしています。クラス名やプロパティ名はこの版のものです。版によって変わるので、先に自分のイメージで検索してください。

### 手順 1：純正の FeliCa 部品を持ってくる
- **純正の product パーティションから残すもの：**
  - `etc/felica/{common,mfm,mfs}.cfg`（純正とバイト単位で同じ内容）
  - `priv-app/MobileFeliCa*`
  - FeliCa の sysconfig と `enable-disable-packages`
- **純正の system_ext から持ってくるもの：**
  - `etc/init/felica-addon.rc`
  - `etc/init/init.st.nfc.rc`。`ro.vendor.hw.nfc=ese_st` を見て `ro.hw.nfc.vendor=st`、`persist.nfc_cfg.config_file_name`（`libnfc-nci-st-felica.conf` を指す）、`ro.vendor.hw.felica=true` を設定します。これがないと `felica-addon.rc` が動かず、チップの初期化に失敗します（`MFI_SIGN_IN_AND_CHIP_INIT`、030203）。
  - 新しいOSに `libnfc_vendor_extn_st.so` がない場合は、rc から `persist.nfc_vendor_extn.lib_file_name` の行を消します。
- **vintf：** 純正の eSE1 HAL 宣言 `felica-ese1.xml` を、新しいOSが読む manifest ディレクトリに置きます（今回は odm に置きました）。

### 手順 2：eSE1 の HAL を `com.android.se` より先に起動する
- **症状：** `com.android.se` のログに `No HAL implementation for eSE1` が出て、ターミナルが SIM1 と SIM2 だけになります。
- **原因：**
  - `felica-addon.rc` が `vendor.secure_element` を起動するのは `boot_completed` になってからです。
  - OPPO の SecureElementService は、自分が起動したときに一度しかターミナルを列挙しません。
- **対処：** 次の rc を追加します。
  ```
  on property:init.svc.st_nfc_aidl_service=running && property:ro.vendor.hw.felica=true
      start vendor.secure_element
  ```
- **その場での確認：** `killall com.android.se` で再起動させると列挙し直し、`addTerminal eSE1 succeed` が出ます。

### 手順 3：GP FeliCa を有効にする
- `OplusSeAccessController.isAppAllowToAccessESE` は、初期状態では OPPO の許可リストにあるアプリしか通しません。
- build.prop に `ro.oplus.nfc.gpfelica.support=true` を加えると、チップ内の ARA ルールで判定するようになります。おサイフケータイの署名 SHA-1 `1ECA204F4E611817FDE8FAA37BD747DDEB96BCFB` は、もともと ARA ルールに入っています。

### 手順 4：`OplusTerminal.activateEseSwpIfNeeded` を何もしないようにする（最重要）
- **場所：** `com.android.se`（`/system/app/SecureElement/SecureElement.apk`）の `com.oplus.se.OplusTerminal`
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
  ```
- **原因：**
  - チップの CPLC が `9F7F2A4750`（ST）で始まると、このメソッドは `VendorNfcAdapter.getVendorNfcAdapter()` を呼び、OPPO の NFC サービスに「vendor」インターフェースを求めて SWP を開こうとします。
  - 他社の NFC スタックにはこのインターフェースがないので、`UnsupportedOperationException` になります（ログ：`could not retrieve VENDOR NFC service`）。
  - 例外がチャネルを開いてから閉じるまでの間で起きるため、次の2つが起きます。
    1. **論理チャネルがリークする。** Qualcomm の SE HAL が `max supported logical channels are already opened` を返し、3回目以降は開けなくなります。
    2. **ARA ルールの読み込みも失敗する。** その後はすべてのアプリが `Deny access when no ARA rules available`、つまり 030203 になります。
- **対処：** メソッドの先頭ですぐ return します。SWP はベンダーの ST HAL が自分で処理します。
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
      .locals 2
      # no OPPO vendor NFC service here; the ST HAL handles SWP
      return-void
  ```
- **作り方：** apktool で逆アセンブル → smali を修正 → 再ビルド → 新しい `classes*.dex` だけを元の APK に差し替え、署名ブロックはそのまま → このアプリの oat を削除。スクリプト：`scripts/17-se-build.ps1`、`tools/apk_swapdex.py`
- **リークしたチャネルの解放（端末の再起動は不要）：**
  ```
  setprop ctl.restart vendor.secure_element
  killall com.android.se
  ```
- **勧めない回避策：** global 設定の `EseCplc`（キャッシュされた CPLC）を別の値にすると、この処理を飛ばせます。ただし別の問題が残るので、CPLC は本物のままにしてコードを直してください。
- **確認できたこと：**
  - おサイフケータイがチップの初期化を通過しました。FeliCa AID `A0000006800200007F01…` が正常に開閉し、APDU を千件以上やり取りして My Services まで進みます。
  - VendorNfc のエラー、Deny、チャネル枯渇はどれも出なくなりました。

### 手順 5：機種名を純正の値に戻す（Google ウォレットでの移行・チャージに必要）
- **症状：** チップはずっと正常なのに、`com.google.android.gms.pay.sidecar` で次のエラーが出ます。
  ```
  FWS::createCard ... r5082 m5082NAB11 (MFI_CLIENT_ERROR)
  ```
- **原因：**
  - MobileFeliCaClient の `AccessConfig.createUserAgent` は、すべてのリクエストの User-Agent に `Build.MODEL` を入れます。形式は `MobileFeliCaClient/<ver> (Android <ver>; <...>; <MODEL>)` です。
  - 移植後の `Build.MODEL` は CPH2671 なので、サーバーがこの機種を受け付けません。
- **A/B での確認：** ほかの条件は変えず、resetprop で
  ```
  ro.product{,.vendor,.odm}.{model,brand,manufacturer}
  ```
  を純正の値（`motorola razr 50 ultra` / `motorola` / `motorola`）にして zygote を再起動しました。するとウォレットがすぐに `downloadCard issueCard onSuccess` となり、残高と履歴も戻りました。これで「ブートローダーのアンロックが原因」という可能性は消えます。
- **対処：**
  - ColorOS は `my_manifest/build.prop` で、vendor にある純正の値を OPPO の値に上書きしています。このファイルで上の9つのプロパティを純正の値に戻します（[`scripts/11-patch-n5.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/11-patch-n5.sh) 手順17）。[`scripts/20-check.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/20-check.sh) で漏れをチェックしています。
  - `ro.product.model` だけでは足りません。`Build` のフィールドは、場所によって別の接頭辞のプロパティを読んでいるためです。
- **副作用：** OPPO 純正アプリ（ストア、設定など）は普通に動き、クラッシュバッファにも新しい記録は出ませんでした。
- **システムパーティションを触らない一時的な方法：** Magisk モジュールの `post-fs-data.sh` に次を書きます。
  ```
  for p in ro.product ro.product.vendor ro.product.odm; do
    resetprop -n $p.model "<純正の型番>"; resetprop -n $p.brand <ブランド>; resetprop -n $p.manufacturer <メーカー>
  done
  ```

### 別のOSで同じ種類の問題を探すには
上のクラス名は ColorOS のものです。ほかのOSでは、次のようにして該当するコードを探してください。
- **第4層（セキュアエレメント処理のメーカー独自の手順）**
  1. システムにある `com.android.se`（たいてい `/system/app/SecureElement*`）を逆コンパイルします。
  2. AOSP の `packages/apps/SecureElement` と比べて、追加されているクラスを探します。検索語は `vendor`、`Nfc`、`Swp`、`Cplc`、`activate` などです。
  3. その手順が失敗したときに、チャネルを閉じる処理が飛ばされないか（finally で close しているか）、ARA ルールの読み込みまで巻き込んで失敗しないかを確認します。
  - 「チャネル枯渇」と「ARA ルールなし」のログが同時に出ていれば、ほぼこの層の問題です。
- **第3層（アクセス許可リスト）**
  - `isAppAllowToAccess`、`whitelist`、`AccessController` のようなクラスで、自社アプリだけを通す判定を探します。
  - あわせて、日本向け機種のためのスイッチがあるかどうかも探します。
- **第5層（機種チェック）**
  - 見るべきなのは、最終的な `Build.MODEL` だけです。どのパーティションを書き換えたかは関係ありません。
  - `getprop ro.product.model` が純正の機種名と完全に同じかを確認します。ブランドとメーカーも同じにします。
  - メーカーOSは、自前のパーティションで vendor の値を上書きしていることがよくあります（ColorOS では `my_manifest`）。どの `build.prop` が最後に効いているかを調べてください。
- **カスタムROMに入れ替えただけで、メーカーのセキュアエレメント処理がない場合**は、たいてい第1・2・5層を見れば足ります。

### 調べる順番
```
logcat -b all | grep -iE "SecureElement|OmapiTerminal|eSE1|VendorNfc|ARA|logical channel|felica|FWS::|MFI_"
dumpsys secure_element
```
1. ターミナルの一覧に eSE1 がない → 手順 1、2 に戻る
2. eSE1 はあるが Deny やチャネル枯渇が出る → 手順 3、4
3. チップは正常なのに 5082 が出る → 手順 5
