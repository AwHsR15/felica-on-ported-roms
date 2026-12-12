#!/usr/bin/env python3
"""Check that string_ids of every classes*.dex in an APK are still strictly sorted (ART rejects out-of-order).
Usage: dexsort_check.py app.apk"""
import struct, sys, zipfile

def uleb(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7f) << s; s += 7
        if c < 0x80: return r, i

def strs(d):
    n, off = struct.unpack_from('<II', d, 0x38)
    for k in range(n):
        o, = struct.unpack_from('<I', d, off + 4 * k); _, j = uleb(d, o); e = d.index(b'\0', j)
        yield d[j:e].replace(b'\xc0\x80', b'\0').decode('utf-8', 'surrogatepass').encode('utf-16-be', 'surrogatepass')

bad = 0
with zipfile.ZipFile(sys.argv[1]) as z:
    for name in z.namelist():
        if name.startswith('classes') and name.endswith('.dex'):
            prev = None
            for s in strs(z.read(name)):
                if prev is not None and not prev < s: bad += 1; print(name, 'out of order:', prev[:60], s[:60])
                prev = s
print('ok' if not bad else f'{bad} out of order'); sys.exit(1 if bad else 0)
