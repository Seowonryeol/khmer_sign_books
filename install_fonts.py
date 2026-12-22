import ctypes
import os
import re
import sys
import urllib.request
import winreg
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

FONT_DIR = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts"
FONT_DIR.mkdir(parents=True, exist_ok=True)

CSS_URL = "https://fonts.googleapis.com/css2?family=Noto+Sans+Khmer:wght@400;500;600;700"
WEIGHT_MAP = {
    "400": ("Noto Sans Khmer (TrueType)", "NotoSansKhmer-Regular.ttf"),
    "500": ("Noto Sans Khmer Medium (TrueType)", "NotoSansKhmer-Medium.ttf"),
    "600": ("Noto Sans Khmer SemiBold (TrueType)", "NotoSansKhmer-SemiBold.ttf"),
    "700": ("Noto Sans Khmer Bold (TrueType)", "NotoSansKhmer-Bold.ttf"),
}

# Classic User-Agent makes Google Fonts return direct .ttf URLs instead of woff2
req = urllib.request.Request(CSS_URL, headers={"User-Agent": "Python-urllib/3.10"})
css = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

blocks = re.findall(r"@font-face\s*\{([^}]+)\}", css)
found = {}
for blk in blocks:
    w_m = re.search(r"font-weight:\s*(\d+)", blk)
    u_m = re.search(r"url\((https://[^)]+\.ttf)\)", blk)
    if w_m and u_m:
        found[w_m.group(1)] = u_m.group(1)

print("Resolved Google Fonts TTF URLs:", list(found.keys()), flush=True)

HWND_BROADCAST = 0xFFFF
WM_FONTCHANGE = 0x001D
reg_path = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"
installed = 0

with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_SET_VALUE) as key:
    for weight, (reg_name, fname) in WEIGHT_MAP.items():
        url = found.get(weight)
        if not url:
            print(f"SKIP {fname}: weight {weight} not found in CSS")
            continue
        dest = FONT_DIR / fname
        try:
            data = urllib.request.urlopen(url, timeout=30).read()
            if len(data) < 10000:
                print(f"WARN {fname}: unexpectedly small ({len(data)} bytes)")
                continue
            dest.write_bytes(data)
            winreg.SetValueEx(key, reg_name, 0, winreg.REG_SZ, str(dest))
            ctypes.windll.gdi32.AddFontResourceW(str(dest))
            installed += 1
            print(f"INSTALLED: {fname} ({len(data):,} bytes) -> {dest}")
        except Exception as e:
            print(f"ERR {fname}: {e}")

ctypes.windll.user32.SendMessageTimeoutW(HWND_BROADCAST, WM_FONTCHANGE, 0, 0, 0x0002, 1000, None)
print(f"DONE: {installed}/{len(WEIGHT_MAP)} Noto Sans Khmer font files installed & registered.")
