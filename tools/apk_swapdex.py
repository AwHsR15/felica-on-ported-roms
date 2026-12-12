#!/usr/bin/env python3
"""Replace classes*.dex entries of a platform-signed system APK and keep its original APK Signing Block.

The phone scans system-partition APKs with skipVerify (proven 2026-12-11 with OplusLauncher): the certificates in
the block are read, the content digests are not checked. So the APK keeps its OPPO identity and signature-level
permissions. Entry order, compression method and alignment of every other entry are kept (stored entries: 4 bytes,
stored .so: 16 KiB like the original).
Usage: apk_swapdex.py original.apk out.apk name=path.dex [name=path.dex ...]"""
import struct, sys, zlib

src, dst, repl = sys.argv[1], sys.argv[2], dict(a.split('=', 1) for a in sys.argv[3:])
b = open(src, 'rb').read()
eocd = b.rfind(b'PK\x05\x06'); cd_size, cd_off = struct.unpack_from('<II', b, eocd + 12)
# APK Signing Block sits right before the central directory: ... | size(8) | "APK Sig Block 42"
assert b[cd_off - 16:cd_off] == b'APK Sig Block 42', 'no APK Signing Block'
blk_size, = struct.unpack_from('<Q', b, cd_off - 24); sig_block = b[cd_off - blk_size - 8:cd_off]
entries = []; p = cd_off
while p < cd_off + cd_size:
    nlen, xlen, clen = struct.unpack_from('<HHH', b, p + 28); entries.append(b[p:p + 46 + nlen + xlen + clen]); p += 46 + nlen + xlen + clen
out = bytearray(); newcd = bytearray(); seen = set()
for ce in entries:
    ce = bytearray(ce)
    meth, = struct.unpack_from('<H', ce, 10); crc, csize, usize = struct.unpack_from('<III', ce, 16)
    nlen, xlen, clen = struct.unpack_from('<HHH', ce, 28); loff, = struct.unpack_from('<I', ce, 42)
    name = bytes(ce[46:46 + nlen]).decode()
    lnlen, lxlen = struct.unpack_from('<HH', b, loff + 26)
    lh = bytearray(b[loff:loff + 30]); lname = b[loff + 30:loff + 30 + lnlen]
    data = b[loff + 30 + lnlen + lxlen:loff + 30 + lnlen + lxlen + csize]
    if name in repl:
        assert meth == 0, name + ' must be stored'
        data = open(repl[name], 'rb').read(); seen.add(name)
        crc = zlib.crc32(data) & 0xffffffff; csize = usize = len(data)
    align = (16384 if name.endswith('.so') else 4) if meth == 0 else 1
    hdr_end = len(out) + 30 + lnlen
    pad = (-hdr_end) % align
    struct.pack_into('<IIIHH', lh, 14, crc, csize, usize, lnlen, pad)
    newoff = len(out); out += lh + lname + b'\0' * pad + data
    struct.pack_into('<III', ce, 16, crc, csize, usize); struct.pack_into('<I', ce, 42, newoff)
    newcd += ce
assert seen == set(repl), f'not found: {set(repl) - seen}'
cd_start = len(out) + len(sig_block)
out += sig_block + newcd
e = bytearray(b[eocd:]); struct.pack_into('<II', e, 12, len(newcd), cd_start); out += e
open(dst, 'wb').write(out); print(f'{dst}: {len(out)} bytes, replaced {sorted(seen)}')
