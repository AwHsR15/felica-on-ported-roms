# Build the patched OPPO SecureElement (com.android.se): OplusTerminal.activateEseSwpIfNeeded becomes a no-op
# (razr's NFC has no OPPO "vendor" interface; the call throws, leaks eSE channels and denies FeliCa access).
# Keeps OPPO's signing block like 16-sysui-build.ps1. Output: overlay-build\SecureElement-razr.apk
$ErrorActionPreference = 'Stop'
$R = 'D:\Claude\coloros-port'; $JDK = 'C:\Program Files\Java\jdk-17\bin'; $BT = "$env:LOCALAPPDATA\Android\Sdk\build-tools\36.0.0"
$APKTOOL = "$R\..\tools\apktool\apktool_3.0.3.jar"; $SRC = "$R\re\jx\SecureElement.apk"; $D = "$R\re\se-smali"
$f = "$D\smali\com\oplus\se\OplusTerminal.smali"
$t = [IO.File]::ReadAllText($f)
if ($t -notmatch 'razr-port') {
  $old = ".method public activateEseSwpIfNeeded(Ljava/util/Map;)V`n    .locals 2`n"
  if (-not $t.Contains($old)) { $old = $old.Replace("`n", "`r`n") }
  if (-not $t.Contains($old)) { throw 'activateEseSwpIfNeeded header not found' }
  $t = $t.Replace($old, $old + "`n    # razr-port: no OPPO vendor NFC service on razr, ST HAL does SWP itself`n    return-void`n")
  $tmp = "$f.tmp"; [IO.File]::WriteAllText($tmp, $t); Move-Item -Force $tmp $f
}
Remove-Item -Recurse -Force "$D\build" -ErrorAction SilentlyContinue
& "$JDK\java.exe" '-Djava.io.tmpdir=D:\Claude\tmp' -jar $APKTOOL b $D -o "$R\re\se-built.apk" 2>&1 | Select-String -Pattern 'Exception|rror|Built apk' | ForEach-Object { $_.Line }
if (-not (Test-Path "$D\build\apk\classes.dex")) { throw 'apktool build failed' }
$out = "$R\overlay-build\SecureElement-razr.apk"
$swap = Get-ChildItem "$D\build\apk" -Filter 'classes*.dex' | ForEach-Object { "$($_.Name)=$($_.FullName)" }
py -I "$R\scripts\lib\apk_swapdex.py" $SRC $out @swap
& "$BT\zipalign.exe" -c -P 16 4 $out | Out-Null; if ($LASTEXITCODE) { throw 'zipalign check failed' }
py -I "$R\scripts\lib\dexsort_check.py" $out; if ($LASTEXITCODE) { throw 'dex string order check failed' }
"built: $out  $((Get-FileHash $out).Hash.Substring(0,16))"
