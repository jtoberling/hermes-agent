# TEMPORARY proof probe for #168081 — never merges.
# probe <src> <dest_dir> <label>: raw Win32 CopyFileW of the EFS source into dest_dir (error code
# behind Node's "UNKNOWN ... copyfile"), a plain read of the source, and Python's shutil.copy2.
import ctypes
import json
import os
import shutil
import sys
import uuid
from ctypes import wintypes

src, dest_dir, label = sys.argv[1], sys.argv[2], sys.argv[3]
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CopyFileW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.BOOL]
k32.CopyFileW.restype = wintypes.BOOL
k32.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
k32.GetFileAttributesW.restype = wintypes.DWORD
ENC = 0x4000

out = {"label": label, "dest_dir": dest_dir, "src_encrypted": bool(os.stat(src).st_file_attributes & ENC)}
try:
    with open(src, "rb") as f:
        out["src_read_bytes"] = len(f.read())
except OSError as e:
    out["src_read_error"] = str(e)
dst = os.path.join(dest_dir, f"win32-{uuid.uuid4().hex[:8]}.ps1")
ok = k32.CopyFileW(src, dst, False)
out["CopyFileW"] = {"ok": bool(ok), "GetLastError": 0 if ok else ctypes.get_last_error()}
if ok:
    out["CopyFileW"]["dest_encrypted"] = bool(os.stat(dst).st_file_attributes & ENC)
try:
    d2 = os.path.join(dest_dir, f"py-{uuid.uuid4().hex[:8]}.ps1")
    shutil.copy2(src, d2)
    out["shutil_copy2"] = {"ok": True, "dest_encrypted": bool(os.stat(d2).st_file_attributes & ENC)}
except OSError as e:
    out["shutil_copy2"] = {"ok": False, "winerror": getattr(e, "winerror", None), "error": str(e)}
print("PYRESULT " + json.dumps(out))
