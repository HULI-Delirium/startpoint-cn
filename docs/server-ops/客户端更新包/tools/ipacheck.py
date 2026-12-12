#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ipacheck.py - static IPA inspection / diff / acceptance check (pure stdlib).

No iOS device, no macOS, no Xcode required.

  python ipacheck.py info   <ipa>                      package profile
  python ipacheck.py diff   <old.ipa> <new.ipa>        file-level diff (md5)
  python ipacheck.py verify <ipa> [--expect-segments 19] [--expect-ncmds 82]
                                 [--expect-string http://1.2.3.4] [--forbid-string old.host]
Exit code: 0 = all checks passed, 1 = at least one FAIL.
"""
import sys, os, io, json, zipfile, plistlib, hashlib, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from machoinspect import parse as macho_parse
except Exception:
    macho_parse = None


def open_ipa(path):
    z = zipfile.ZipFile(path)
    return z


def find_app(z):
    names = z.namelist()
    apps = sorted({n.split("/")[1] for n in names if n.startswith("Payload/") and n.count("/") >= 1 and n.split("/")[1].endswith(".app")})
    return apps[0] if apps else None


def read_info(z, app):
    p = "Payload/%s/Info.plist" % app
    if p not in z.namelist():
        return None, p
    return plistlib.loads(z.read(p)), p


def find_binary(z, app, info):
    exe = (info or {}).get("CFBundleExecutable")
    cand = "Payload/%s/%s" % (app, exe) if exe else None
    if cand and cand in z.namelist():
        return cand
    # fallback: biggest non-directory entry directly under the .app
    best, size = None, -1
    for n in z.namelist():
        if n.startswith("Payload/%s/" % app) and n.count("/") == 2 and not n.endswith("/"):
            s = z.getinfo(n).file_size
            if s > size:
                best, size = n, s
    return best


def md5(z, name):
    h = hashlib.md5()
    with z.open(name) as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def cmd_info(args):
    z = open_ipa(args.ipa)
    app = find_app(z)
    print("ipa            :", args.ipa, "(%d bytes)" % os.path.getsize(args.ipa))
    print("entries        :", len(z.namelist()))
    print("app bundle     :", app)
    for n in z.namelist():
        if n.rstrip("/").endswith(("/_CodeSignature/CodeResources", "embedded.mobileprovision")) or "/SC_Info/" in n:
            print("signing file   :", n)
    info, infop = read_info(z, app)
    if info:
        keys = ["CFBundleIdentifier", "CFBundleExecutable", "CFBundleVersion",
                "CFBundleShortVersionString", "MinimumOSVersion", "CFBundleURLTypes"]
        for k in keys:
            v = info.get(k)
            if k == "CFBundleURLTypes":
                try:
                    v = [(t.get("CFBundleURLSchemes") or []) for t in v]
                except Exception:
                    pass
            print("  %-26s %s" % (k, v))
        ats = (info.get("NSAppTransportSecurity") or {}).get("NSAllowsArbitraryLoads")
        print("  %-26s %s" % ("NSAllowsArbitraryLoads", ats))
    b = find_binary(z, app, info)
    print("main binary    :", b)
    if b and macho_parse:
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as t:
            t.write(z.read(b))
            tmp = t.name
        try:
            r = macho_parse(tmp)
            print("  ncmds/segments %d / %d" % (r.get("ncmds", -1), r.get("segmentCount", -1)))
            print("  uuid           %s" % r.get("uuid"))
            print("  filetype       %s" % r.get("filetype"))
            print("  cryptid        %s" % (r.get("encryptionInfo") or {}).get("cryptid"))
            cs = r.get("codeSignature") or {}
            print("  sig off/size   %s / %s" % (cs.get("dataoff"), cs.get("datasize")))
            print("  segments       %s" % ", ".join(s["segname"] for s in r.get("segments", [])))
        finally:
            os.unlink(tmp)


def cmd_diff(args):
    za, zb = open_ipa(args.old), open_ipa(args.new)
    ma = {n: za.getinfo(n) for n in za.namelist()}
    mb = {n: zb.getinfo(n) for n in zb.namelist()}
    changed, added, removed = [], [], []
    for n in sorted(set(ma) & set(mb)):
        if ma[n].file_size != mb[n].file_size:
            changed.append((n, ma[n].file_size, mb[n].file_size))
        elif ma[n].CRC != mb[n].CRC:
            changed.append((n, ma[n].file_size, mb[n].file_size))
    for n in sorted(set(mb) - set(ma)):
        added.append(n)
    for n in sorted(set(ma) - set(mb)):
        removed.append(n)
    print("entries        : %d -> %d" % (len(ma), len(mb)))
    print("changed        : %d" % len(changed))
    for n, a, b in changed:
        print("  %-70s %10d -> %-10d %+d" % (n[-70:], a, b, b - a))
    print("added          : %d   %s" % (len(added), added[:10]))
    print("removed        : %d   %s" % (len(removed), removed[:10]))
    print()
    print("full md5 table : --md5 <out.txt>")
    if args.md5:
        with open(args.md5, "w", encoding="utf-8") as f:
            f.write("# path\tmd5\told_size\tnew_size\tstatus\n")
            for n in sorted(set(ma) | set(mb)):
                s = "same"
                if n in ma and n not in mb:
                    s = "removed"
                elif n not in ma:
                    s = "added"
                else:
                    s = "changed" if (ma[n].file_size != mb[n].file_size or ma[n].CRC != mb[n].CRC) else "same"
                h = md5(zb, n) if n in mb else md5(za, n)
                f.write("%s\t%s\t%s\t%s\t%s\n" % (n, h,
                        ma[n].file_size if n in ma else "",
                        mb[n].file_size if n in mb else "", s))
        print("written:", args.md5)


def cmd_verify(args):
    fails, warns = [], []
    z = open_ipa(args.ipa)

    def check(ok, msg):
        (print("PASS " + msg) if ok else (fails.append(msg), print("FAIL " + msg)))

    names = z.namelist()
    app = find_app(z)
    check(bool(app), "Payload/*.app present (%s)" % app)
    if not app:
        return
    info, infop = read_info(z, app)
    check(info is not None, "Info.plist parses (%s)" % infop)
    if info:
        check(bool(info.get("CFBundleIdentifier")), "CFBundleIdentifier = %s" % info.get("CFBundleIdentifier"))
        check(bool(info.get("CFBundleExecutable")), "CFBundleExecutable = %s" % info.get("CFBundleExecutable"))
        print("INFO version   = %s / %s" % (info.get("CFBundleShortVersionString"), info.get("CFBundleVersion")))
    b = find_binary(z, app, info)
    check(bool(b), "main binary found (%s)" % b)
    if b and macho_parse:
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False) as t:
            t.write(z.read(b)); tmp = t.name
        try:
            r = macho_parse(tmp)
        finally:
            os.unlink(tmp)
        check(not r.get("error"), "Mach-O parses (ncmds=%s)" % r.get("ncmds"))
        if args.expect_ncmds:
            check(r.get("ncmds") == args.expect_ncmds, "ncmds == %d (got %s)" % (args.expect_ncmds, r.get("ncmds")))
        if args.expect_segments:
            check(r.get("segmentCount") == args.expect_segments,
                  "segment count == %d (got %s)" % (args.expect_segments, r.get("segmentCount")))
        check(r.get("encryptionInfo", {}).get("cryptid") in (0, None),
              "cryptid == 0 (decrypted binary)")
        cs = r.get("codeSignature") or {}
        if cs:
            ok = cs["dataoff"] + cs["datasize"] <= r["size"]
            check(ok, "code signature blob inside file")
            sb = cs.get("superblob") or {}
            check(bool(sb.get("blobs")), "superblob parses (%d blobs)" % len(sb.get("blobs", [])))
        if args.expect_string:
            data = z.read(b)
            check(args.expect_string.encode() in data, "binary contains %r" % args.expect_string)
        if args.forbid_string:
            data = z.read(b)
            check(args.forbid_string.encode() not in data, "binary does NOT contain %r" % args.forbid_string)
    if not any("/_CodeSignature/" in n for n in names):
        warns.append("no _CodeSignature/ in package (expected for a repacked build; sign before install)")
    sizes = [z.getinfo(n).file_size for n in names if not n.endswith("/")]
    if 0 in sizes:
        warns.append("%d zero-byte entries" % sizes.count(0))
    print()
    print("package size   :", sum(sizes), "bytes;", len(names), "entries")
    for w in warns:
        print("WARN", w)
    print()
    print("RESULT:", "OK" if not fails else "%d FAILED" % len(fails))
    sys.exit(0 if not fails else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("info"); a1.add_argument("ipa"); a1.set_defaults(func=cmd_info)
    a2 = sub.add_parser("diff"); a2.add_argument("old"); a2.add_argument("new"); a2.add_argument("--md5")
    a2.set_defaults(func=cmd_diff)
    a3 = sub.add_parser("verify"); a3.add_argument("ipa")
    a3.add_argument("--expect-ncmds", type=int); a3.add_argument("--expect-segments", type=int)
    a3.add_argument("--expect-string"); a3.add_argument("--forbid-string")
    a3.set_defaults(func=cmd_verify)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
