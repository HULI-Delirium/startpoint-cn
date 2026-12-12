#!/usr/bin/env python3
"""把测试客户端 SWF 里的服务端地址 :8001 改成 :18001。

只动 ABC 常量池里的字符串字面量：字符串按 U30 长度前缀存放，
改长 1 字节后重建该 ABC，再修正 DoABC 标签长度与 SWF 文件长度。
ABC 内部对常量池只按索引引用，不存在指向池内字节的绝对偏移，所以整体位移是安全的。
"""
import struct
import sys
import zipfile
import zlib

OLD_SUFFIX = b":8001"
NEW_SUFFIX = b":18001"
NEEDLE = b"124.222.203.221:8001"


def u30(buf, p):
    v = 0
    for i in range(5):
        b = buf[p + i]
        v |= (b & 0x7F) << (7 * i)
        if not b & 0x80:
            return v, p + i + 1
    raise ValueError("bad u30")


def enc_u30(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def string_pool(buf):
    """返回 (pool_start, pool_end, [strings])。"""
    p = 0
    p += 4  # minor, major
    for _ in range(2):  # int pool, uint pool
        cnt, p = u30(buf, p)
        for _ in range(max(0, cnt - 1)):
            _, p = u30(buf, p)
    cnt, p = u30(buf, p)
    p += (max(0, cnt - 1)) * 8  # doubles
    start = p
    cnt, count_end = u30(buf, p)
    p = count_end
    strings = []
    for _ in range(max(0, cnt - 1)):
        n, p = u30(buf, p)
        strings.append((p, n))
        p += n
    return (start, count_end, p, strings)


def patch_abc(abc):
    start, count_end, end, strings = string_pool(abc)
    changed = 0
    out = bytearray(abc[:start])
    out += abc[start:count_end]
    for off, n in strings:
        s = abc[off:off + n]
        if NEEDLE in s:
            s = s.replace(OLD_SUFFIX, NEW_SUFFIX)
            changed += 1
        out += enc_u30(len(s))
        out += s
    # 池之后（命名空间/多重名/方法/类/方法体）原样保留
    out += abc[end:]
    return bytes(out), changed


def parse_tags(buf):
    nbits = buf[0] >> 3
    rect = (5 + 4 * nbits + 7) // 8
    pos = rect + 4
    tags = []
    while pos + 2 <= len(buf):
        at = pos
        cl = struct.unpack_from("<H", buf, pos)[0]
        pos += 2
        code, ln = cl >> 6, cl & 0x3F
        hdr = 2
        if ln == 0x3F:
            ln = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
            hdr = 6
        tags.append((code, at, hdr, ln))
        pos += ln
        if code == 0:
            break
    return tags, pos


def main(src_apk, dst_swf):
    z = zipfile.ZipFile(src_apk)
    raw = z.read("assets/worldflipper_android_release.swf")
    assert raw[:3] == b"CWS"
    body = zlib.decompress(raw[8:])
    tags, _ = parse_tags(body)

    pieces = []
    cursor = 0
    total_changed = 0
    for code, at, hdr, ln in tags:
        if code != 82:
            continue
        body_start = at + hdr
        payload = body[body_start:body_start + ln]
        flags = payload[:4]
        nend = payload.index(b"\x00", 4)
        name = payload[4:nend]
        abc = payload[nend + 1:]
        new_abc, ch = patch_abc(abc)
        if not ch:
            continue
        total_changed += ch
        new_payload = flags + name + b"\x00" + new_abc
        new_len = len(new_payload)
        if hdr == 2 and new_len >= 0x3F:
            new_hdr = struct.pack("<H", (code << 6) | 0x3F) + struct.pack("<I", new_len)
        elif hdr == 6:
            new_hdr = struct.pack("<H", (code << 6) | 0x3F) + struct.pack("<I", new_len)
        else:
            new_hdr = struct.pack("<H", (code << 6) | new_len)
        pieces.append((at, at + hdr + ln, new_hdr + new_payload))
        print(f"  DoABC @{at} {name.decode('utf8','replace')}: {ln} -> {new_len} ({ch} strings)")

    if not pieces:
        print("no abc changed")
        return 1

    out = bytearray()
    cursor = 0
    for at, end, replacement in pieces:
        out += body[cursor:at]
        out += replacement
        cursor = end
    out += body[cursor:]

    header = b"CWS" + raw[3:4] + struct.pack("<I", len(out) + 8)
    comp = zlib.compress(bytes(out), 9)
    print("chars changed:", total_changed, "swf", len(raw), "->", len(header) + len(comp))
    with open(dst_swf, "wb") as f:
        f.write(header + comp)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
