import base64, io, json, math, os, subprocess, sys
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageChops
import qrcode

sys.stdout.reconfigure(encoding="utf-8")

OUT_DIR = Path(r"D:\khmer_sign_books")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = OUT_DIR / "descriptions_db.json"
LOGO_PATH = Path(r"D:\koica_cambodia_logo.jfif")

CHAPTER_PLAN = [
    {
        "num": 1,
        "title_kh": "ការសួរសុខទុក្ខ និងមនុស្ស",
        "title_en": "Greetings & People",
        "title_ko": "인사 · 사람",
        "desc_kh": "ពាក្យសួរសុខទុក្ខមូលដ្ឋាន និងពាក្យអំពីមនុស្ស គ្រួសារ និងមុខរបរប្រចាំថ្ងៃ។",
        "desc_sub": "Essential everyday greetings, family, and people · 기본 인사와 사람·가족·직업 수화 표현",
        "word_keys": ["អរគុណ", "ឪពុក", "គ្រូ", "មិត្តភក្តិ", "គ្រួសារ", "សិស្ស", "កុមារ", "វេជ្ជបណ្ឌិត", "បងប្រុស", "បងស្រី"]
    },
    {
        "num": 2,
        "title_kh": "សត្វ និងធម្មជាតិ",
        "title_en": "Animals & Nature",
        "title_ko": "동물 · 자연",
        "desc_kh": "ភាសាសញ្ញាបង្ហាញអំពីសត្វពាហនៈ និងធម្មជាតិជុំវិញខ្លួនយើង។",
        "desc_sub": "Signs for familiar animals and the natural world · 친숙한 동물과 자연 환경 수화 표현",
        "word_keys": ["ឆ្កែ", "ឆ្មា", "ដំរី", "ត្រី", "បក្សី", "សេះ", "ដើមឈើ", "ព្រះអាទិត្យ", "ទឹក", "ភ្នំ"]
    }
]

def load_chapters_from_db():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        db = json.load(f)
    chapters = []
    seq = 1
    for cp in CHAPTER_PLAN:
        words = []
        for k in cp["word_keys"]:
            item = dict(db[k])
            item["no"] = seq
            seq += 1
            words.append(item)
        ch = dict(cp)
        ch["words"] = words
        chapters.append(ch)
    return chapters

