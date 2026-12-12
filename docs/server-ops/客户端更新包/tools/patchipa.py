#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patchipa.py - byte-level IPA patcher (pure stdlib). Static only: no device needed.

Typical use:
  # equal-length host swap, e.g. point the client at another server
  python patchipa.py in.ipa out.ipa --replace http://1.2.3.4=http://5.6.7.8

  # bump the version / bundle id inside Info.plist (size may change; signature dies anyway)
  python patchipa.py in.ipa out.ipa --set-plist CFBundleVersion=1.8.47

  # dry run: only report how many times each pattern occurs
  python patchipa.py in.ipa out.ipa --replace a=b --dry-run

  # where does a string live?
  python patchipa.py in.ipa --find pinball.remote --limit 20

Rules:
  * --replace is BYTE-EXACT and requires len(old) == len(new) (URLs are often
    fixed-width buffers or C strings; same length keeps every offset valid).
  * every zip entry is copied with its original compression method, timestamp
    and external attributes, so the IPA layout stays installable.
"""
import sys, os, io, zipfile, plistlib, argparse


def iter_entries(z):
    for info in z.infolist():
        yield info


def rewrite(src, dst, repls, plist_sets, dry_run, verbose):
    zin = zipfile.ZipFile(src)
    report = []
    counts = {old: 0 for old, _ in repls}
    zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) if dst else None
    with (zout if zout is not None else io.BytesIO()) as zf:
        for info in zin.infolist():
            data = zin.read(info.filename)
            name = info.filename
            if name.endswith("/"):
                zi = zipfile.ZipInfo(name, info.date_time)
                zi.compress_type = zipfile.ZIP_STORED
                zi.external_attr = info.external_attr
                zf.writestr(zi, b"")
                continue
            new = data
            hits = []
            for old, rep in repls:
                if old in new:
                    n = new.count(old)
                    new = new.replace(old, rep)
                    counts[old] += n
                    hits.append((old, rep, n))
            if plist_sets and name.endswith("/Info.plist"):
                try:
                    pl = plistlib.loads(data)
                    fmt = plistlib.FMT_BINARY if data[:8] == b"bplist00" else plistlib.FMT_XML
                    changed = {}
                    for k, v in plist_sets:
                        oldv = pl.get(k)
                        typed = v
                        if isinstance(oldv, bool):
                            typed = v.lower() in ("1", "true", "yes")
                        elif isinstance(oldv, int):
                            typed = int(v)
                        elif isinstance(oldv, list):
                            typed = [x for x in v.split("|")] if v else []
                        pl[k] = typed
                        changed[k] = (oldv, typed)
                    new = plistlib.dumps(pl, fmt=fmt)
                    hits.append(("Info.plist", "set: " + ",".join(k for k, _ in plist_sets), 1))
                    report.append(("Info.plist", changed, len(data), len(new)))
                except Exception as e:
                    print("  ! plist patch failed on", name, e)
            if hits:
                for h in hits:
                    if h[0] != "Info.plist":
                        report.append((name, h, 0, 0))
                        if verbose:
                            print("  %-64s %-40s x%d" % (name[-64:], h[0][:40], h[2]))
            if dry_run:
                continue
            zi = zipfile.ZipInfo(name, info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zi.internal_attr = info.internal_attr
            zi.create_system = info.create_system
            zi.comment = info.comment
            if new is data:
                zf.writestr(zi, data)
            else:
                zf.writestr(zi, new)
    return counts, report


def find(src, needle, limit):
    zin = zipfile.ZipFile(src)
    pat = needle.encode()
    total = 0
    for info in zin.infolist():
        if info.filename.endswith("/"):
            continue
        data = zin.read(info.filename)
        n = data.count(pat)
        if n:
            total += n
            print("  %-70s x%d" % (info.filename[-70:], n))
            pos = data.find(pat)
            if n <= limit:
                while pos >= 0 and n > 0:
                    ctx = data[max(0, pos - 30):pos + len(pat) + 30]
                    print("      @%-10d %r" % (pos, ctx))
                    pos = data.find(pat, pos + 1)
                    n -= 1
                    if limit <= 0:
                        break
    print("TOTAL occurrences:", total)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--replace", action="append", default=[], metavar="OLD=NEW")
    ap.add_argument("--set-plist", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--find", metavar="STRING")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    if a.find:
        find(a.src, a.find, a.limit)
        return
    if not a.dst and not a.dry_run:
        ap.error("dst is required unless --find or --dry-run is used")

    repls = []
    for item in a.replace:
        if "=" not in item:
            ap.error("--replace wants OLD=NEW, got %r" % item)
        old, new = item.split("=", 1)
        if len(old) != len(new):
            ap.error("length mismatch: len(%r)=%d != len(%r)=%d "
                     "(same-length only; pad with spaces or use the same host width)" % (old, len(old), new, len(new)))
        repls.append((old.encode(), new.encode()))
    plist_sets = [(k, v) for k, v in (x.split("=", 1) for x in a.set_plist)]

    counts, report = rewrite(a.src, a.dst, repls, plist_sets, a.dry_run, a.verbose)
    print()
    print("replacements:")
    for old, rep in repls:
        print("  %-45s -> %-45s x%d" % (old.decode(), rep.decode(), counts[old]))
    if a.dry_run:
        print("(dry run: nothing written)")
        return
    print("written:", a.dst, os.path.getsize(a.dst), "bytes")
    print("note: any byte change invalidates the original Apple signature - the IPA must be")
    print("      re-signed (zsign / ldid / Sideloadly) before it can be installed.")


if __name__ == "__main__":
    main()
