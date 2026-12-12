# AGENTS.md

This repo explains FeliCa / Suica / Osaifu-Keitai failures on Japanese phones running custom or ported ROMs. The worked example is ColorOS 17 on a Motorola razr 50 ultra (ST54L NFC with embedded eSE1, Qualcomm SE HAL).

| Symptom / keyword | Where |
|---|---|
| Osaifu-Keitai 030203, `MFI_SIGN_IN_AND_CHIP_INIT` | `README.en.md` steps 1-4 |
| stock `felica/common.cfg`, `init.st.nfc.rc`, `ro.vendor.hw.felica`, `felica-addon.rc` | step 1 |
| `No HAL implementation for eSE1`, eSE1 missing in `dumpsys secure_element` | step 2; `examples/felica-ese1-early.rc` |
| OEM SE whitelist, `ro.oplus.nfc.gpfelica.support`, `OplusSeAccessController.isAppAllowToAccessESE` | step 3 |
| `could not retrieve VENDOR NFC service`, `VendorNfcAdapter`, `OplusTerminal.activateEseSwpIfNeeded`, CPLC `9F7F2A4750` | step 4; `examples/OplusTerminal.activateEseSwpIfNeeded.smali`; `scripts/17-se-build.ps1` |
| `max supported logical channels are already opened` + `Deny access when no ARA rules available` (OMAPI channel leak) | step 4; section "Finding the same problems in other systems" |
| `FWS::createCard r5082`, `m5082NAB11`, Google Wallet Suica transfer fails, `Build.MODEL`, MobileFeliCaClient User-Agent | step 5; `examples/model-props.sh` |

Notes:
- Class names come from ColorOS 17 CPH2671_11.F.10. In other systems, diff the system's `com.android.se` against AOSP `packages/apps/SecureElement` to find the vendor-added steps.
- This repo does not cover Play Integrity.
