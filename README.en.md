# FeliCa on custom and ported ROMs: why Suica breaks and how to fix it

[中文](README.zh.md) | [日本語](README.ja.md) | [English](README.en.md)

## In short

Replace the system on a Japanese phone (a custom ROM, or a vendor ROM ported from another brand) and Suica and Osaifu-Keitai can stop working, even though the FeliCa chip is still there. There are five layers that can break:

1. the stock config files;
2. the order in which the chip service starts;
3. the new ROM's access whitelist;
4. vendor-only steps in the new ROM's secure-element service;
5. the FeliCa server checking the device model.

This guide explains how to check and fix each one. We worked through all five on ColorOS 17 running on a Motorola razr 50 ultra: Osaifu-Keitai completes its setup, and Google Wallet takes the Suica card in, which then works at the gates.

## How this differs from existing guides

- Most guides cover "enable FeliCa on a non-Japanese Pixel". There the phone has no FeliCa licence, so the guides edit config files and the model ID.
- This guide covers **licensed Japanese phones that break after a system change**. Two parts are barely documented anywhere:
  - layer 4: a vendor secure-element service that leaks chip channels and breaks the access check;
  - layer 5: the server refusing to issue cards based on the model (error 5082).
- It is useful if you:
  - port ColorOS / OxygenOS / realme UI / HyperOS or another vendor ROM to a Japanese FeliCa phone;
  - changed the model name on a custom ROM and Suica transfers started to fail (layer 5);
  - write or modify a SecureElementService (layer 4: the channel leak can happen in any OMAPI implementation).

## Errors you will see

| Where | Symptom |
|---|---|
| Osaifu-Keitai | error **030203**, setup fails |
| Google Wallet | cannot add a card; a Suica transfer says some transit cards could not be transferred, and the log shows **5082** |
| logcat | `No HAL implementation for eSE1`, `could not retrieve VENDOR NFC service`, `Deny access when no ARA rules available`, `max supported logical channels are already opened`, `FWS::createCard ... r5082 m5082NAB11` |

## Four causes, all must be fixed

1. **The stock FeliCa config and NFC init script were replaced.** Bring the stock ones back unchanged.
2. **The FeliCa chip (eSE1) service starts too late.** The new ROM's secure-element service only looks for chips once, when it starts, so it misses eSE1. Start the chip service earlier.
3. **The new ROM lets only its own whitelisted apps use the chip.** Turn on the switch it has for Japanese models.
4. **The new ROM tries to "open" the chip in a way only its own hardware supports.** When that fails, it uses up the chip's channels and gets the permission check wrong. This is the root cause of 030203; skip that step.

After these four, Osaifu-Keitai works. To also **transfer or top up** cards in Google Wallet, add one more:

5. **Report the stock model name.** The FeliCa server only issues cards to certified models.

The exact steps are in the detailed section below.

## Caveats

- You need root or your own system build, and the bootloader is unlocked.
- Once the card is on the phone, gates and readers talk to the chip directly, without the server. So a card already on the phone keeps working even if the model name changes later. Only online actions (top-up, balance refresh, another transfer) depend on the model name.
- This document does not cover bypassing Google Play Integrity.

---

## Details (for developers and AI agents)

Setup: ColorOS 17 system partitions (Find N5 SG, CPH2671_11.F.10) running on the razr 50 ultra's stock vendor and kernel (XT2451-5, arcfox, SM8635, ST54L NFC with embedded eSE1). Class and property names below are from this build; other builds may differ, so search your own image first.

### Step 1: keep the stock FeliCa pieces
- **From stock product, keep:**
  - `etc/felica/{common,mfm,mfs}.cfg`, byte-identical to stock;
  - `priv-app/MobileFeliCa*`;
  - the FeliCa sysconfig and `enable-disable-packages`.
- **From stock system_ext, bring:**
  - `etc/init/felica-addon.rc`;
  - `etc/init/init.st.nfc.rc`. From `ro.vendor.hw.nfc=ese_st` it sets `ro.hw.nfc.vendor=st`, `persist.nfc_cfg.config_file_name` (pointing at `libnfc-nci-st-felica.conf`) and `ro.vendor.hw.felica=true`. Without it `felica-addon.rc` never fires and chip setup fails (`MFI_SIGN_IN_AND_CHIP_INIT`, 030203).
  - If the new system lacks `libnfc_vendor_extn_st.so`, drop the `persist.nfc_vendor_extn.lib_file_name` line from the rc.
- **vintf:** put the stock eSE1 HAL declaration `felica-ese1.xml` in a manifest directory the new system reads. We used odm.

### Step 2: start the eSE1 HAL before `com.android.se`
- **Symptom:** `com.android.se` logs `No HAL implementation for eSE1`, and only SIM1 and SIM2 are listed as terminals.
- **Cause:**
  - `felica-addon.rc` starts `vendor.secure_element` only at `boot_completed`.
  - OPPO's SecureElementService lists terminals once, when it starts.
- **Fix:** add this rc:
  ```
  on property:init.svc.st_nfc_aidl_service=running && property:ro.vendor.hw.felica=true
      start vendor.secure_element
  ```
- **Quick check:** after `killall com.android.se` it restarts, lists terminals again and logs `addTerminal eSE1 succeed`.

### Step 3: enable GP FeliCa
- `OplusSeAccessController.isAppAllowToAccessESE` lets only OPPO-whitelisted apps through by default.
- With `ro.oplus.nfc.gpfelica.support=true` in build.prop, access follows the ARA rules on the chip. The Osaifu-Keitai signing cert SHA-1 `1ECA204F4E611817FDE8FAA37BD747DDEB96BCFB` is already in those rules.