def image_to_data_uri(img_path: str, max_w=640) -> str:
    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if im.width > max_w:
            ratio = max_w / im.width
            im = im.resize((max_w, int(im.height * ratio)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"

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

def make_qr_data_uri(url: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=1,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#111827", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"

def format_word_toc_entry(w) -> str:
    return f"{w['kh']} - ({w['en']}, {w['ko']})"

def compute_chapter_layout(chapters, words_per_page=3, pages_per_block=10, toc_pages=1):
    cur_page = 1 + toc_pages + 1
    meta = []
    for ch in chapters:
        divider_page = cur_page
        first_word_page = divider_page + 1
        num_word_pages = math.ceil(len(ch["words"]) / words_per_page)
        last_word_page = first_word_page + num_word_pages - 1

        words_per_block = words_per_page * pages_per_block
        blocks = []
        for i in range(0, len(ch["words"]), words_per_block):
            chunk = ch["words"][i : i + words_per_block]
            blk_start_page = first_word_page + (i // words_per_page)
            blk_end_page = first_word_page + ((i + len(chunk) - 1) // words_per_page)
            page_label = f"{blk_start_page}p" if blk_start_page == blk_end_page else f"{blk_start_page}p~{blk_end_page}p"
            blocks.append({
                "page_label": page_label,
                "words_text": ", ".join(format_word_toc_entry(w) for w in chunk),
                "count": len(chunk),
            })

        meta.append({
            "ch": ch,
            "divider_page": divider_page,
            "first_word_page": first_word_page,
            "last_word_page": last_word_page,
            "blocks": blocks,
        })
        cur_page = last_word_page + 1

    return meta, cur_page

def build_html(words_per_page=3):
    chapters = load_chapters_from_db()
    today_str = datetime.now().strftime("%Y.%m.%d")
    total_words = sum(len(ch["words"]) for ch in chapters)
    logo_uri = logo_to_trimmed_data_uri(LOGO_PATH)

    ch_meta, _ = compute_chapter_layout(chapters, words_per_page=words_per_page, pages_per_block=10, toc_pages=1)

    if words_per_page == 3:
        # 3 cards/page with +30% larger QR (18.8mm * 1.3 = 24.44mm -> 24.5mm)
        cfg = {
            "badge": "សៀវភៅគំរូ · ២០ ពាក្យ (3 CARDS / PAGE · QR +30%)",
            "page_margin": "10mm 12mm 14mm 12mm",
            "card_gap": "4mm",
            "card_height": "85mm",
            "img_max_h": "76mm",
            "col_left_pad": "2.2mm",
            "col_right_pad": "2.5mm 3.8mm",
            "col_right_gap": "1.2mm",
            "hdr_pad_b": "1.2mm",
            "no_fs": "7.8pt",
            "kh_fs": "13pt",
            "en_fs": "9.5pt",
            "ko_fs": "9.2pt",
            "desc_gap": "1.3mm",
            "desc_kh_fs": "7.9pt",
            "desc_kh_lh": "1.46",
            "desc_en_fs": "7.8pt",
            "desc_en_lh": "1.33",
            "pill_fs": "6.5pt",
            "yt_pad": "1.3mm 2.3mm",
            "yt_label_fs": "7.3pt",
            "yt_url_fs": "8.1pt",
            "yt_hint_fs": "6.7pt",
            "qr_size": "24.5mm",
        }
    else:
        # 4 cards/page comparison version (64.5mm each, 4*64.5 + 3*2.8 = 266.4mm <= 274mm)
        # QR enlarged proportionally to 20.5mm x 20.5mm
        cfg = {
            "badge": "សៀវភៅគំរូ · ២០ ពាក្យ (4 CARDS / PAGE)",
            "page_margin": "9mm 11mm 13.5mm 11mm",
            "card_gap": "2.8mm",
            "card_height": "64.5mm",
            "img_max_h": "57mm",
            "col_left_pad": "1.8mm",
            "col_right_pad": "1.9mm 3.2mm",
            "col_right_gap": "0.9mm",
            "hdr_pad_b": "0.9mm",
            "no_fs": "7.2pt",
            "kh_fs": "11.2pt",
            "en_fs": "8.4pt",
            "ko_fs": "8.2pt",
            "desc_gap": "0.9mm",
            "desc_kh_fs": "6.9pt",
            "desc_kh_lh": "1.36",
            "desc_en_fs": "6.8pt",
            "desc_en_lh": "1.24",
            "pill_fs": "5.8pt",
            "yt_pad": "1mm 2mm",
            "yt_label_fs": "6.6pt",
            "yt_url_fs": "7.4pt",
            "yt_hint_fs": "6pt",
            "qr_size": "20.5mm",
        }

    # 1. Global TOC (Khmer-first!)
    toc_rows_html = []
    for cm in ch_meta:
        ch = cm["ch"]
        blk_lines = []
        for b in cm["blocks"]:
            blk_lines.append(f"""
            <div class="toc-word-block">
              <span class="toc-page-pill">{b['page_label']}</span>
              <span class="toc-word-list">{b['words_text']}</span>
            </div>
            """)
        toc_rows_html.append(f"""
        <div class="toc-chapter">
          <div class="toc-ch-head">
            <span class="toc-badge">ជំពូក {ch['num']:02d}</span>
            <div class="toc-titles">
              <span class="toc-kh">{ch['title_kh']}</span>
              <span class="toc-sub">{ch['title_en']} · {ch['title_ko']}</span>
            </div>
            <span class="toc-meta">{len(ch['words'])} ពាក្យ · {cm['divider_page']}p</span>
          </div>
          <div class="toc-blocks">
            {''.join(blk_lines)}
          </div>
        </div>
        """)

    # 2. Chapters & Index
    chapters_html = []
    index_rows_html = []

    for cm in ch_meta:
        ch = cm["ch"]
        div_block_rows = []
        for b in cm["blocks"]:
            div_block_rows.append(f"""
            <tr>
              <td class="div-blk-page">{b['page_label']}</td>
              <td class="div-blk-words">{b['words_text']}</td>
            </tr>
            """)

        chapters_html.append(f"""
        <section class="chapter-divider">
          <div class="ch-top-area">
            <div class="ch-pill">ជំពូកទី {ch['num']:02d} · CHAPTER {ch['num']:02d}</div>
            <h1 class="ch-title-kh">{ch['title_kh']}</h1>
            <h2 class="ch-title-sub">{ch['title_en']} &nbsp;|&nbsp; {ch['title_ko']}</h2>
            <p class="ch-desc-kh">{ch['desc_kh']}</p>
            <p class="ch-desc-sub">{ch['desc_sub']}</p>
            <div class="ch-count">ចំនួនពាក្យ៖ {len(ch['words'])} ពាក្យ &nbsp;({cm['first_word_page']}p ~ {cm['last_word_page']}p)</div>
          </div>

          <div class="ch-toc-box">
            <div class="ch-toc-title">📑 បញ្ជីពាក្យក្នុងជំពូកនេះ (រៀងរាល់ ១០ ទំព័រ) · Chapter Word List · 챕터 수록 단어 목차</div>
            <table class="ch-toc-table">
              <tbody>
                {''.join(div_block_rows)}
              </tbody>
            </table>
          </div>
        </section>
        """)

        cards_block = []
        for idx_in_ch, w in enumerate(ch["words"]):
            word_page = cm["first_word_page"] + (idx_in_ch // words_per_page)
            img_uri = image_to_data_uri(w["img"])
            yt_html = ""
            if w["yt"]:
                qr_uri = make_qr_data_uri(w["yt"])
                yt_html = f"""
                <div class="yt-box">
                  <div class="yt-info">
                    <div class="yt-label">▶ វីដេអូភាសាសញ្ញា YouTube · Sign Video · 수화 영상</div>
                    <a class="yt-url" href="{w['yt']}">{w['yt']}</a>
                    <div class="yt-hint">ស្កេនកូដ QR ដោយទូរស័ព្ទដើម្បីទស្សនាវីដេអូ · Scan QR to watch</div>
                  </div>
                  <div class="yt-qr">
                    <img src="{qr_uri}" alt="QR Code" />
                  </div>
                </div>
                """

            cards_block.append(f"""
            <article class="word-card">
              <div class="col-left">
                <div class="img-frame">
                  <img src="{img_uri}" alt="{w['kh']}" />
                </div>
              </div>
              <div class="col-right">
                <div class="word-header">
                  <span class="word-no">#{w['no']:03d}</span>
                  <span class="word-kh">{w['kh']}</span>
                  <span class="header-sep">|</span>
                  <span class="meaning-en">{w['en']}</span>
                  <span class="header-dot">·</span>
                  <span class="meaning-ko">{w['ko']}</span>
                </div>

                <div class="desc-section">
                  <p class="desc-text desc-kh"><span class="lang-pill kh-tag">ខ្មែរ</span>{w['desc_kh']}</p>
                  <p class="desc-text desc-en"><span class="lang-pill en-tag">EN</span>{w['desc_en']}</p>
                </div>

                {yt_html}
              </div>
            </article>
            """)

            index_rows_html.append(f"""
            <tr>
              <td class="idx-no">#{w['no']:03d}</td>
              <td class="idx-kh">{w['kh']}</td>
              <td>{w['en']}</td>
              <td>{w['ko']}</td>
              <td>ជំពូក {ch['num']:02d} · {ch['title_kh']}</td>
              <td class="idx-pg">{word_page}p</td>
              <td class="idx-yt">{'✓' if w['yt'] else '—'}</td>
            </tr>
            """)

        chapters_html.append(f'<section class="cards-container">{"".join(cards_block)}</section>')

    html = f"""<!DOCTYPE html>
<html lang="km">
<head>
  <meta charset="utf-8" />
  <title>សៀវភៅភាសាសញ្ញាខ្មែរ — Sample 20 Words ({words_per_page}/page)</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+KR:wght@400;500;700&family=Noto+Sans+Khmer:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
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
      @bottom-center {{ content: none; background-image: none; }}
      @bottom-right {{ content: none; }}
    }}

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
      font-size: 32pt;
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
      max-width: 152mm;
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
      page-break-after: always;
      padding-top: 3mm;
    }}
    .section-kicker {{
      font-size: 8.8pt;
      font-weight: 700;
      color: #d97706;
      letter-spacing: 0.08em;
      margin-bottom: 1.5mm;
    }}
    .section-title {{
      font-size: 18pt;
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 5.5mm;
      padding-bottom: 2.5mm;
      border-bottom: 2px solid #0f172a;
    }}
    .toc-chapter {{
      margin-bottom: 5mm;
      border: 1px solid #e2e8f0;
      border-radius: 7px;
      overflow: hidden;
      break-inside: avoid;
    }}
    .toc-ch-head {{
      display: flex;
      align-items: center;
      gap: 3.5mm;
      background: #f8fafc;
      padding: 3mm 4mm;
      border-bottom: 1px solid #e2e8f0;
    }}
    .toc-badge {{
      background: #0f172a;
      color: #ffffff;
      font-weight: 700;
      font-size: 8.5pt;
      padding: 1.2mm 3mm;
      border-radius: 4px;
      flex-shrink: 0;
    }}
    .toc-titles {{
      flex: 1;
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 2.5mm;
    }}
    .toc-kh {{ font-size: 11.5pt; font-weight: 700; color: #111827; }}
    .toc-sub {{ font-size: 9pt; color: #475569; }}
    .toc-meta {{ font-size: 8.5pt; font-weight: 600; color: #0f172a; white-space: nowrap; }}

    .toc-blocks {{
      padding: 3mm 4mm;
      display: flex;
      flex-direction: column;
      gap: 2mm;
    }}
    .toc-word-block {{
      display: flex;
      align-items: flex-start;
      gap: 3mm;
      font-size: 8.3pt;
      line-height: 1.65;
    }}
    .toc-page-pill {{
      background: #fef3c7;
      color: #92400e;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: 7.8pt;
      padding: 0.4mm 2.2mm;
      border-radius: 4px;
      white-space: nowrap;
      margin-top: 0.6mm;
      flex-shrink: 0;
    }}
    .toc-word-list {{
      color: #334155;
      flex: 1;
    }}

    .guide-box {{
      margin-top: 6mm;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 4.5mm 5.5mm;
    }}
    .guide-box h3 {{
      font-size: 10pt;
      color: #0f172a;
      margin-bottom: 2.5mm;
    }}
    .guide-box ul {{
      padding-left: 5mm;
      font-size: 8.4pt;
      line-height: 1.75;
      color: #334155;
    }}
    .guide-sub {{
      display: block;
      font-size: 7.7pt;
      color: #64748b;
      margin-top: -0.5mm;
      margin-bottom: 1.2mm;
    }}

    /* Chapter Divider */
    .chapter-divider {{
      page-break-before: always;
      page-break-after: always;
      height: 262mm;
      display: flex;
      flex-direction: column;
      justify-content: center;
      padding: 8mm 10mm;
      border-left: 6px solid #0f172a;
      background: linear-gradient(90deg, #f8fafc 0%, #ffffff 65%);
      gap: 10mm;
    }}
    .ch-pill {{
      display: inline-block;
      background: #f59e0b;
      color: #0f172a;
      font-weight: 700;
      font-size: 9.5pt;
      padding: 1.4mm 4mm;
      border-radius: 4px;
      margin-bottom: 4mm;
    }}
    .ch-title-kh {{
      font-size: 26pt;
      font-weight: 700;
      color: #0f172a;
      line-height: 1.45;
      margin-bottom: 2.5mm;
    }}
    .ch-title-sub {{
      font-size: 13.5pt;
      font-weight: 600;
      color: #334155;
      margin-bottom: 3.5mm;
    }}
    .ch-desc-kh {{
      font-size: 10.5pt;
      color: #1f2937;
      line-height: 1.7;
      margin-bottom: 1.5mm;
    }}
    .ch-desc-sub {{
      font-size: 8.8pt;
      color: #64748b;
      margin-bottom: 5mm;
    }}
    .ch-count {{
      display: inline-block;
      font-size: 9pt;
      font-weight: 600;
      color: #0f172a;
      background: #e2e8f0;
      padding: 1.4mm 4mm;
      border-radius: 999px;
    }}

    .ch-toc-box {{
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }}
    .ch-toc-title {{
      background: #0f172a;
      color: #ffffff;
      font-size: 8.8pt;
      font-weight: 700;
      padding: 2.4mm 4mm;
    }}
    .ch-toc-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 8.6pt;
    }}
    .ch-toc-table td {{
      padding: 3mm 4mm;
      border-bottom: 1px solid #e5e7eb;
      vertical-align: top;
      line-height: 1.7;
    }}
    .ch-toc-table tr:last-child td {{ border-bottom: none; }}
    .div-blk-page {{
      width: 18%;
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

    /* Word Cards */
    .cards-container {{
      display: flex;
      flex-direction: column;
      gap: {cfg['card_gap']};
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
    }}
    .word-header {{
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 1.8mm;
      border-bottom: 1.5px solid #0f172a;
      padding-bottom: {cfg['hdr_pad_b']};
    }}
    .word-no {{
      background: #0f172a;
      color: #ffffff;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: {cfg['no_fs']};
      padding: 0.4mm 1.7mm;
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
      font-size: 9.5pt;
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
      font-size: 9pt;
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
    }}
    .lang-pill {{
      display: inline-block;
      font-size: {cfg['pill_fs']};
      font-weight: 700;
      padding: 0.15mm 1.4mm;
      border-radius: 3px;
      margin-right: 1.3mm;
      vertical-align: 1px;
    }}
    .kh-tag {{ background: #fef3c7; color: #92400e; }}
    .en-tag {{ background: #e0f2fe; color: #075985; font-family: 'Inter', sans-serif; }}

    .desc-text {{
      color: #1f2937;
    }}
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

    /* YouTube + Enlarged QR Box */
    .yt-box {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 2.8mm;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 3px solid #dc2626;
      border-radius: 5px;
      padding: {cfg['yt_pad']};
    }}
    .yt-info {{
      flex: 1;
      min-width: 0;
    }}
    .yt-label {{
      font-size: {cfg['yt_label_fs']};
      font-weight: 700;
      color: #b91c1c;
      margin-bottom: 0.3mm;
    }}
    .yt-url {{
      display: block;
      font-family: 'Inter', sans-serif;
      font-size: {cfg['yt_url_fs']};
      font-weight: 600;
      color: #1d4ed8;
      text-decoration: underline;
      word-break: break-all;
      margin-bottom: 0.25mm;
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
      padding: 0.6mm;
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
      page-break-before: always;
      padding-top: 3mm;
    }}
    .index-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 8.3pt;
    }}
    .index-table th {{
      background: #0f172a;
      color: #ffffff;
      text-align: left;
      padding: 2mm 2.2mm;
      font-weight: 600;
    }}
    .index-table td {{
      padding: 1.8mm 2.2mm;
      border-bottom: 1px solid #e5e7eb;
    }}
    .index-table tr:nth-child(even) {{
      background: #f8fafc;
    }}
    .idx-no {{ font-family: 'Inter', sans-serif; font-weight: 700; color: #0f172a; }}
    .idx-kh {{ font-size: 9.6pt; font-weight: 600; }}
    .idx-pg {{ font-family: 'Inter', sans-serif; font-weight: 600; color: #334155; }}
    .idx-yt {{ font-family: 'Inter', sans-serif; font-size: 8.5pt; color: #059669; font-weight: 700; text-align: center; }}
  </style>
</head>
<body>

  <!-- 1. Cover -->
  <section class="cover">
    <div class="cover-top">
      <span>សៀវភៅភាសាសញ្ញាខ្មែរ · KHMER SIGN LANGUAGE EDITION</span>
      <span>KOICA · KSD ARCHIVE</span>
    </div>
    <div class="cover-center">
      <div class="cover-badge">{cfg['badge']}</div>
      <div class="cover-kh">សៀវភៅភាសាសញ្ញាខ្មែរ</div>
      <div class="cover-en">Khmer Sign Language Visual Guide &amp; Video Dictionary</div>
      <div class="cover-ko">크메르어 수화 정리 책 (샘플 20단어 · 1페이지 {words_per_page}단어)</div>
      <div class="cover-desc-box">
        <p class="cover-desc-kh">
          សៀវភៅសិក្សាភាសាសញ្ញាខ្មែរដែលរួមបញ្ចូលរូបភាពកាយវិការ ការពន្យល់ជាភាសាខ្មែរ និងភាសាអង់គ្លេស
          ព្រមទាំងតំណភ្ជាប់វីដេអូ YouTube និងកូដ QR សម្រាប់ស្កេនទស្សនាបានយ៉ាងងាយស្រួល។
        </p>
        <p class="cover-desc-sub">
          Visual Khmer Sign Language handbook with sign illustrations, Khmer &amp; English movement descriptions,
          and large scannable YouTube video QR codes. · 캄보디아 독자를 위한 크메르어 중심 수화 학습서
        </p>
      </div>
    </div>
    <div class="cover-footer">
      <span>ពាក្យសរុប៖ {total_words} ពាក្យ (២ ជំពូក) · Total: {total_words} words</span>
      <span>កាលបរិច្ឆេទ៖ {today_str}</span>
    </div>
  </section>

  <!-- 2. TOC -->
  <section class="toc-page">
    <div class="section-kicker">មាតិកា · TABLE OF CONTENTS</div>
    <h1 class="section-title">មាតិកា · Contents · 목차</h1>
    {''.join(toc_rows_html)}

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
  </section>

  <!-- 3. Chapters & Body -->
  {''.join(chapters_html)}

  <!-- 4. Index -->
  <section class="index-page">
    <div class="section-kicker">លិបិក្រម · INDEX</div>
    <h1 class="section-title">លិបិក្រម · Index · 색인 ({total_words} ពាក្យ)</h1>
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
      <tbody>
        {''.join(index_rows_html)}
      </tbody>
    </table>
  </section>

</body>
</html>
"""
    return html

def render_pdf(html_path: Path, pdf_path: Path):
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome_exe):
        chrome_exe = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    cmd = [
        chrome_exe,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={str(pdf_path)}",
        html_path.as_uri()
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        print("STDERR:", res.stderr, flush=True)
        sys.exit(1)
    print(f"PDF generated: {pdf_path} ({pdf_path.stat().st_size:,} bytes)", flush=True)

def main():
    for wpp, stem in [(3, "sample_20_words"), (4, "sample_20_words_4per_page")]:
        html_path = OUT_DIR / f"{stem}.html"
        pdf_path = OUT_DIR / f"{stem}.pdf"
        html = build_html(words_per_page=wpp)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        render_pdf(html_path, pdf_path)

if __name__ == "__main__":
    main()
