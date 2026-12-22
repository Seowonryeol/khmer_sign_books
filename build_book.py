"""
build_book.py
Production Khmer Sign Language Book Builder (Vol 1, 2, 3, 4).
Features:
- Incremental zero-duplication reuse of D:\khmer_sign_books\descriptions_db.json
- Khmer-first layout matching approved sample_20_words.pdf & sample_20_words_4per_page.pdf
- Vol 1 (500, 10 ch, 3/pg, 24.5mm QR)
- Vol 2 (1000, 10 ch, 3/pg, 24.5mm QR)
- Vol 3 (2000, 20 ch, 3/pg, 24.5mm QR)
- Vol 4 (Full ~7840, 35+ ch all <300 words, 4/pg, 20.5mm QR)
- Per-chapter Chrome headless rendering + pypdf merging + exact continuous page numbers
- Cached QR PNGs in D:\khmer_sign_books\qr_cache\
"""
import argparse
import base64
import hashlib
import html as html_lib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageChops
import qrcode
from pypdf import PdfReader, PdfWriter

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(r"D:\khmer_sign_books")
INVENTORY_PATH = BASE_DIR / "raw_inventory.json"
DB_PATH = BASE_DIR / "descriptions_db.json"
LOGO_PATH = Path(r"D:\koica_cambodia_logo.jfif")
QR_CACHE_DIR = BASE_DIR / "qr_cache"
IMG_CACHE_DIR = BASE_DIR / "img_cache"
OUT_DIR = BASE_DIR / "output"
TMP_ROOT = BASE_DIR / "tmp_build"

QR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
IMG_CACHE_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BASE_DIR))
from taxonomy import CAT_10, CAT_20, CAT_35, cat35_to_10, cat35_to_20

VOL_CONFIGS = {
    1: {
        "max_tier": 1,
        "taxonomy": "CAT_10",
        "words_per_page": 3,
        "filename": "Vol1_Khmer_Sign_500.pdf",
        "badge": "ភាគ ១ · ពាក្យសំខាន់ ៥០០ (VOLUME 1 · TOP 500)",
        "title_kh": "សៀវភៅភាសាសញ្ញាខ្មែរ ៥០០",
        "title_en": "Khmer Sign Language Essential 500",
        "title_ko": "핵심 빈출 크메르어 수화 500 (1권)",
        "desc_kh": "សៀវភៅសិក្សាភាសាសញ្ញាខ្មែរសម្រាប់ពាក្យប្រើប្រាស់ញឹកញាប់បំផុត ៥០០ ពាក្យ រួមមានរូបភាព ការពន្យល់ជាភាសាខ្មែរ និងអង់គ្លេស ព្រមទាំងតំណភ្ជាប់វីដេអូ YouTube និងកូដ QR។",
        "desc_sub": "Top 500 most frequently used Khmer Sign Language words with illustrations, Khmer & English prose descriptions, and scannable YouTube QR codes. · 일상·교육 핵심 빈출 크메르어 수화 500단어",
    },
    2: {
        "max_tier": 2,
        "taxonomy": "CAT_10",
        "words_per_page": 3,
        "filename": "Vol2_Khmer_Sign_1000.pdf",
        "badge": "ភាគ ២ · ពាក្យចាំបាច់ ១,០០០ (VOLUME 2 · TOP 1,000)",
        "title_kh": "សៀវភៅភាសាសញ្ញាខ្មែរ ១,០០០",
        "title_en": "Khmer Sign Language Core 1,000",
        "title_ko": "필수 빈출 크메르어 수화 1,000 (2권)",
        "desc_kh": "សៀវភៅសិក្សាភាសាសញ្ញាខ្មែរចំនួន ១,០០០ ពាក្យ ដែលពង្រីកបន្ថែមពីភាគទី ១ ដោយបែងចែកជា ១០ ជំពូកតាមប្រធានបទ រួមជាមួយការពន្យល់កាយវិការ និងកូដ QR វីដេអូ។",
        "desc_sub": "Core 1,000 Khmer Sign Language words expanding Volume 1 across 10 thematic chapters with movement guides and YouTube video QR codes. · 1권 500단어를 포함한 필수 빈출 크메르어 수화 1,000단어",
    },
    3: {
        "max_tier": 3,
        "taxonomy": "CAT_20",
        "words_per_page": 3,
        "filename": "Vol3_Khmer_Sign_2000.pdf",
        "badge": "ភាគ ៣ · ពាក្យកម្រិតខ្ពស់ ២,០០០ (VOLUME 3 · TOP 2,000)",
        "title_kh": "សៀវភៅភាសាសញ្ញាខ្មែរ ២,០០០",
        "title_en": "Khmer Sign Language Advanced 2,000",
        "title_ko": "심화 빈출 크메르어 수화 2,000 (3권)",
        "desc_kh": "សៀវភៅសិក្សាភាសាសញ្ញាខ្មែរចំនួន ២,០០០ ពាក្យ បែងចែកជា ២០ ជំពូកតាមប្រធានបទលម្អិត សម្រាប់ការសិក្សា និងប្រើប្រាស់ទំនាក់ទំនងកម្រិតខ្ពស់។",
        "desc_sub": "Advanced 2,000 Khmer Sign Language words organized into 20 detailed thematic chapters with Khmer & English descriptions and YouTube QR codes. · 20개 세부 주제별 심화 빈출 크메르어 수화 2,000단어",
    },
    5: {
        "max_tier": 4,
        "max_rank": 4000,
        "taxonomy": "CAT_20",
        "words_per_page": 3,
        "filename": "Vol_Khmer_Sign_4000.pdf",
        "badge": "ភាគពិសេស · ពាក្យ ៤,០០០ (SPECIAL VOLUME · TOP 4,000)",
        "title_kh": "សៀវភៅភាសាសញ្ញាខ្មែរ ៤,០០០",
        "title_en": "Khmer Sign Language Comprehensive 4,000",
        "title_ko": "종합 빈출 크메르어 수화 4,000",
        "desc_kh": "សៀវភៅសិក្សាភាសាសញ្ញាខ្មែរចំនួន ៤,០០០ ពាក្យ ដែលពង្រីកបន្ថែមពីភាគទី ៣ ដោយបែងចែកជាជំពូកតាមប្រធានបទ រួមជាមួយការពន្យល់កាយវិការ តំណភ្ជាប់វីដេអូ YouTube និងកូដ QR។",
        "desc_sub": "Comprehensive 4,000 Khmer Sign Language words expanding Volume 3 with 2,000 additional words, thematic chapters, Khmer & English descriptions and YouTube QR codes. · 3권 2,000단어를 포함한 종합 빈출 크메르어 수화 4,000단어",
    },
    4: {
        "max_tier": 4,
        "taxonomy": "CAT_35",
        "words_per_page": 4,
        "filename": "Vol4_Khmer_Sign_Full.pdf",
        "badge": "ភាគ ៤ · វចនានុក្រមពេញលេញ (VOLUME 4 · FULL EDITION)",
        "title_kh": "វចនានុក្រមភាសាសញ្ញាខ្មែរពេញលេញ",
        "title_en": "Complete Khmer Sign Language Dictionary",
        "title_ko": "크메르어 수화 전체 대사전 (4권 · Full Edition)",
        "desc_kh": "វចនានុក្រមភាសាសញ្ញាខ្មែរពេញលេញដែលប្រមូលផ្តុំរូបភាពភាសាសញ្ញាទាំងអស់ ដោយបែងចែកជាជំពូកតាមប្រធានបទ រួមជាមួយការពន្យល់កាយវិការ តំណភ្ជាប់វីដេអូ YouTube និងកូដ QR។",
        "desc_sub": "Complete illustrated Khmer Sign Language reference covering all verified signs across balanced thematic chapters (<300 words/chapter). · 전체 크메르어 수화 이미지 전량 수록 대사전",
    },
}

