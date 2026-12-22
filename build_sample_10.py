import base64, io, os, subprocess, sys
from datetime import datetime
from pathlib import Path
from PIL import Image
import qrcode

sys.stdout.reconfigure(encoding="utf-8")

OUT_DIR = Path(r"D:\khmer_sign_books")
OUT_DIR.mkdir(parents=True, exist_ok=True)

IMG_DIR = Path(r"D:\discovery_all_sign_lang_images")

CHAPTERS = [
    {
        "num": 1,
        "title_kh": "ការសួរសុខទុក្ខ និងមនុស្ស",
        "title_ko": "인사 · 사람",
        "title_en": "Greetings & People",
        "subtitle": "일상에서 가장 먼저 배우는 기본 인사와 사람 관련 수화 표현",
        "words": [
            {
                "no": 1,
                "kh": "អរគុណ",
                "ko": "감사합니다",
                "en": "Thank you",
                "img": str(IMG_DIR / "អរគុណ_감사합니다_no_english.png"),
                "yt": "",
                "desc_kh": "ដាក់បាតដៃស្តាំលាតត្រង់ចង្អុលចុះក្រោមនៅមុខទ្រូង បន្ទាប់មកលើកដៃស្តាំកោងទៅមុខដើម្បីផ្គុំបាតដៃទាំងពីរជាប់គ្នាដោយទន់ភ្លន់នៅខាងឆ្វេងទ្រូង ដូចជាកាយវិការសំពះអរគុណដ៏គួរសម។",
                "desc_en": "Start with your right flat hand positioned at the chest with fingers pointing downward, then gently arc it forward and upward to press both flat palms neatly together in front of the left side of your chest in a respectful thanking gesture."
            },
            {
                "no": 2,
                "kh": "ឪពុក",
                "ko": "아버지",
                "en": "Father",
                "img": str(IMG_DIR / "ឪពុក_ពុក_아버지_no_english.png"),
                "yt": "https://youtu.be/dDN2sAabQtw",
                "desc_kh": "លាតម្រាមដៃចង្អុលស្តាំដាក់ផ្តេកនៅក្រោមច្រមុះដោយលើកមេដៃចង្អុលឡើងលើ បន្ទាប់មកទាញដៃស្តាំចេញទៅខាងស្តាំ ខណៈពេលបត់ម្រាមដៃផ្សេងទៀតក្តាប់ជាកណ្តាប់ដៃ ហើយរក្សាមេដៃឱ្យនៅលើដដែល។",
                "desc_en": "Hold your extended right index finger horizontally just beneath your nose with the thumb pointing upward, then move the hand outward to the right while curling the fingers into a closed fist and keeping the thumb raised."
            },
            {
                "no": 3,
                "kh": "គ្រូ",
                "ko": "선생님",
                "en": "Teacher",
                "img": str(IMG_DIR / "គ្រូ_선생님_teacher.jpg"),
                "yt": "https://youtu.be/6d8OuFEV5Yo",
                "desc_kh": "ដំបូង លើកដៃទាំងពីរឡើងក្បែរសៀតផ្កាដោយច្បិចចុងម្រាមដៃចូលគ្នា រួចរុញទៅមុខពីរដងជាប់គ្នា។ បន្ទាប់មក ទម្លាក់បាតដៃទាំងពីរលាតត្រង់ទល់មុខគ្នានៅមុខទ្រូង ហើយអូសចុះក្រោមស្របគ្នា។",
                "desc_en": "First, raise both hands near your temples with the fingertips pinched together and push them forward twice. Next, lower both flat hands in front of your torso with palms facing each other and thumbs up, then glide them straight downward."
            },
            {
                "no": 4,
                "kh": "មិត្តភក្តិ",
                "ko": "친구",
                "en": "Friend",
                "img": str(IMG_DIR / "មិត្តភក្តិ_친구_friend.png"),
                "yt": "https://youtu.be/BzmV4KsDIVc",
                "desc_kh": "លាតដៃទាំងពីរចេញនៅចំហៀងខ្លួនត្រឹមចង្កេះដោយបត់ម្រាមដៃបន្តិច បន្ទាប់មកទាញដៃទាំងពីរចូលមកកណ្តាលដើម្បីចាប់ដៃគ្នា ហើយអង្រួនដៃដែលក្តាប់ជាប់គ្នានោះឡើងចុះពីរដងយ៉ាងស្និទ្ធស្នាល។",
                "desc_en": "Begin with both slightly curved open hands held apart at waist level, bring them smoothly inward toward the center to clasp together like a warm handshake, and gently shake the clasped hands up and down twice."
            },
            {
                "no": 5,
                "kh": "គ្រួសារ",
                "ko": "가족",
                "en": "Family",
                "img": str(IMG_DIR / "គ្រួសារ_가족_family.jpg"),
                "yt": "https://youtu.be/nejTnNERgmw",
                "desc_kh": "លើកដៃទាំងពីរនៅមុខទ្រូងដោយលាតមេដៃនិងកូនដៃចេញ ខណៈចុងមេដៃទាំងពីរប៉ះគ្នា បន្ទាប់មកគូសជារង្វង់ផ្តេកធំចេញទៅខាងក្រៅហើយកោងចូលមកខាងមុខវិញ រហូតដល់កូនដៃទាំងពីរប៉ះជាប់គ្នា។",
                "desc_en": "Hold both hands in front of your chest with thumbs and pinky fingers extended so the thumb tips touch. Sweep both hands outward and forward in a wide horizontal circle until the pinky edges meet together in front of your body."
            },
        ]
    },
    {
        "num": 2,
        "title_kh": "សត្វ",
        "title_ko": "동물",
        "title_en": "Animals",
        "subtitle": "친숙한 동물들의 특징적인 움직임을 표현하는 크메르어 수화",
        "words": [
            {
                "no": 6,
                "kh": "ឆ្កែ",
                "ko": "개",
                "en": "Dog",
                "img": str(IMG_DIR / "ឆ្កែ_개_no_english.png"),
                "yt": "https://youtu.be/plQjJpQNPHU",
                "desc_kh": "លើកដៃស្តាំឡើងក្បែរមាត់ដោយលាតនិងកោងម្រាមដៃទាំងប្រាំបន្តិច បែរបាតដៃទៅមុខ បន្ទាប់មករុញដៃស្តាំទៅមុខពីរដងជាប់គ្នា ខណៈពេលបើកមាត់បន្តិចដូចកាយវិការឆ្កែព្រុស។",
                "desc_en": "Raise your right hand beside your mouth with all five fingers spread and slightly curved like a claw, palm facing outward, then thrust the hand forward twice in quick succession while slightly opening your mouth."
            },
            {
                "no": 7,
                "kh": "ឆ្មា",
                "ko": "고양이",
                "en": "Cat",
                "img": str(IMG_DIR / "ឆ្មា_고양이_cat.png"),
                "yt": "https://youtu.be/xRX_BzeC7hM",
                "desc_kh": "ដាក់ដៃទាំងពីរក្បែរថ្ពាល់ទាំងសងខាងដោយច្បិចមេដៃនិងម្រាមដៃចង្អុលជាប់គ្នា ហើយលាតម្រាមដៃបីទៀតឡើងលើ បន្ទាប់មកអូសដៃទាំងពីរចេញទៅសងខាងផ្តេកដូចកាយវិការទាញពុកមាត់ឆ្មា។",
                "desc_en": "Position both hands beside your cheeks with the thumb and index finger pinched together and the remaining three fingers raised upward, then pull both hands horizontally outward in opposite directions to mimic a cat's whiskers."
            },
            {
                "no": 8,
                "kh": "ដំរី",
                "ko": "코끼리",
                "en": "Elephant",
                "img": str(IMG_DIR / "ដំរី_코끼리_elephant.png"),
                "yt": "https://youtu.be/SAX22Xn50Ck",
                "desc_kh": "ដាក់បាតដៃស្តាំលាតត្រង់ក្បែរច្រមុះដោយចង្អុលចុងម្រាមដៃចុះក្រោម បន្ទាប់មកអូសដៃចុះក្រោមហើយកោងឡើងទៅខាងមុខផ្នែកខាងស្តាំដោយផ្កាប់បាតដៃចុះ ដើម្បីបង្ហាញរូបរាងប្រមោយដំរី។",
                "desc_en": "Place your right flat hand close to your nose with the fingers pointing straight downward, then sweep the hand down and curve it outward and slightly upward to the right with palm facing down, tracing an elephant's long trunk."
            },
            {
                "no": 9,
                "kh": "ត្រី",
                "ko": "물고기",
                "en": "Fish",
                "img": str(IMG_DIR / "ត្រី_물고기_fish.jpg"),
                "yt": "https://youtu.be/AhsVPEPLO50",
                "desc_kh": "ដាក់បាតដៃស្តាំលាតត្រង់បញ្ឈរនៅមុខទ្រូងដោយផ្គុំម្រាមដៃជាប់គ្នា និងដាក់មេដៃនៅផ្នែកខាងលើ បន្ទាប់មករំកិលដៃទៅមុខនិងចុះក្រោមបន្តិចជាចលនារលកកោងចុះឡើងដូចត្រីកំពុងហែលទឹក។",
                "desc_en": "Hold your right flat hand upright in front of your chest with the fingers pressed together and the thumb resting on top, then glide the hand forward and slightly downward in a smooth, wavy side-to-side motion like a swimming fish."
            },
            {
                "no": 10,
                "kh": "បក្សី",
                "ko": "새",
                "en": "Bird",
                "img": str(IMG_DIR / "បក្សី_새_no_english.png"),
                "yt": "https://youtu.be/M_AZxIGBSJM",
                "desc_kh": "ដំបូង យកដៃស្តាំប៉ះក្បែរសៀតផ្កាខាងស្តាំហើយអូសចុះបន្តិច បន្ទាប់មកលាតដៃទាំងពីរចេញទៅសងខាងដោយផ្ងារបាតដៃឡើងលើ រួចទទះឬរំកិលបាតដៃទាំងពីរឡើងចុះៗដូចសត្វបក្សីទទះស្លាបហើរ។",
                "desc_en": "First, touch the right side of your temple with your right hand and slide it slightly downward. Then extend both arms out to the sides with open palms facing upward and flap both hands up and down repeatedly like a bird's wings."
            },
        ]
    }
]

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