### Step 4: make `OplusTerminal.activateEseSwpIfNeeded` a no-op (the key fix)
- **Location:** `com.oplus.se.OplusTerminal` in `com.android.se` (`/system/app/SecureElement/SecureElement.apk`):
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
  ```
- **Cause:**
  - When the chip's CPLC starts with `9F7F2A4750` (ST), this method calls `VendorNfcAdapter.getVendorNfcAdapter()` to ask OPPO's NFC service for its "vendor" interface and open SWP.
  - Other vendors' NFC stacks have no such interface, so it throws `UnsupportedOperationException` (log: `could not retrieve VENDOR NFC service`).
  - The exception lands between opening and closing a channel, so two things happen:
    1. **Logical channels leak.** The Qualcomm SE HAL returns `max supported logical channels are already opened`, and after 3 attempts no channel opens any more.
    2. **The ARA rule read fails too.** From then on every app gets `Deny access when no ARA rules available`, which is 030203.
- **Fix:** return at the top of the method. The vendor ST HAL handles SWP itself.
  ```
  .method public activateEseSwpIfNeeded(Ljava/util/Map;)V
      .locals 2
      # no OPPO vendor NFC service here; the ST HAL handles SWP
      return-void
  ```
- **How:**
  1. Disassemble with apktool, edit the smali, rebuild.
  2. Swap only the new `classes*.dex` into the original APK, keeping its signing block.
  3. Delete the app's oat directory.

  Scripts: `scripts/17-se-build.ps1`, `tools/apk_swapdex.py`.
- **Clear channels that already leaked (no reboot):**
  ```
  setprop ctl.restart vendor.secure_element
  killall com.android.se
  ```
- **Workaround not recommended:** setting the global setting `EseCplc` (cached CPLC) to another value skips this step but leaves other problems. Keep the real CPLC and fix the code.
- **Result:**
  - Osaifu-Keitai passes chip setup. FeliCa AID `A0000006800200007F01…` opens and closes, over a thousand APDUs go through, and the app reaches My Services.
  - No more VendorNfc errors, denials or full channels.

### Step 5: report the stock model (needed for Google Wallet transfer and top-up)
- **Symptom:** the chip works throughout, but `com.google.android.gms.pay.sidecar` logs
  ```
  FWS::createCard ... r5082 m5082NAB11 (MFI_CLIENT_ERROR)
  ```
- **Cause:**
  - MobileFeliCaClient's `AccessConfig.createUserAgent` puts `Build.MODEL` in the User-Agent of every request: `MobileFeliCaClient/<ver> (Android <ver>; <...>; <MODEL>)`.
  - After the port `Build.MODEL` is CPH2671, and the server does not accept that model.
- **A/B test:** with everything else unchanged, set
  ```
  ro.product{,.vendor,.odm}.{model,brand,manufacturer}
  ```
  to stock values (`motorola razr 50 ultra` / `motorola` / `motorola`) with resetprop, then restart zygote. Wallet immediately logged `downloadCard issueCard onSuccess`, and the balance and history came back. This rules out the unlocked bootloader as the cause.
- **Fix:**
  - ColorOS overrides the stock vendor values with OPPO's in `my_manifest/build.prop`. Set those 9 properties back to stock there ([`scripts/11-patch-n5.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/11-patch-n5.sh) step 17); [`scripts/20-check.sh`](https://github.com/AwHsR15/cross-vendor-android-porting/blob/main/examples/razr50ultra-coloros17/scripts/20-check.sh) guards it.
  - Setting only `ro.product.model` is not enough: different `Build` fields read properties with different prefixes.
- **Side effects:** OPPO's own apps (store, Settings and others) ran normally, and no new crashes appeared in the crash buffer.
- **Temporary method without touching system partitions:** in a Magisk module's `post-fs-data.sh`:
  ```
  for p in ro.product ro.product.vendor ro.product.odm; do
    resetprop -n $p.model "<stock model>"; resetprop -n $p.brand <brand>; resetprop -n $p.manufacturer <maker>
  done
  ```

### Finding the same problems in other systems
The class names above come from ColorOS. In another system, find the matching code like this:

- **Layer 4 (vendor-only steps in the secure-element service):**
  1. Decompile `com.android.se` (usually `/system/app/SecureElement*`).
  2. Diff it against AOSP `packages/apps/SecureElement`. In the extra classes, search for `vendor`, `Nfc`, `Swp`, `Cplc` and `activate`.
  3. Check two things: whether a failure in those steps skips closing the channel (is `close` in a `finally`?), and whether it also makes the ARA rule read fail.
  - Seeing "channels full" and "no ARA rules" in the log together almost always means this layer.
- **Layer 3 (access whitelist):** look for classes like `isAppAllowToAccess`, `whitelist` or `AccessController`. Find the check that only lets the vendor's own apps through, and any switch meant for Japanese models.
- **Layer 5 (model check):**
  - Only the final `Build.MODEL` matters, not which partition you changed.
  - Make sure `getprop ro.product.model` exactly matches the stock model, and set brand and manufacturer to match too.
  - Vendor ROMs often override the vendor values from their own partition (ColorOS uses `my_manifest`). Find which `build.prop` wins.
- **Plain custom ROM without a vendor secure-element service:** usually only layers 1, 2 and 5 apply.

### Troubleshooting order
```
logcat -b all | grep -iE "SecureElement|OmapiTerminal|eSE1|VendorNfc|ARA|logical channel|felica|FWS::|MFI_"
dumpsys secure_element
```
1. eSE1 is not in the terminal list → back to steps 1 and 2.
2. eSE1 is there, but you see denials or full channels → steps 3 and 4.
3. The chip works but you get 5082 → step 5.