KHMER_DIGITS = str.maketrans("0123456789", "០១២៣៤៥៦៧៨៩")
ROMAN_PARTS = ["I", "II", "III", "IV", "V", "VI"]


def to_kh_num(n: int) -> str:
    return f"{n:,}".translate(KHMER_DIGITS)


def esc(s) -> str:
    return html_lib.escape(str(s or ""), quote=True)


def get_chrome_exe() -> str:
    for p in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]:
        if os.path.exists(p):
            return p
    raise RuntimeError("Chrome/Edge executable not found.")


def logo_to_trimmed_data_uri(logo_path: Path, max_h=120) -> str:
    with Image.open(logo_path) as im:
        im = im.convert("RGB")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        diff = ImageChops.difference(im, bg)
        bbox = diff.getbbox()
        if bbox:
            pad = 6
            bbox = (
                max(0, bbox[0] - pad),
                max(0, bbox[1] - pad),
                min(im.width, bbox[2] + pad),
                min(im.height, bbox[3] + pad),
            )
            im = im.crop(bbox)
        if im.height > max_h:
            ratio = max_h / im.height
            im = im.resize((int(im.width * ratio), max_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"


def get_cached_img_uri(img_path: str, max_w: int = 640) -> str:
    h = hashlib.md5(img_path.encode("utf-8")).hexdigest()[:16]
    cached = IMG_CACHE_DIR / f"{h}.jpg"
    if not cached.exists():
        with Image.open(img_path) as im:
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
            if im.width > max_w:
                ratio = max_w / im.width
                im = im.resize((max_w, int(im.height * ratio)), Image.Resampling.LANCZOS)
            tmp_p = IMG_CACHE_DIR / f"{h}.tmp.jpg"
            im.save(tmp_p, format="JPEG", quality=86, optimize=True)
            os.replace(tmp_p, cached)
    return cached.as_uri()


def get_qr_file_uri(url: str) -> str:
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:16]
    qr_path = QR_CACHE_DIR / f"{h}.png"
    if not qr_path.exists():
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=1,
        )
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#111827", back_color="white")
        img.save(qr_path, format="PNG")
    return qr_path.as_uri()


def render_pdf(html_path: Path, pdf_path: Path, timeout=240, retries=3):
    chrome_exe = get_chrome_exe()
    cmd = [
        chrome_exe,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={str(pdf_path)}",
        html_path.as_uri(),
    ]
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            if res.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_size > 0:
                return len(PdfReader(str(pdf_path)).pages)
            last_err = f"rc={res.returncode} stderr={res.stderr[:300]}"
        except subprocess.TimeoutExpired as e:
            last_err = f"TimeoutExpired({timeout}s)"
        print(f"  [RETRY {attempt}/{retries}] render_pdf({html_path.name}): {last_err}", flush=True)
        time.sleep(2)
    raise RuntimeError(f"Chrome PDF render failed after {retries} attempts for {html_path}: {last_err}")


def get_density_cfg(words_per_page: int) -> dict:
    if words_per_page == 3:
        return {
            "page_margin": "10mm 12mm 14mm 12mm",
            "card_gap": "4mm",
            "card_height": "85mm",
            "img_max_h": "76mm",
            "col_left_pad": "2.2mm",
            "col_right_pad": "2.5mm 3.8mm",
            "col_right_gap": "1.2mm",
            "hdr_pad_b": "1.2mm",
            "no_fs": "7.8pt",
            "kh_fs": "12.8pt",
            "en_fs": "9.3pt",
            "ko_fs": "9.0pt",
            "desc_gap": "1.3mm",
            "desc_kh_fs": "7.8pt",
            "desc_kh_lh": "1.45",
            "desc_en_fs": "7.7pt",
            "desc_en_lh": "1.32",
            "pill_fs": "6.5pt",
            "yt_pad": "1.3mm 2.3mm",
            "yt_label_fs": "7.3pt",
            "yt_url_fs": "8.0pt",
            "yt_hint_fs": "6.6pt",
            "qr_size": "24.5mm",
        }
    else:
        return {
            "page_margin": "9mm 11mm 13.5mm 11mm",
            "card_gap": "2.8mm",
            "card_height": "64.5mm",
            "img_max_h": "57mm",
            "col_left_pad": "1.8mm",
            "col_right_pad": "1.9mm 3.2mm",
            "col_right_gap": "0.9mm",
            "hdr_pad_b": "0.9mm",
            "no_fs": "7.2pt",
            "kh_fs": "11.0pt",
            "en_fs": "8.3pt",
            "ko_fs": "8.0pt",
            "desc_gap": "0.9mm",
            "desc_kh_fs": "6.8pt",
            "desc_kh_lh": "1.35",
            "desc_en_fs": "6.7pt",
            "desc_en_lh": "1.23",
            "pill_fs": "5.8pt",
            "yt_pad": "1mm 2mm",
            "yt_label_fs": "6.5pt",
            "yt_url_fs": "7.3pt",
            "yt_hint_fs": "5.9pt",
            "qr_size": "20.5mm",
        }


