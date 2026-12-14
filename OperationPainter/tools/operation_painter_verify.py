"""Offline release gates. Read-only comparison against the accepted reference."""
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile
from lupa.lua54 import LuaRuntime
from operation_painter_runtime import ROOT, PREFIX, TESTS

PROJECT = ROOT.parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(file):
    return json.loads(file.read_text('utf8'))


def pack(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name,data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name,(2026,12,14,0,0,0)),data,
                       compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return out.getvalue()
