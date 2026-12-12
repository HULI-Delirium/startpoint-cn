#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""machoinspect.py - static Mach-O inspector (pure stdlib, no otool/ipsw/macOS needed).

Usage:
  python machoinspect.py <binary>             human readable report
  python machoinspect.py <binary> --json      machine readable
  python machoinspect.py <a> --compare <b>    segment-level diff of two binaries

Reports: header, all load commands, segment/section table, VA->file delta,
per-segment entropy + ABC (AVM2 bytecode) headers, code signature superblob.
"""
import sys, json, math, struct, argparse
from collections import Counter

MH_MAGIC = 0xfeedface
MH_MAGIC_64 = 0xfeedfacf
FAT_MAGIC = 0xcafebabe
FAT_MAGIC_64 = 0xcafebabf

LC = {
    0x1: "LC_SEGMENT", 0x2: "LC_SYMTAB", 0x3: "LC_SYMSEG", 0x4: "LC_THREAD",
    0x5: "LC_UNIXTHREAD", 0xb: "LC_DYSYMTAB", 0xc: "LC_LOAD_DYLIB",
    0xd: "LC_ID_DYLIB", 0xe: "LC_LOAD_DYLINKER", 0x19: "LC_SEGMENT_64",
    0x1b: "LC_UUID", 0x1d: "LC_CODE_SIGNATURE", 0x21: "LC_ENCRYPTION_INFO",
    0x22: "LC_DYLD_INFO", 0x26: "LC_FUNCTION_STARTS", 0x29: "LC_DATA_IN_CODE",
    0x2b: "LC_SOURCE_VERSION", 0x2c: "LC_ENCRYPTION_INFO_64", 0x32: "LC_BUILD_VERSION",
    0x80000022: "LC_DYLD_INFO_ONLY", 0x80000028: "LC_MAIN",
    0x80000033: "LC_DYLD_EXPORTS_TRIE", 0x80000034: "LC_DYLD_CHAINED_FIXUPS",
}

ABC_MINOR_MAJOR = b"\x10\x00\x2e\x00"   # minor=16, major=46


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def s16(b, o):
    return b[o:o + 16].split(b"\x00")[0].decode("ascii", "replace")


def entropy(data):
    if not data:
        return 0.0
    c = Counter(data)
    n = float(len(data))
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def parse_superblob(blob):
    if len(blob) < 12:
        return None
    magic = struct.unpack_from(">I", blob, 0)[0]
    length = struct.unpack_from(">I", blob, 4)[0]
    count = struct.unpack_from(">I", blob, 8)[0]
    if magic not in (0xfade0cc0, 0xfade0b01):
        return {"magic": hex(magic), "error": "not a code signature superblob"}
    subs = []
    for i in range(count):
        off = 12 + i * 8
        if off + 8 > len(blob):
            break
        stype = struct.unpack_from(">I", blob, off)[0]
        soff = struct.unpack_from(">I", blob, off + 4)[0]
        subs.append((stype, soff))
    out = {"magic": hex(magic), "length": length, "blobCount": count, "blobs": []}
    for stype, soff in subs:
        if soff + 8 > len(blob):
            continue
        bmagic = struct.unpack_from(">I", blob, soff)[0]
        blen = struct.unpack_from(">I", blob, soff + 4)[0]
        body = blob[soff:soff + blen]
        name = {0: "CodeDirectory", 1: "Info.plist", 2: "Requirements",
                3: "ResourceDir", 4: "Application", 5: "Entitlements",
                0x10000: "CMS(signature)"}.get(stype, hex(stype))
        entry = {"type": name, "offset": soff, "length": blen, "magic": hex(bmagic)}
        if stype == 0 and len(body) >= 44:
            cd = body
            entry.update({
                "version": hex(struct.unpack_from(">I", cd, 8)[0]),
                "flags": hex(struct.unpack_from(">I", cd, 12)[0]),
                "hashOffset": struct.unpack_from(">I", cd, 16)[0],
                "identOffset": struct.unpack_from(">I", cd, 20)[0],
                "nSpecialSlots": struct.unpack_from(">I", cd, 24)[0],
                "nCodeSlots": struct.unpack_from(">I", cd, 28)[0],
                "codeLimit": struct.unpack_from(">I", cd, 32)[0],
                "hashSize": cd[36], "hashType": cd[37],
                "platform": cd[38], "pageSize": 1 << cd[39],
            })
            io = entry["identOffset"]
            if io < len(cd):
                entry["identifier"] = cd[io:cd.find(b"\x00", io)].decode("utf-8", "replace")
            if entry["version"] != "0x0" and len(cd) >= 56:
                team = struct.unpack_from(">I", cd, 48)[0]
                if 0 < team < len(cd):
                    entry["teamID"] = cd[team:cd.find(b"\x00", team)].decode("utf-8", "replace")
        if stype == 5:
            txt = body.decode("utf-8", "replace")
            i = txt.find("<plist")
            if i >= 0:
                entry["entitlementsXml"] = txt[i:]
        if stype == 1:
            entry["infoPlistNote"] = "sealed copy of Info.plist"
        out["blobs"].append(entry)
    return out


def parse(path):
    data = open(path, "rb").read()
    r = {"path": path, "size": len(data)}
    magic = u32(data, 0)
    if magic in (FAT_MAGIC, FAT_MAGIC_64):
        n = struct.unpack_from(">I", data, 4)[0]
        r["fat"] = True
        r["archs"] = []
        for i in range(n):
            off = 8 + i * 20
            cputype, cpusub, off2, size = struct.unpack_from(">iiII", data, off)
            r["archs"].append({"cputype": hex(cputype & 0xffffffff), "offset": off2, "size": size})
        return r
    if magic not in (MH_MAGIC, MH_MAGIC_64):
        r["error"] = "not Mach-O (magic 0x%08x)" % magic
        return r
    is64 = magic == MH_MAGIC_64
    r["is64"] = is64
    r["cputype"] = hex(u32(data, 4))
    r["cpusubtype"] = hex(u32(data, 8))
    r["filetype"] = u32(data, 12)
    r["ncmds"] = u32(data, 16)
    r["sizeofcmds"] = u32(data, 20)
    r["flags"] = hex(u32(data, 24))
    hdr = 32 if is64 else 28
    off = hdr
    segs, cmds, dylibs = [], [], []
    sig = None
    enc = None
    for _ in range(r["ncmds"]):
        if off + 8 > len(data):
            break
        cmd = u32(data, off)
        cmdsize = u32(data, off + 4)
        name = LC.get(cmd, hex(cmd))
        cmds.append({"cmd": name, "cmdsize": cmdsize})
        if name == "LC_SEGMENT_64":
            seg = {
                "segname": s16(data, off + 8),
                "vmaddr": u64(data, off + 24),
                "vmsize": u64(data, off + 32),
                "fileoff": u64(data, off + 40),
                "filesize": u64(data, off + 48),
                "maxprot": u32(data, off + 56),
                "initprot": u32(data, off + 60),
                "nsects": u32(data, off + 64),
                "flags": u32(data, off + 68),
                "sections": [],
            }
            body = data[seg["fileoff"]:seg["fileoff"] + seg["filesize"]]
            seg["entropy"] = round(entropy(body[:min(len(body), 4 << 20)]), 3)
            seg["firstBytes"] = body[:32].hex(" ")
            seg["abcHeaders"] = body.count(ABC_MINOR_MAJOR)
            seg["vaDelta"] = hex(seg["vmaddr"] - seg["fileoff"]) if seg["fileoff"] else None
            for i in range(seg["nsects"]):
                so = off + 72 + i * 80
                if so + 80 > len(data):
                    break
                seg["sections"].append({
                    "sectname": s16(data, so),
                    "segname": s16(data, so + 16),
                    "addr": hex(u64(data, so + 32)),
                    "size": u64(data, so + 40),
                    "offset": u32(data, so + 48),
                    "flags": hex(u32(data, so + 64)),
                })
            segs.append(seg)
        elif name in ("LC_CODE_SIGNATURE",):
            sig = {"dataoff": u32(data, off + 8), "datasize": u32(data, off + 12)}
        elif name in ("LC_ENCRYPTION_INFO_64", "LC_ENCRYPTION_INFO"):
            enc = {"cryptoff": u32(data, off + 8), "cryptsize": u32(data, off + 12),
                   "cryptid": u32(data, off + 16)}
        elif name in ("LC_LOAD_DYLIB", "LC_ID_DYLIB"):
            dylibs.append(s16(data, off + (24 if is64 else 20)))
        elif name == "LC_MAIN":
            pass
        elif name == "LC_UUID":
            r["uuid"] = data[off + 8:off + 24].hex()
        elif name == "LC_SYMTAB":
            r["symtab"] = {"symoff": u32(data, off + 8), "nsyms": u32(data, off + 12),
                           "stroff": u32(data, off + 16), "strsize": u32(data, off + 20)}
        elif name in ("LC_DYLD_INFO", "LC_DYLD_INFO_ONLY"):
            r["dyldInfo"] = {"rebase": [u32(data, off + 8), u32(data, off + 12)],
                             "bind": [u32(data, off + 16), u32(data, off + 20)],
                             "weak": [u32(data, off + 24), u32(data, off + 28)],
                             "lazy": [u32(data, off + 32), u32(data, off + 36)],
                             "export": [u32(data, off + 40), u32(data, off + 44)]}
        off += cmdsize
    r["segments"] = segs
    r["segmentCount"] = len(segs)
    r["loadDylibs"] = dylibs
    r["dylibCount"] = len(dylibs)
    if enc:
        r["encryptionInfo"] = enc
    if sig:
        r["codeSignature"] = dict(sig)
        end = sig["dataoff"] + sig["datasize"]
        r["codeSignature"]["withinFile"] = end <= len(data)
        if r["codeSignature"]["withinFile"]:
            sb = parse_superblob(data[sig["dataoff"]:end])
            if sb:
                r["codeSignature"]["superblob"] = sb
    r["vaDeltas"] = sorted({s["vaDelta"] for s in segs if s["vaDelta"]})
    r["bcHeaders"] = sum(s["abcHeaders"] for s in segs)
    return r


def show(r):
    if r.get("error"):
        print("ERROR:", r["error"]); return
    if r.get("fat"):
        print("FAT binary, archs:", len(r["archs"]))
        for a in r["archs"]:
            print("  cputype %s offset %d size %d" % (a["cputype"], a["offset"], a["size"]))
        return
    print("file            :", r["path"])
    print("size            :", r["size"])
    print("cputype/subtype :", r["cputype"], r["cpusubtype"], "(0x0100000c = arm64)")
    print("filetype        :", r["filetype"], "(2 = MH_EXECUTE)")
    print("ncmds/sizeofcmds: %d / %d" % (r["ncmds"], r["sizeofcmds"]))
    print("uuid            :", r.get("uuid"))
    print("va deltas       :", ", ".join(r["vaDeltas"]))
    print("dylibs          :", r["dylibCount"])
    if r.get("encryptionInfo"):
        print("cryptid         :", r["encryptionInfo"]["cryptid"], "(0 = not encrypted)")
    print()
    print("%-16s %6s %10s %10s %10s %5s %6s %5s  %s" % (
        "segment", "nsect", "vmaddr", "vmsize", "fileoff", "filesize", "prot", "ent", "sections / first bytes"))
    for s in r["segments"]:
        secs = ",".join("%s,%s" % (x["segname"], x["sectname"]) for x in s["sections"]) or "-"
        print("%-16s %6d 0x%08x %10d %10d %10d %4d %6.3f  %s" % (
            s["segname"], s["nsects"], s["vmaddr"], s["vmsize"], s["fileoff"],
            s["filesize"], s["initprot"], s["entropy"], secs))
        abc = ""
        if s["abcHeaders"]:
            abc = "   ABC:%d" % s["abcHeaders"] if s["abcHeaders"] <= 20 else "   ABC:%d (noisy: 4-byte pattern has false positives)" % s["abcHeaders"]
        print("%-16s %s" % ("", "  first: " + s["firstBytes"] + abc))
    print()
    if r.get("codeSignature"):
        cs = r["codeSignature"]
        print("LC_CODE_SIGNATURE: off %d size %d withinFile %s" % (cs["dataoff"], cs["datasize"], cs["withinFile"]))
        sb = cs.get("superblob")
        if sb:
            print("  superblob length %d, %d blobs" % (sb["length"], sb["blobCount"]))
            for b in sb["blobs"]:
                extra = ""
                if "identifier" in b:
                    extra = " identifier=%s team=%s codeLimit=%d slots=%d special=%d hash=%d bytes page=%d" % (
                        b.get("identifier"), b.get("teamID"), b["codeLimit"], b["nCodeSlots"],
                        b["nSpecialSlots"], b["hashSize"], b["pageSize"])
                print("    %-16s off %-8d len %-8d%s" % (b["type"], b["offset"], b["length"], extra))
            for b in sb["blobs"]:
                if "entitlementsXml" in b:
                    print("  entitlements:")
                    for line in b["entitlementsXml"].splitlines():
                        print("   ", line)


def compare(a, b):
    if a.get("error") or b.get("error"):
        print("parse error"); return
    print("%-16s %10s %10s  %10s %10s" % ("segment", "old off", "new off", "old size", "new size"))
    ma = {s["segname"]: s for s in a["segments"]}
    mb = {s["segname"]: s for s in b["segments"]}
    for name in sorted(set(ma) | set(mb)):
        x, y = ma.get(name), mb.get(name)
        print("%-16s %10s %10s  %10s %10s" % (
            name,
            x["fileoff"] if x else "-", y["fileoff"] if y else "-",
            x["filesize"] if x else "-", y["filesize"] if y else "-"))
    print()
    print("ncmds      : %d -> %d" % (a["ncmds"], b["ncmds"]))
    print("segments   : %d -> %d" % (a["segmentCount"], b["segmentCount"]))
    print("file size  : %d -> %d (+%d)" % (a["size"], b["size"], b["size"] - a["size"]))
    extra = sum(s["filesize"] for n, s in mb.items() if n not in ma)
    print("new seg sum: %d" % extra)
    cs_a, cs_b = a.get("codeSignature"), b.get("codeSignature")
    if cs_a and cs_b:
        print("sig off    : %d -> %d ; sig size %d -> %d" % (
            cs_a["dataoff"], cs_b["dataoff"], cs_a["datasize"], cs_b["datasize"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--compare")
    a = ap.parse_args()
    r = parse(a.binary)
    if a.compare:
        compare(r, parse(a.compare)); return
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        show(r)


if __name__ == "__main__":
    main()