def build_shared_css(cfg: dict, logo_uri: str, hide_first_footer: bool = False) -> str:
    first_page_css = ""
    if hide_first_footer:
        first_page_css = """
    @page :first {
      margin: 0;
      @bottom-center { content: none; background-image: none; }
      @bottom-right { content: none; }
    }"""

    return f"""
    @page {{
      size: A4;
      margin: {cfg['page_margin']};
      @bottom-center {{
        content: "";
        background-image: url("{logo_uri}");
        background-repeat: no-repeat;
        background-position: center center;
        background-size: contain;
        width: 26mm;
        height: 7.5mm;
        margin-bottom: 1.5mm;
      }}
      @bottom-right {{
        content: "";
      }}
    }}{first_page_css}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Noto Sans Khmer', 'Noto Sans KR', 'Inter', 'Leelawadee UI', 'Malgun Gothic', sans-serif;
      color: #1f2937;
      background: #ffffff;
      word-break: keep-all;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}

    /* Cover Page */
    .cover {{
      width: 210mm;
      height: 297mm;
      background: linear-gradient(155deg, #0f172a 0%, #1e3a5f 60%, #172554 100%);
      color: #ffffff;
      padding: 28mm 22mm;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      page-break-after: always;
      position: relative;
      overflow: hidden;
    }}
    .cover::after {{
      content: "";
      position: absolute;
      right: -35mm;
      bottom: -35mm;
      width: 130mm;
      height: 130mm;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(245,158,11,0.18) 0%, rgba(245,158,11,0) 70%);
    }}
    .cover-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(255,255,255,0.2);
      padding-bottom: 6mm;
      font-size: 9.5pt;
      letter-spacing: 0.04em;
      color: #cbd5e1;
    }}
    .cover-badge {{
      display: inline-block;
      background: #f59e0b;
      color: #0f172a;
      font-weight: 700;
      font-size: 9.5pt;
      padding: 2mm 4.5mm;
      border-radius: 999px;
      margin-bottom: 8mm;
    }}
    .cover-kh {{
      font-size: 30pt;
      font-weight: 700;
      line-height: 1.45;
      color: #fef3c7;
      margin-bottom: 4mm;
    }}
    .cover-en {{
      font-size: 16pt;
      font-weight: 600;
      color: #ffffff;
      margin-bottom: 3mm;
    }}
    .cover-ko {{
      font-size: 13pt;
      font-weight: 400;
      color: #cbd5e1;
      margin-bottom: 11mm;
    }}
    .cover-desc-box {{
      border-left: 3px solid #f59e0b;
      padding-left: 5mm;
      max-width: 156mm;
    }}
    .cover-desc-kh {{
      font-size: 10.5pt;
      line-height: 1.85;
      color: #f8fafc;
      margin-bottom: 3mm;
    }}
    .cover-desc-sub {{
      font-size: 9pt;
      line-height: 1.65;
      color: #cbd5e1;
    }}
    .cover-footer {{
      border-top: 1px solid rgba(255,255,255,0.2);
      padding-top: 6mm;
      display: flex;
      justify-content: space-between;
      font-size: 9.5pt;
      color: #cbd5e1;
    }}

    /* TOC Page */
    .toc-page {{
      padding-top: 2mm;
    }}
    .section-kicker {{
      font-size: 8.6pt;
      font-weight: 700;
      color: #d97706;
      letter-spacing: 0.08em;
      margin-bottom: 1.2mm;
    }}
    .section-title {{
      font-size: 17pt;
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 4.5mm;
      padding-bottom: 2mm;
      border-bottom: 2px solid #0f172a;
    }}
    .toc-chapter {{
      margin-bottom: 3.5mm;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      overflow: hidden;
    }}
    .toc-ch-head {{
      display: flex;
      align-items: center;
      gap: 3mm;
      background: #f8fafc;
      padding: 2.2mm 3.5mm;
      border-bottom: 1px solid #e2e8f0;
      break-after: avoid;
      page-break-after: avoid;
    }}
    .toc-badge {{
      background: #0f172a;
      color: #ffffff;
      font-weight: 700;
      font-size: 8pt;
      padding: 1mm 2.6mm;
      border-radius: 4px;
      flex-shrink: 0;
    }}
    .toc-titles {{
      flex: 1;
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 2mm;
    }}
    .toc-kh {{ font-size: 10.5pt; font-weight: 700; color: #111827; }}
    .toc-sub {{ font-size: 8.4pt; color: #475569; }}
    .toc-meta {{ font-size: 8.2pt; font-weight: 600; color: #0f172a; white-space: nowrap; }}

    .toc-blocks {{
      padding: 2.2mm 3.5mm;
      display: flex;
      flex-direction: column;
      gap: 1.6mm;
    }}
    .toc-word-block {{
      display: flex;
      align-items: flex-start;
      gap: 2.5mm;
      font-size: 7.5pt;
      line-height: 1.52;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .toc-page-pill {{
      background: #fef3c7;
      color: #92400e;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: 7.2pt;
      padding: 0.3mm 2mm;
      border-radius: 4px;
      white-space: nowrap;
      margin-top: 0.4mm;
      flex-shrink: 0;
    }}
    .toc-word-list {{
      color: #334155;
      flex: 1;
    }}

    .guide-box {{
      margin-top: 4mm;
      margin-bottom: 4.5mm;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 7px;
      padding: 3.5mm 4.5mm;
      break-inside: avoid;
    }}
    .guide-box h3 {{
      font-size: 9.5pt;
      color: #0f172a;
      margin-bottom: 2mm;
    }}
    .guide-box ul {{
      padding-left: 4.5mm;
      font-size: 8pt;
      line-height: 1.65;
      color: #334155;
    }}
    .guide-sub {{
      display: block;
      font-size: 7.3pt;
      color: #64748b;
      margin-top: -0.4mm;
      margin-bottom: 1mm;
    }}

    /* Chapter Divider */
    .chapter-divider {{
      min-height: 256mm;
      display: flex;
      flex-direction: column;
      justify-content: flex-start;
      padding: 7mm 8mm;
      border-left: 6px solid #0f172a;
      background: linear-gradient(90deg, #f8fafc 0%, #ffffff 65%);
      gap: 6mm;
      page-break-after: always;
    }}
    .ch-pill {{
      display: inline-block;
      background: #f59e0b;
      color: #0f172a;
      font-weight: 700;
      font-size: 9pt;
      padding: 1.2mm 3.6mm;
      border-radius: 4px;
      margin-bottom: 3mm;
    }}
    .ch-title-kh {{
      font-size: 22pt;
      font-weight: 700;
      color: #0f172a;
      line-height: 1.4;
      margin-bottom: 2mm;
    }}
    .ch-title-sub {{
      font-size: 12pt;
      font-weight: 600;
      color: #334155;
      margin-bottom: 2.5mm;
    }}
    .ch-desc-kh {{
      font-size: 9.5pt;
      color: #1f2937;
      line-height: 1.6;
      margin-bottom: 3mm;
    }}
    .ch-count {{
      display: inline-block;
      font-size: 8.5pt;
      font-weight: 600;
      color: #0f172a;
      background: #e2e8f0;
      padding: 1.2mm 3.5mm;
      border-radius: 999px;
    }}

    .ch-toc-box {{
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 7px;
      overflow: hidden;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }}
    .ch-toc-title {{
      background: #0f172a;
      color: #ffffff;
      font-size: 8.4pt;
      font-weight: 700;
      padding: 2mm 3.5mm;
    }}
    .ch-toc-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 7.4pt;
    }}
    .ch-toc-table td {{
      padding: 2mm 3mm;
      border-bottom: 1px solid #e5e7eb;
      vertical-align: top;
      line-height: 1.52;
    }}
    .ch-toc-table tr {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .ch-toc-table tr:last-child td {{ border-bottom: none; }}
    .div-blk-page {{
      width: 16%;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      color: #92400e;
      background: #fffbeb;
      white-space: nowrap;
      text-align: center;
      border-right: 1px solid #e5e7eb;
    }}
    .div-blk-words {{
      color: #1f2937;
    }}

    /* Word Card Pages (Exact N cards per page) */
    .card-page {{
      display: flex;
      flex-direction: column;
      gap: {cfg['card_gap']};
      page-break-after: always;
    }}
    .card-page:last-child {{
      page-break-after: auto;
    }}
    .word-card {{
      display: flex;
      flex-direction: row;
      width: 100%;
      height: {cfg['card_height']};
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      background: #ffffff;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .col-left {{
      width: 33.333%;
      flex: 0 0 33.333%;
      background: #f8fafc;
      border-right: 1px solid #e2e8f0;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: {cfg['col_left_pad']};
    }}
    .img-frame {{
      width: 100%;
      height: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 5px;
      padding: 1.2mm;
    }}
    .img-frame img {{
      max-width: 100%;
      max-height: {cfg['img_max_h']};
      width: auto;
      height: auto;
      object-fit: contain;
      display: block;
    }}

    .col-right {{
      width: 66.667%;
      flex: 0 0 66.667%;
      padding: {cfg['col_right_pad']};
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: {cfg['col_right_gap']};
      overflow: hidden;
    }}
    .word-header {{
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 1.6mm;
      border-bottom: 1.5px solid #0f172a;
      padding-bottom: {cfg['hdr_pad_b']};
    }}
    .word-no {{
      background: #0f172a;
      color: #ffffff;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: {cfg['no_fs']};
      padding: 0.4mm 1.6mm;
      border-radius: 4px;
      flex-shrink: 0;
      align-self: center;
    }}
    .word-kh {{
      font-size: {cfg['kh_fs']};
      font-weight: 700;
      color: #0f172a;
      line-height: 1.24;
    }}
    .header-sep {{
      color: #cbd5e1;
      font-size: 9pt;
      margin: 0 0.2mm;
    }}
    .meaning-en {{
      font-family: 'Inter', sans-serif;
      font-size: {cfg['en_fs']};
      font-weight: 700;
      color: #1e3a5f;
    }}
    .header-dot {{
      color: #94a3b8;
      font-size: 8.5pt;
    }}
    .meaning-ko {{
      font-size: {cfg['ko_fs']};
      font-weight: 500;
      color: #475569;
    }}

    .desc-section {{
      display: flex;
      flex-direction: column;
      gap: {cfg['desc_gap']};
      flex: 1;
      justify-content: center;
      overflow: hidden;
    }}
    .lang-pill {{
      display: inline-block;
      font-size: {cfg['pill_fs']};
      font-weight: 700;
      padding: 0.15mm 1.3mm;
      border-radius: 3px;
      margin-right: 1.2mm;
      vertical-align: 1px;
    }}
    .kh-tag {{ background: #fef3c7; color: #92400e; }}
    .en-tag {{ background: #e0f2fe; color: #075985; font-family: 'Inter', sans-serif; }}

    .desc-text {{ color: #1f2937; }}
    .desc-kh {{
      font-size: {cfg['desc_kh_fs']};
      line-height: {cfg['desc_kh_lh']};
    }}
    .desc-en {{
      font-family: 'Inter', sans-serif;
      font-size: {cfg['desc_en_fs']};
      line-height: {cfg['desc_en_lh']};
      color: #374151;
    }}

    /* YouTube + QR Box */
    .yt-box {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 2.5mm;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 3px solid #dc2626;
      border-radius: 5px;
      padding: {cfg['yt_pad']};
    }}
    .yt-info {{ flex: 1; min-width: 0; }}
    .yt-label {{
      font-size: {cfg['yt_label_fs']};
      font-weight: 700;
      color: #b91c1c;
      margin-bottom: 0.25mm;
    }}
    .yt-url {{
      display: block;
      font-family: 'Inter', sans-serif;
      font-size: {cfg['yt_url_fs']};
      font-weight: 600;
      color: #1d4ed8;
      text-decoration: underline;
      word-break: break-all;
      margin-bottom: 0.2mm;
    }}
    .yt-hint {{
      font-size: {cfg['yt_hint_fs']};
      color: #64748b;
    }}
    .yt-qr {{
      flex: 0 0 {cfg['qr_size']};
      width: {cfg['qr_size']};
      height: {cfg['qr_size']};
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 3px;
      padding: 0.5mm;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .yt-qr img {{
      width: 100%;
      height: 100%;
      display: block;
    }}

    /* Index Page */
    .index-page {{
      padding-top: 2mm;
    }}
    .index-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 7.6pt;
    }}
    .index-table th {{
      background: #0f172a;
      color: #ffffff;
      text-align: left;
      padding: 1.7mm 2mm;
      font-weight: 600;
    }}
    .index-table td {{
      padding: 1.4mm 2mm;
      border-bottom: 1px solid #e5e7eb;
    }}
    .index-table tr {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .index-table tr:nth-child(even) {{
      background: #f8fafc;
    }}
    .idx-no {{ font-family: 'Inter', sans-serif; font-weight: 700; color: #0f172a; }}
    .idx-kh {{ font-size: 8.8pt; font-weight: 600; }}
    .idx-pg {{ font-family: 'Inter', sans-serif; font-weight: 600; color: #334155; }}
    .idx-yt {{ font-family: 'Inter', sans-serif; font-size: 8pt; color: #059669; font-weight: 700; text-align: center; }}
"""


