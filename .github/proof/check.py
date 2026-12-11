# TEMPORARY proof checker for #168081 — never merges.
import json
import pathlib
import sys

logs = pathlib.Path(sys.argv[1])
res = {}
for f in sorted(logs.glob("leg-*.log")):
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("RESULT "):
            res[f.stem[4:]] = json.loads(line[7:])
for k, v in res.items():
    print(f"LEG {k}: {json.dumps(v)}")

fails = []


def expect(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


b, h = res.get("base-noefs", {}), res.get("head-noefs", {})
expect(b.get("rawCopyFile", {}).get("code") == "UNKNOWN", "base/no-EFS: raw fs.promises.copyFile fails UNKNOWN")
expect(b.get("stageMsix", {}).get("ok") is False and b["stageMsix"].get("code") == "UNKNOWN"
       and "copyfile" in b["stageMsix"].get("message", ""), "base/no-EFS: stageMsixPackage rejects UNKNOWN copyfile")
expect(b.get("relaunchWaiter", {}).get("copied") is False and "UNKNOWN" in (b["relaunchWaiter"].get("copyError") or ""),
       "base/no-EFS: relaunch waiter cannot copy (UNKNOWN)")
expect(h.get("stageMsix", {}).get("ok") is True and h["stageMsix"].get("stagedBytesEqual") is True,
       "head/no-EFS: stageMsixPackage stages identical bytes and completes")
expect(h.get("relaunchWaiter", {}).get("copied") is True and h["relaunchWaiter"].get("waiterBytesEqual") is True,
       "head/no-EFS: relaunch waiter staged identical bytes")
for leg in ("base-ntfs", "head-ntfs"):
    r = res.get(leg, {})
    expect(r.get("stageMsix", {}).get("ok") is True and r.get("relaunchWaiter", {}).get("copied") is True,
           f"{leg}: control on an EFS-capable TEMP stages fine")
print("SUMMARY " + ("ALL PASS" if not fails else f"{len(fails)} FAIL"))
sys.exit(1 if fails else 0)