def build_html():
    today_str = datetime.now().strftime("%Y.%m.%d")
    total_words = sum(len(ch["words"]) for ch in CHAPTERS)

    toc_rows_html = []
    for ch in CHAPTERS:
        start_no = ch["words"][0]["no"]
        end_no = ch["words"][-1]["no"]
        toc_rows_html.append(f"""
        <div class="toc-item">
          <div class="toc-badge">CH {ch['num']:02d}</div>
          <div class="toc-titles">
            <div class="toc-kh">{ch['title_kh']}</div>
            <div class="toc-sub">{ch['title_ko']} · {ch['title_en']}</div>
          </div>
          <div class="toc-meta">{len(ch['words'])} words (#{start_no:03d}–#{end_no:03d})</div>
        </div>
        """)

    chapters_html = []
    index_rows_html = []

    for ch in CHAPTERS:
        chapters_html.append(f"""
        <section class="chapter-divider">
          <div class="ch-pill">CHAPTER {ch['num']:02d}</div>
          <h1 class="ch-title-kh">{ch['title_kh']}</h1>
          <h2 class="ch-title-sub">{ch['title_ko']} &nbsp;|&nbsp; {ch['title_en']}</h2>
          <p class="ch-desc">{ch['subtitle']}</p>
          <div class="ch-count">수록 단어: {len(ch['words'])}개</div>
        </section>
        """)

        cards_block = []
        for w in ch["words"]:
            img_uri = image_to_data_uri(w["img"])
            yt_html = ""
            if w["yt"]:
                qr_uri = make_qr_data_uri(w["yt"])
                yt_html = f"""
                <div class="yt-box">
                  <div class="yt-info">
                    <div class="yt-label">▶ YouTube 수화 영상 · វីដេអូ</div>
                    <a class="yt-url" href="{w['yt']}">{w['yt']}</a>
                    <div class="yt-hint">QR 스캔으로 스마트폰에서 바로 시청</div>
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
                  <span class="meaning-ko">{w['ko']}</span>
                  <span class="header-dot">·</span>
                  <span class="meaning-en">{w['en']}</span>
                </div>

                <div class="desc-section">
                  <p class="desc-text desc-kh"><span class="lang-pill kh-tag">KH</span>{w['desc_kh']}</p>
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
              <td>{w['ko']}</td>
              <td>{w['en']}</td>
              <td>CH {ch['num']:02d} ({ch['title_ko']})</td>
              <td class="idx-yt">{'✓ YouTube' if w['yt'] else '—'}</td>
            </tr>
            """)

        chapters_html.append(f'<section class="cards-container">{"".join(cards_block)}</section>')

    html = f"""<!DOCTYPE html>
<html lang="km">
<head>
  <meta charset="utf-8" />
  <title>Khmer Sign Language Illustrated Guide — Sample 10 Words</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+KR:wght@400;500;700&family=Noto+Sans+Khmer:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    @page {{
      size: A4;
      margin: 11mm 12mm 12mm 12mm;
      @bottom-center {{
        content: counter(page);
        font-family: 'Inter', sans-serif;
        font-size: 8.5pt;
        color: #6b7280;
      }}
    }}
    @page :first {{
      margin: 0;
      @bottom-center {{ content: none; }}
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
      font-size: 10pt;
      letter-spacing: 0.08em;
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
      letter-spacing: 0.05em;
    }}
    .cover-kh {{
      font-size: 30pt;
      font-weight: 700;
      line-height: 1.45;
      color: #fef3c7;
      margin-bottom: 5mm;
    }}
    .cover-ko {{
      font-size: 24pt;
      font-weight: 700;
      line-height: 1.3;
      margin-bottom: 4mm;
    }}
    .cover-en {{
      font-size: 14pt;
      font-weight: 400;
      color: #cbd5e1;
      margin-bottom: 12mm;
    }}
    .cover-desc {{
      font-size: 10.5pt;
      line-height: 1.75;
      color: #e2e8f0;
      max-width: 145mm;
      border-left: 3px solid #f59e0b;
      padding-left: 5mm;
    }}
    .cover-footer {{
      border-top: 1px solid rgba(255,255,255,0.2);
      padding-top: 6mm;
      display: flex;
      justify-content: space-between;
      font-size: 9.5pt;
      color: #94a3b8;
    }}

    /* TOC Page */
    .toc-page {{
      page-break-after: always;
      padding-top: 6mm;
    }}
    .section-kicker {{
      font-size: 9pt;
      font-weight: 700;
      color: #d97706;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      margin-bottom: 2mm;
    }}
    .section-title {{
      font-size: 19pt;
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 7mm;
      padding-bottom: 3mm;
      border-bottom: 2px solid #0f172a;
    }}
    .toc-item {{
      display: flex;
      align-items: center;
      gap: 5mm;
      padding: 4mm;
      border-bottom: 1px solid #e5e7eb;
    }}
    .toc-badge {{
      background: #0f172a;
      color: #ffffff;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: 9.5pt;
      padding: 1.5mm 3.5mm;
      border-radius: 4px;
      flex-shrink: 0;
    }}
    .toc-titles {{ flex: 1; }}
    .toc-kh {{ font-size: 13pt; font-weight: 700; color: #111827; line-height: 1.5; }}
    .toc-sub {{ font-size: 9.5pt; color: #4b5563; }}
    .toc-meta {{ font-size: 9pt; color: #6b7280; font-family: 'Inter', sans-serif; white-space: nowrap; }}

    .guide-box {{
      margin-top: 10mm;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 5.5mm;
    }}
    .guide-box h3 {{
      font-size: 10.5pt;
      color: #0f172a;
      margin-bottom: 3mm;
    }}
    .guide-box ul {{
      padding-left: 5mm;
      font-size: 9.2pt;
      line-height: 1.75;
      color: #334155;
    }}

    /* Chapter Divider */
    .chapter-divider {{
      page-break-before: always;
      page-break-after: always;
      height: 260mm;
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: flex-start;
      padding: 0 12mm;
      border-left: 6px solid #0f172a;
      background: linear-gradient(90deg, #f8fafc 0%, #ffffff 65%);
    }}
    .ch-pill {{
      background: #f59e0b;
      color: #0f172a;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: 10pt;
      padding: 1.5mm 4mm;
      border-radius: 4px;
      letter-spacing: 0.08em;
      margin-bottom: 5mm;
    }}
    .ch-title-kh {{
      font-size: 28pt;
      font-weight: 700;
      color: #0f172a;
      line-height: 1.5;
      margin-bottom: 3mm;
    }}
    .ch-title-sub {{
      font-size: 15pt;
      font-weight: 600;
      color: #334155;
      margin-bottom: 5mm;
    }}
    .ch-desc {{
      font-size: 10.5pt;
      color: #475569;
      margin-bottom: 8mm;
    }}
    .ch-count {{
      font-size: 9.5pt;
      font-weight: 600;
      color: #0f172a;
      background: #e2e8f0;
      padding: 1.5mm 4mm;
      border-radius: 999px;
    }}

    /* Word Card — Strict 1/3 Left Image : 2/3 Right Text, 3 cards per A4 page (85mm each) */
    .cards-container {{
      display: flex;
      flex-direction: column;
      gap: 4.5mm;
    }}
    .word-card {{
      display: flex;
      flex-direction: row;
      width: 100%;
      height: 85mm;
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
      padding: 2.5mm;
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
      padding: 1.5mm;
    }}
    .img-frame img {{
      max-width: 100%;
      max-height: 76mm;
      width: auto;
      height: auto;
      object-fit: contain;
      display: block;
    }}

    .col-right {{
      width: 66.667%;
      flex: 0 0 66.667%;
      padding: 3mm 4.2mm;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 1.8mm;
    }}
    .word-header {{
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 2mm;
      border-bottom: 1.5px solid #0f172a;
      padding-bottom: 1.6mm;
    }}
    .word-no {{
      background: #0f172a;
      color: #ffffff;
      font-family: 'Inter', sans-serif;
      font-weight: 700;
      font-size: 8.2pt;
      padding: 0.6mm 2mm;
      border-radius: 4px;
      flex-shrink: 0;
      align-self: center;
    }}
    .word-kh {{
      font-size: 14pt;
      font-weight: 700;
      color: #0f172a;
      line-height: 1.3;
    }}
    .header-sep {{
      color: #cbd5e1;
      font-size: 10.5pt;
      margin: 0 0.4mm;
    }}
    .meaning-ko {{
      font-size: 10.2pt;
      font-weight: 700;
      color: #1e3a5f;
    }}
    .header-dot {{
      color: #94a3b8;
      font-size: 9.8pt;
    }}
    .meaning-en {{
      font-family: 'Inter', sans-serif;
      font-size: 9.5pt;
      font-weight: 500;
      color: #475569;
    }}

    .desc-section {{
      display: flex;
      flex-direction: column;
      gap: 2mm;
      flex: 1;
      justify-content: center;
    }}
    .lang-pill {{
      display: inline-block;
      font-family: 'Inter', sans-serif;
      font-size: 6.8pt;
      font-weight: 700;
      padding: 0.25mm 1.5mm;
      border-radius: 3px;
      margin-right: 1.6mm;
      vertical-align: 1px;
    }}
    .kh-tag {{ background: #fef3c7; color: #92400e; }}
    .en-tag {{ background: #e0f2fe; color: #075985; }}

    .desc-text {{
      font-size: 8.3pt;
      color: #1f2937;
    }}
    .desc-kh {{
      line-height: 1.58;
    }}
    .desc-en {{
      font-family: 'Inter', sans-serif;
      font-size: 8.2pt;
      line-height: 1.4;
      color: #374151;
    }}

    /* Compact YouTube + QR Box */
    .yt-box {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 3mm;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 3px solid #dc2626;
      border-radius: 5px;
      padding: 1.6mm 2.6mm;
    }}
    .yt-info {{
      flex: 1;
      min-width: 0;
    }}
    .yt-label {{
      font-size: 7.4pt;
      font-weight: 700;
      color: #b91c1c;
      margin-bottom: 0.4mm;
    }}
    .yt-url {{
      display: block;
      font-family: 'Inter', sans-serif;
      font-size: 8.2pt;
      font-weight: 600;
      color: #1d4ed8;
      text-decoration: underline;
      word-break: break-all;
      margin-bottom: 0.3mm;
    }}
    .yt-hint {{
      font-size: 6.8pt;
      color: #64748b;
    }}
    .yt-qr {{
      flex: 0 0 15mm;
      width: 15mm;
      height: 15mm;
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
      padding-top: 4mm;
    }}
    .index-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 9pt;
    }}
    .index-table th {{
      background: #0f172a;
      color: #ffffff;
      text-align: left;
      padding: 2.2mm 3mm;
      font-weight: 600;
    }}
    .index-table td {{
      padding: 2.2mm 3mm;
      border-bottom: 1px solid #e5e7eb;
    }}
    .index-table tr:nth-child(even) {{
      background: #f8fafc;
    }}
    .idx-no {{ font-family: 'Inter', sans-serif; font-weight: 700; color: #0f172a; }}
    .idx-kh {{ font-size: 10.5pt; font-weight: 600; }}
    .idx-yt {{ font-family: 'Inter', sans-serif; font-size: 8.5pt; color: #059669; font-weight: 600; }}
  </style>
</head>
<body>

  <!-- 1. Cover -->
  <section class="cover">
    <div class="cover-top">
      <span>KHMER SIGN LANGUAGE ILLUSTRATED EDITION</span>
      <span>KOICA · KSD ARCHIVE</span>
    </div>
    <div class="cover-center">
      <div class="cover-badge">SAMPLE EDITION · 10 WORDS (3 CARDS / PAGE)</div>
      <div class="cover-kh">សៀវភៅភាសាសញ្ញាខ្មែរ</div>
      <div class="cover-ko">크메르어 수화 정리 책 (샘플 10단어)</div>
      <div class="cover-en">Khmer Sign Language Visual Guide &amp; Video Dictionary</div>
      <p class="cover-desc">
        1페이지당 3개 단어, 좌측 이미지(1/3)와 우측 텍스트·QR(2/3) 황금 비율로 구성한 크메르어 수화 학습서입니다.
        각 단어의 수화 동작을 크메르어와 영어 각 3줄 내외의 풍부한 줄글로 설명합니다.
      </p>
    </div>
    <div class="cover-footer">
      <span>수록 단어: 총 {total_words}개 (2개 주제 챕터)</span>
      <span>발행일: {today_str}</span>
    </div>
  </section>

  <!-- 2. TOC -->
  <section class="toc-page">
    <div class="section-kicker">Table of Contents</div>
    <h1 class="section-title">목차 · មាតិកា</h1>
    {''.join(toc_rows_html)}

    <div class="guide-box">
      <h3>📖 이 책의 구성 안내 (1/3 : 2/3 비율 · 1페이지 3단어)</h3>
      <ul>
        <li><strong>좌측 영역 (1/3)</strong>: 캄보디아 교육청소년체육부(MoEYS) Signs Discovery 공식 수화 일러스트</li>
        <li><strong>우측 상단 (1줄 표제어)</strong>: 일련번호 · 크메르어 단어 · 한국어 뜻 · 영어 뜻을 한 줄로 정렬</li>
        <li><strong>우측 중단 (각 3줄 동작 설명)</strong>: 손 모양·위치·움직임 순서를 크메르어(KH)와 영어(EN) 각 3줄 내외로 상세 서술</li>
        <li><strong>우측 하단 (유튜브 &amp; QR)</strong>: 유튜브 영상이 등록된 단어는 클릭 링크와 스마트폰 스캔용 QR 코드를 함께 제공</li>
      </ul>
    </div>
  </section>

  <!-- 3. Chapters & Body -->
  {''.join(chapters_html)}

  <!-- 4. Index -->
  <section class="index-page">
    <div class="section-kicker">Index</div>
    <h1 class="section-title">색인 · លិបិក្រម ({total_words}단어)</h1>
    <table class="index-table">
      <thead>
        <tr>
          <th style="width:10%;">번호</th>
          <th style="width:22%;">크메르어</th>
          <th style="width:16%;">한국어</th>
          <th style="width:18%;">English</th>
          <th style="width:22%;">챕터</th>
          <th style="width:12%;">영상</th>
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

def main():
    html_path = OUT_DIR / "sample_10_words.html"
    pdf_path = OUT_DIR / "sample_10_words.pdf"

    html = build_html()
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"HTML written: {html_path} ({html_path.stat().st_size:,} bytes)", flush=True)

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
    print(f"PDF generated successfully: {pdf_path} ({pdf_path.stat().st_size:,} bytes)", flush=True)

if __name__ == "__main__":
    main()