def wrap_html_doc(title: str, css: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="km">
<head>
  <meta charset="utf-8" />
  <title>{esc(title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+KR:wght@400;500;700&family=Noto+Sans+Khmer:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{css}</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def format_word_toc_entry(w: dict) -> str:
    return f"{esc(w['kh'])} - ({esc(w['en'])}, {esc(w['ko'])})"


def load_and_group_chapters(vol: int, allow_partial: bool = False):
    vcfg = VOL_CONFIGS[vol]
    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        inventory = json.load(f)
    with open(DB_PATH, "r", encoding="utf-8") as f:
        db = json.load(f)

    max_tier = vcfg["max_tier"]
    max_rank = vcfg.get("max_rank")
    selected = [
        item for item in inventory
        if item["tier"] <= max_tier and (max_rank is None or item.get("rank", 999999) <= max_rank)
    ]
    # Keep deterministic frequency/tier order
    selected.sort(key=lambda x: (x["tier"], x.get("rank", 999999)))

    missing = [item["kh"] for item in selected if item["kh"] not in db]
    if missing:
        print(f"[WARN] Vol {vol}: {len(missing)}/{len(selected)} words missing in descriptions_db.json", flush=True)
        if not allow_partial:
            raise RuntimeError(
                f"Cannot build Vol {vol}: {len(missing)} words still missing in descriptions_db.json. "
                f"First 5 missing: {missing[:5]}"
            )

    grouped = {}
    for item in selected:
        kh = item["kh"]
        if kh not in db:
            continue
        entry = db[kh]
        c35 = int(entry.get("cat_35", 28))
        if c35 not in CAT_35:
            c35 = 28

        if vcfg["taxonomy"] == "CAT_10":
            cid = cat35_to_10(c35)
        elif vcfg["taxonomy"] == "CAT_20":
            cid = cat35_to_20(c35)
        else:
            cid = c35

        word_obj = {
            "kh": kh,
            "en": entry.get("en") or item.get("en") or kh,
            "ko": entry.get("ko") or entry.get("en") or kh,
            "desc_kh": entry.get("desc_kh", ""),
            "desc_en": entry.get("desc_en", ""),
            "img": item["img"],
            "yt": item.get("yt", ""),
            "tier": item["tier"],
            "rank": item.get("rank", 999999),
        }
        grouped.setdefault(cid, []).append(word_obj)

    cat_map = CAT_10 if vcfg["taxonomy"] == "CAT_10" else (CAT_20 if vcfg["taxonomy"] == "CAT_20" else CAT_35)

    chapters = []
    ch_num = 1
    seq = 1
    for cid in sorted(cat_map.keys()):
        words = grouped.get(cid, [])
        if not words:
            continue
        cinfo = cat_map[cid]

        # Vol 4 rule: strictly < 300 words per chapter (split if > 290)
        if vol in (4, 5) and len(words) > 290:
            n_parts = math.ceil(len(words) / 280)
            chunk_sz = math.ceil(len(words) / n_parts)
            for p_idx in range(n_parts):
                sub_words = words[p_idx * chunk_sz : (p_idx + 1) * chunk_sz]
                if not sub_words:
                    continue
                for w in sub_words:
                    w["no"] = seq
                    seq += 1
                roman = ROMAN_PARTS[p_idx] if p_idx < len(ROMAN_PARTS) else str(p_idx + 1)
                kh_part = to_kh_num(p_idx + 1)
                chapters.append({
                    "num": ch_num,
                    "title_kh": f"{cinfo['kh']} (ភាគ {kh_part})",
                    "title_en": f"{cinfo['en']} (Part {roman})",
                    "title_ko": f"{cinfo['ko']} ({p_idx + 1})",
                    "desc_kh": cinfo.get("desc_kh", f"ភាសាសញ្ញាទាក់ទងនឹង {cinfo['kh']}។"),
                    "words": sub_words,
                })
                ch_num += 1
        else:
            for w in words:
                w["no"] = seq
                seq += 1
            chapters.append({
                "num": ch_num,
                "title_kh": cinfo["kh"],
                "title_en": cinfo["en"],
                "title_ko": cinfo["ko"],
                "desc_kh": cinfo.get("desc_kh", f"ភាសាសញ្ញាទាក់ទងនឹង {cinfo['kh']}។"),
                "words": words,
            })
            ch_num += 1

    return chapters


def compute_blocks_and_pages(chapters, words_per_page: int, front_pages: int, div_pages_list: list):
    """Compute exact page numbers for every chapter, 10-page block, and word."""
    cur_page = front_pages + 1
    ch_meta = []
    pages_per_block = 10
    words_per_block = words_per_page * pages_per_block

    for ch, div_pages in zip(chapters, div_pages_list):
        divider_page = cur_page
        first_word_page = divider_page + div_pages
        num_word_pages = math.ceil(len(ch["words"]) / words_per_page)
        last_word_page = first_word_page + num_word_pages - 1

        blocks = []
        for i in range(0, len(ch["words"]), words_per_block):
            chunk = ch["words"][i : i + words_per_block]
            blk_start = first_word_page + (i // words_per_page)
            blk_end = first_word_page + ((i + len(chunk) - 1) // words_per_page)
            page_label = f"{blk_start}p" if blk_start == blk_end else f"{blk_start}p~{blk_end}p"
            blocks.append({
                "page_label": page_label,
                "words_text": ", ".join(format_word_toc_entry(w) for w in chunk),
                "count": len(chunk),
            })

        ch_meta.append({
            "ch": ch,
            "divider_page": divider_page,
            "div_pages": div_pages,
            "first_word_page": first_word_page,
            "last_word_page": last_word_page,
            "num_word_pages": num_word_pages,
            "blocks": blocks,
        })
        cur_page = last_word_page + 1

    return ch_meta, cur_page


def build_chapter_divider_html(cm: dict) -> str:
    ch = cm["ch"]
    div_block_rows = []
    for b in cm["blocks"]:
        div_block_rows.append(f"""
        <tr>
          <td class="div-blk-page">{b['page_label']}</td>
          <td class="div-blk-words">{b['words_text']}</td>
        </tr>""")

    return f"""
    <section class="chapter-divider">
      <div class="ch-top-area">
        <div class="ch-pill">ជំពូកទី {ch['num']:02d} · CHAPTER {ch['num']:02d}</div>
        <h1 class="ch-title-kh">{esc(ch['title_kh'])}</h1>
        <h2 class="ch-title-sub">{esc(ch['title_en'])} &nbsp;|&nbsp; {esc(ch['title_ko'])}</h2>
        <p class="ch-desc-kh">{esc(ch['desc_kh'])}</p>
        <div class="ch-count">ចំនួនពាក្យ៖ {to_kh_num(len(ch['words']))} ពាក្យ ({len(ch['words']):,} words) &nbsp;·&nbsp; {cm['first_word_page']}p ~ {cm['last_word_page']}p</div>
      </div>
      <div class="ch-toc-box">
        <div class="ch-toc-title">📑 បញ្ជីពាក្យក្នុងជំពូកនេះ (រៀងរាល់ ១០ ទំព័រ) · Chapter Word List · 챕터 수록 단어 목차</div>
        <table class="ch-toc-table">
          <tbody>{''.join(div_block_rows)}</tbody>
        </table>
      </div>
    </section>
"""


def build_cover_and_toc_html(vcfg: dict, ch_meta: list, total_words: int, today_str: str) -> str:
    num_chapters = len(ch_meta)
    toc_rows_html = []
    for cm in ch_meta:
        ch = cm["ch"]
        blk_lines = []
        for b in cm["blocks"]:
            blk_lines.append(f"""
            <div class="toc-word-block">
              <span class="toc-page-pill">{b['page_label']}</span>
              <span class="toc-word-list">{b['words_text']}</span>
            </div>""")
        toc_rows_html.append(f"""
        <div class="toc-chapter">
          <div class="toc-ch-head">
            <span class="toc-badge">ជំពូក {ch['num']:02d}</span>
            <div class="toc-titles">
              <span class="toc-kh">{esc(ch['title_kh'])}</span>
              <span class="toc-sub">{esc(ch['title_en'])} · {esc(ch['title_ko'])}</span>
            </div>
            <span class="toc-meta">{len(ch['words'])} ពាក្យ · {cm['divider_page']}p</span>
          </div>
          <div class="toc-blocks">{''.join(blk_lines)}</div>
        </div>""")

    return f"""
  <!-- 1. Cover -->
  <section class="cover">
    <div class="cover-top">
      <span>សៀវភៅភាសាសញ្ញាខ្មែរ · KHMER SIGN LANGUAGE EDITION</span>
      <span>KOICA · KSD ARCHIVE</span>
    </div>
    <div class="cover-center">
      <div class="cover-badge">{esc(vcfg['badge'])}</div>
      <div class="cover-kh">{esc(vcfg['title_kh'])}</div>
      <div class="cover-en">{esc(vcfg['title_en'])}</div>
      <div class="cover-ko">{esc(vcfg['title_ko'])}</div>
      <div class="cover-desc-box">
        <p class="cover-desc-kh">{esc(vcfg['desc_kh'])}</p>
        <p class="cover-desc-sub">{esc(vcfg['desc_sub'])}</p>
      </div>
    </div>
    <div class="cover-footer">
      <span>ពាក្យសរុប៖ {to_kh_num(total_words)} ពាក្យ ({to_kh_num(num_chapters)} ជំពូក) · Total: {total_words:,} words ({num_chapters} chapters)</span>
      <span>កាលបរិច្ឆេទ៖ {today_str}</span>
    </div>
  </section>

  <!-- 2. Global TOC -->
  <section class="toc-page">
    <div class="section-kicker">មាតិកា · TABLE OF CONTENTS</div>
    <h1 class="section-title">មាតិកា · Contents · 목차</h1>

    <div class="guide-box">
      <h3>📖 របៀបប្រើប្រាស់សៀវភៅនេះ · How to Use This Book · 책 구성 안내</h3>
      <ul>
        <li>
          <strong>ការស្វែងរកពាក្យរហ័ស៖</strong> បញ្ជីពាក្យត្រូវបានរៀបចំតាមក្រុមរៀងរាល់ ១០ ទំព័រ នៅក្នុងមាតិកា និងទំព័រដើមនៃជំពូកនីមួយៗ។
          <span class="guide-sub">Quick Lookup: Words are grouped in 10-page blocks in the TOC and each chapter opener. · 전체 목차 및 챕터 첫 페이지에 10페이지 단위 단어 안내</span>
        </li>
        <li>
          <strong>ផ្នែកខាងឆ្វេង (1/3) និងខាងស្តាំ (2/3)៖</strong> រូបភាពភាសាសញ្ញាផ្លូវការនៅខាងឆ្វេង និងការពន្យល់កាយវិការជាភាសាខ្មែរ និងអង់គ្លេសនៅខាងស្តាំ។
          <span class="guide-sub">Left (1/3) official sign illustration; Right (2/3) Khmer | English · Korean header &amp; movement prose. · 좌측 수화 이미지, 우측 크메르어·영어 동작 설명</span>
        </li>
        <li>
          <strong>វីដេអូ YouTube និងកូដ QR៖</strong> ស្កេនកូដ QR ដោយកាមេរ៉ាទូរស័ព្ទដើម្បីទស្សនាវីដេអូបង្ហាញកាយវិការភ្លាមៗ។
          <span class="guide-sub">Scan the QR code with your smartphone camera to watch the sign video directly on YouTube. · QR 스캔 시 유튜브 영상 즉시 시청</span>
        </li>
      </ul>
    </div>

    {''.join(toc_rows_html)}
  </section>
"""


def build_chapter_cards_html(cm: dict, words_per_page: int) -> str:
    ch = cm["ch"]
    pages_html = []
    words = ch["words"]
    for i in range(0, len(words), words_per_page):
        chunk = words[i : i + words_per_page]
        cards = []
        for w in chunk:
            img_uri = get_cached_img_uri(w["img"])
            yt_html = ""
            if w.get("yt"):
                qr_uri = get_qr_file_uri(w["yt"])
                yt_url_esc = esc(w["yt"])
                yt_html = f"""
                <div class="yt-box">
                  <div class="yt-info">
                    <div class="yt-label">▶ វីដេអូភាសាសញ្ញា YouTube · Sign Video · 수화 영상</div>
                    <a class="yt-url" href="{yt_url_esc}">{yt_url_esc}</a>
                    <div class="yt-hint">ស្កេនកូដ QR ដោយទូរស័ព្ទដើម្បីទស្សនាវីដេអូ · Scan QR to watch</div>
                  </div>
                  <div class="yt-qr">
                    <img src="{qr_uri}" alt="QR" />
                  </div>
                </div>"""
            cards.append(f"""
            <article class="word-card">
              <div class="col-left">
                <div class="img-frame">
                  <img src="{img_uri}" alt="{esc(w['kh'])}" />
                </div>
              </div>
              <div class="col-right">
                <div class="word-header">
                  <span class="word-no">#{w['no']:04d}</span>
                  <span class="word-kh">{esc(w['kh'])}</span>
                  <span class="header-sep">|</span>
                  <span class="meaning-en">{esc(w['en'])}</span>
                  <span class="header-dot">·</span>
                  <span class="meaning-ko">{esc(w['ko'])}</span>
                </div>
                <div class="desc-section">
                  <p class="desc-text desc-kh"><span class="lang-pill kh-tag">ខ្មែរ</span>{esc(w['desc_kh'])}</p>
                  <p class="desc-text desc-en"><span class="lang-pill en-tag">EN</span>{esc(w['desc_en'])}</p>
                </div>
                {yt_html}
              </div>
            </article>""")
        pages_html.append(f'<section class="card-page">{"".join(cards)}</section>')
    return "\n".join(pages_html)


def build_index_chunk_html(rows_html: list, total_words: int, is_first_chunk: bool) -> str:
    header_block = ""
    if is_first_chunk:
        header_block = f"""
        <div class="section-kicker">លិបិក្រម · INDEX</div>
        <h1 class="section-title">លិបិក្រម · Index · 색인 ({to_kh_num(total_words)} ពាក្យ · {total_words:,} words)</h1>"""

    return f"""
    <section class="index-page">
      {header_block}
      <table class="index-table">
        <thead>
          <tr>
            <th style="width:8%;">ល.រ</th>
            <th style="width:19%;">ភាសាខ្មែរ</th>
            <th style="width:17%;">English</th>
            <th style="width:13%;">한국어</th>
            <th style="width:27%;">ជំពូក (Chapter)</th>
            <th style="width:8%;">ទំព័រ</th>
            <th style="width:8%; text-align:center;">វីដេអូ</th>
          </tr>
        </thead>
        <tbody>{''.join(rows_html)}</tbody>
      </table>
    </section>
"""


def build_page_number_overlay_pdf(total_pages: int, page_margin: str, tmp_dir: Path) -> Path:
    """Create a transparent overlay PDF with exact continuous page numbers on pages 2..total_pages."""
    # Each .pg-blank forces 1 page. Page 1 has @page :first with no number.
    divs = ['<div class="pg"></div>' for _ in range(total_pages)]
    html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@600&display=swap" rel="stylesheet">
  <style>
    @page {{
      size: A4;
      margin: {page_margin};
      @bottom-right {{
        content: counter(page);
        font-family: 'Inter', sans-serif;
        font-size: 9pt;
        font-weight: 600;
        color: #475569;
        margin-bottom: 2.5mm;
      }}
    }}
    @page :first {{
      margin: 0;
      @bottom-right {{ content: none; }}
    }}
    * {{ margin: 0; padding: 0; }}
    body {{ background: transparent; }}
    .pg {{ height: 1px; page-break-after: always; }}
    .pg:last-child {{ page-break-after: auto; }}
  </style>
</head>
<body>{''.join(divs)}</body>
</html>"""
    html_p = tmp_dir / "overlay_numbers.html"
    pdf_p = tmp_dir / "overlay_numbers.pdf"
    html_p.write_text(html, encoding="utf-8")
    n_rendered = render_pdf(html_p, pdf_p, timeout=180)
    if n_rendered != total_pages:
        print(f"[WARN] Overlay pages ({n_rendered}) != total_pages ({total_pages})", flush=True)
    return pdf_p


def build_volume(vol: int, allow_partial: bool = False):
    t0 = time.time()
    vcfg = VOL_CONFIGS[vol]
    wpp = vcfg["words_per_page"]
    cfg = get_density_cfg(wpp)
    today_str = datetime.now().strftime("%Y.%m.%d")
    logo_uri = logo_to_trimmed_data_uri(LOGO_PATH)

    print(f"=== Building Volume {vol}: {vcfg['filename']} ({wpp}/page) ===", flush=True)
    chapters = load_and_group_chapters(vol, allow_partial=allow_partial)
    total_words = sum(len(ch["words"]) for ch in chapters)
    yt_count = sum(1 for ch in chapters for w in ch["words"] if w.get("yt"))
    max_ch_words = max(len(ch["words"]) for ch in chapters)
    print(f"Loaded {total_words} words across {len(chapters)} chapters (max/ch={max_ch_words}, YT={yt_count})", flush=True)

    tmp_dir = TMP_ROOT / f"vol{vol}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    css_front = build_shared_css(cfg, logo_uri, hide_first_footer=True)
    css_body = build_shared_css(cfg, logo_uri, hide_first_footer=False)

    # --- PASS 1: Probe exact divider page counts (only needed if chapter has > 50 words) ---
    print("Pass 1: Measuring chapter divider & TOC page counts...", flush=True)
    div_pages_list = []
    dummy_meta, _ = compute_blocks_and_pages(chapters, wpp, front_pages=5, div_pages_list=[1] * len(chapters))
    for cm in dummy_meta:
        ch = cm["ch"]
        if len(ch["words"]) <= 50:
            div_pages_list.append(1)
        else:
            div_html = wrap_html_doc(f"div_{ch['num']}", css_body, build_chapter_divider_html(cm))
            hp = tmp_dir / f"probe_div_{ch['num']:02d}.html"
            pp = tmp_dir / f"probe_div_{ch['num']:02d}.pdf"
            hp.write_text(div_html, encoding="utf-8")
            n_pg = render_pdf(hp, pp, timeout=120)
            div_pages_list.append(n_pg)

    # Probe front (Cover + TOC) page count
    ch_meta_probe, _ = compute_blocks_and_pages(chapters, wpp, front_pages=10, div_pages_list=div_pages_list)
    front_html_probe = wrap_html_doc(vcfg["title_en"], css_front, build_cover_and_toc_html(vcfg, ch_meta_probe, total_words, today_str))
    hp_front = tmp_dir / "00_cover_toc.html"
    pp_front = tmp_dir / "00_cover_toc.pdf"
    hp_front.write_text(front_html_probe, encoding="utf-8")
    front_pages = render_pdf(hp_front, pp_front, timeout=180)
    print(f"  Cover + TOC = {front_pages} pages; divider pages = {div_pages_list}", flush=True)

    # --- PASS 2: Recompute exact page numbers & render final Front + Chapters + Index ---
    ch_meta, index_start_page = compute_blocks_and_pages(chapters, wpp, front_pages=front_pages, div_pages_list=div_pages_list)
    front_html = wrap_html_doc(vcfg["title_en"], css_front, build_cover_and_toc_html(vcfg, ch_meta, total_words, today_str))
    hp_front.write_text(front_html, encoding="utf-8")
    actual_front_pages = render_pdf(hp_front, pp_front, timeout=180)
    if actual_front_pages != front_pages:
        print(f"  [ADJUST] Front pages shifted {front_pages} -> {actual_front_pages}, re-rendering TOC once...", flush=True)
        front_pages = actual_front_pages
        ch_meta, index_start_page = compute_blocks_and_pages(chapters, wpp, front_pages=front_pages, div_pages_list=div_pages_list)
        front_html = wrap_html_doc(vcfg["title_en"], css_front, build_cover_and_toc_html(vcfg, ch_meta, total_words, today_str))
        hp_front.write_text(front_html, encoding="utf-8")
        render_pdf(hp_front, pp_front, timeout=180)

    chunk_pdfs = [pp_front]
    all_index_rows = []

    # Prepare chapter HTML files & index rows first, then render chapters in parallel (4 workers)
    ch_render_jobs = []
    for cm in ch_meta:
        ch = cm["ch"]
        div_html = build_chapter_divider_html(cm)
        cards_html = build_chapter_cards_html(cm, wpp)
        ch_doc = wrap_html_doc(f"Ch {ch['num']}", css_body, div_html + "\n" + cards_html)
        hp_ch = tmp_dir / f"ch_{ch['num']:02d}.html"
        pp_ch = tmp_dir / f"ch_{ch['num']:02d}.pdf"
        hp_ch.write_text(ch_doc, encoding="utf-8")
        expected_pg = cm["div_pages"] + cm["num_word_pages"]
        ch_render_jobs.append((ch["num"], len(ch["words"]), hp_ch, pp_ch, expected_pg))
        chunk_pdfs.append(pp_ch)

        for idx_in_ch, w in enumerate(ch["words"]):
            word_page = cm["first_word_page"] + (idx_in_ch // wpp)
            all_index_rows.append(f"""
            <tr>
              <td class="idx-no">#{w['no']:04d}</td>
              <td class="idx-kh">{esc(w['kh'])}</td>
              <td>{esc(w['en'])}</td>
              <td>{esc(w['ko'])}</td>
              <td>ជំពូក {ch['num']:02d} · {esc(ch['title_kh'])}</td>
              <td class="idx-pg">{word_page}p</td>
              <td class="idx-yt">{'✓' if w.get('yt') else '—'}</td>
            </tr>""")

    def _run_ch_job(job):
        cnum, nwords, hp, pp, exp_pg = job
        n_pg = render_pdf(hp, pp, timeout=240)
        return (cnum, nwords, n_pg, exp_pg)

    with ThreadPoolExecutor(max_workers=4) as ex:
        for cnum, nwords, n_pg, exp_pg in ex.map(_run_ch_job, ch_render_jobs):
            status_flag = "OK" if n_pg == exp_pg else f"DIFF(got {n_pg}, exp {exp_pg})"
            print(f"  Ch {cnum:02d} ({nwords}w): {n_pg}p [{status_flag}]", flush=True)

    # Render Index in chunks of 1,500 rows to keep Chrome fast & low-RAM
    idx_chunk_size = 1500
    for c_i in range(0, len(all_index_rows), idx_chunk_size):
        sub_rows = all_index_rows[c_i : c_i + idx_chunk_size]
        idx_html = wrap_html_doc("Index", css_body, build_index_chunk_html(sub_rows, total_words, is_first_chunk=(c_i == 0)))
        hp_idx = tmp_dir / f"99_index_{c_i // idx_chunk_size:02d}.html"
        pp_idx = tmp_dir / f"99_index_{c_i // idx_chunk_size:02d}.pdf"
        hp_idx.write_text(idx_html, encoding="utf-8")
        n_idx = render_pdf(hp_idx, pp_idx, timeout=180)
        print(f"  Index chunk {c_i // idx_chunk_size + 1}: {n_idx}p", flush=True)
        chunk_pdfs.append(pp_idx)

    # Merge all PDFs and stamp continuous page numbers on pages 2..total_pages
    print("Merging chunks and stamping continuous page numbers...", flush=True)
    writer = PdfWriter()
    for p in chunk_pdfs:
        reader = PdfReader(str(p))
        for page in reader.pages:
            writer.add_page(page)

    total_pages = len(writer.pages)
    overlay_pdf = build_page_number_overlay_pdf(total_pages, cfg["page_margin"], tmp_dir)
    overlay_reader = PdfReader(str(overlay_pdf))
    for i in range(1, min(total_pages, len(overlay_reader.pages))):
        writer.pages[i].merge_page(overlay_reader.pages[i])

    out_pdf = OUT_DIR / vcfg["filename"]
    with open(out_pdf, "wb") as f:
        writer.write(f)

    elapsed = time.time() - t0
    size_mb = out_pdf.stat().st_size / (1024 * 1024)
    print(f"=== DONE Vol {vol}: {out_pdf} | {total_words:,} words | {len(chapters)} ch | {total_pages:,} pages | {size_mb:.1f} MB | {elapsed:.1f}s ===", flush=True)
    return {
        "vol": vol,
        "path": str(out_pdf),
        "words": total_words,
        "chapters": len(chapters),
        "pages": total_pages,
        "size_mb": round(size_mb, 2),
        "yt_count": yt_count,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vol", type=int, required=True, choices=[1, 2, 3, 4, 5])
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    build_volume(args.vol, allow_partial=args.allow_partial)


if __name__ == "__main__":
    main()
