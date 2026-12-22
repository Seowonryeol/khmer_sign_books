"""
stage1_inventory.py

1. D:\discovery_all_sign_lang_images 내 모든 정상 크메르어 수화 이미지를 전수 스캔 (중복 제거).
2. 구글 스프레드시트(Vocabulary Request)의 C/D/I/J/K열(단어, 영어, 카테고리, 유튜브 URL) 매칭.
3. KSD 메타데이터 및 기존 descriptions_db.json 병합.
4. 빈출도 기준 점수 산정 후 D:\khmer_sign_books\raw_inventory.json 저장.
"""
import json, pickle, re, sys
from pathlib import Path
from PIL import Image
import gspread
from google.auth.transport.requests import Request

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(r"C:\Users\dnjsf\.gemini\antigravity\scratch\khmer-sign-app\backend")
IMG_DIR = Path(r"D:\discovery_all_sign_lang_images")
OUT_DIR = Path(r"D:\khmer_sign_books")
SCRATCH = Path(r"C:\Users\dnjsf\.gemini\antigravity\brain\353a526c-19cd-49c6-b655-6b9ca494a92d\scratch")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SPREADSHEET_ID = "1ZTUk1XGTzDAvLNZlkyVelcsMnnsci0D2jm9ZuOuH3_M"

def norm_kh(text: str) -> str:
    if not text:
        return ""
    t = text.strip().replace("\u200b", "")
    t = re.sub(r'[\(\[\{（].*?[\)\]\}）]', '', t)
    t = re.sub(r'[<>:"/\\|?*\s_\-]+', '', t)
    return t

def parse_image_filename(path: Path):
    stem = path.stem.strip()
    if stem.startswith("no_khmer_"):
        return None
    # Split on underscore carefully
    parts = stem.split("_")
    kh = parts[0].strip().replace("\u200b", "")
    if not kh:
        return None
    ko = ""
    en = ""
    rest = parts[1:]
    if len(rest) >= 2 and rest[0] == "no" and rest[1] == "korean":
        ko = ""
        en_raw = "_".join(rest[2:]).strip()
        en = "" if en_raw in ("no_english", "no", "") else en_raw
    elif len(rest) >= 1:
        ko_raw = rest[0].strip()
        ko = "" if ko_raw in ("no_korean", "no", "") else ko_raw
        if len(rest) >= 2:
            en_raw = "_".join(rest[1:]).strip()
            en = "" if en_raw in ("no_english", "no", "") else en_raw
    # Clean artifacts like "no_english" inside ko/en
    if ko == "no_english":
        ko = ""
    if en.endswith("_no_english"):
        en = en[:-11].strip()
    # If ko contains only Khmer chars and en contains Korean, fix swapped fields (e.g. ឪពុក_ពុក_아버지_no_english)
    if ko and re.match(r'^[\u1780-\u17FF\s/]+$', ko) and en and re.search(r'[\uAC00-\uD7A3]', en):
        ko = en
        en = ""
    return {"kh": kh, "ko": ko, "en": en}

def main():
    print("1. Loading Google Sheet metadata...", flush=True)
    token_file = BASE_DIR / "credentials" / "token_google_sheets.pickle"
    with open(token_file, "rb") as f:
        creds = pickle.load(f)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    client = gspread.authorize(creds)
    sheet = client.open_by_key(SPREADSHEET_ID).sheet1
    all_vals = sheet.get_all_values()

    sheet_map = {}
    for row_idx, r in enumerate(all_vals[2:], start=3):
        kh = r[2].strip() if len(r) > 2 else ""
        en = r[3].strip() if len(r) > 3 else ""
        cat_kh = r[8].strip() if len(r) > 8 else ""
        cat_en = r[9].strip() if len(r) > 9 else ""
        yt = r[10].strip() if len(r) > 10 else ""
        if not kh:
            continue
        nk = norm_kh(kh)
        has_yt = bool(yt and ("youtu.be" in yt or "youtube.com" in yt))
        is_core_row = (row_idx <= 1208)
        prev = sheet_map.get(nk)
        if not prev or (has_yt and not prev["yt"]) or (is_core_row and not prev["is_core_row"]):
            sheet_map[nk] = {
                "kh": kh,
                "en": en if en != kh else "",
                "cat_kh": cat_kh or (prev["cat_kh"] if prev else ""),
                "cat_en": cat_en or (prev["cat_en"] if prev else ""),
                "yt": yt if has_yt else (prev["yt"] if prev else ""),
                "sheet_row": min(row_idx, prev["sheet_row"]) if prev else row_idx,
                "is_core_row": is_core_row or (prev["is_core_row"] if prev else False),
            }
    print(f"   Sheet unique Khmer keys: {len(sheet_map)} (with YT: {sum(1 for v in sheet_map.values() if v['yt'])})", flush=True)

    # Load existing verified descriptions_db.json
    desc_db = {}
    desc_path = OUT_DIR / "descriptions_db.json"
    if desc_path.exists():
        with open(desc_path, "r", encoding="utf-8") as f:
            desc_db = json.load(f)
    desc_nk = {norm_kh(k): v for k, v in desc_db.items()}

    print("2. Scanning local sign images...", flush=True)
    by_nk = {}
    total_files = 0
    corrupt_cnt = 0
    for p in IMG_DIR.iterdir():
        if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            continue
        parsed = parse_image_filename(p)
        if not parsed:
            continue
        total_files += 1
        try:
            fsize = p.stat().st_size
            if fsize <= 100:
                corrupt_cnt += 1
                continue
        except Exception:
            corrupt_cnt += 1
            continue

        nk = norm_kh(parsed["kh"])
        if not nk:
            continue

        # Keep largest/best file if duplicate nk
        prev = by_nk.get(nk)
        if prev is None or fsize > prev["fsize"]:
            by_nk[nk] = {
                "nk": nk,
                "kh": parsed["kh"],
                "ko": parsed["ko"] or (prev["ko"] if prev else ""),
                "en": parsed["en"] or (prev["en"] if prev else ""),
                "img": str(p),
                "fsize": fsize,
            }
        else:
            if not prev["ko"] and parsed["ko"]:
                prev["ko"] = parsed["ko"]
            if not prev["en"] and parsed["en"]:
                prev["en"] = parsed["en"]

    print(f"   Scanned {total_files} Khmer image files -> {len(by_nk)} unique Khmer words (corrupt skipped: {corrupt_cnt})", flush=True)

    # Merge with Sheet & Score frequency priority
    items = []
    for nk, rec in by_nk.items():
        s = sheet_map.get(nk, {})
        d = desc_nk.get(nk, {})
        en = d.get("en") or rec["en"] or s.get("en", "")
        ko = d.get("ko") or rec["ko"]
        yt = d.get("yt") or s.get("yt", "")
        cat_kh = s.get("cat_kh", "")
        cat_en = s.get("cat_en", "")
        is_core = bool(s.get("is_core_row", False))
        sheet_row = s.get("sheet_row", 999999)

        # Priority score for frequency tiering (higher = more essential / frequent)
        score = 0
        if nk in desc_nk:
            score += 10000  # Already verified sample 20
        if is_core:
            score += 5000 - min(sheet_row, 1500)  # Curated core sheet rows 3..1208
        if en:
            score += 800  # Has English meaning (KSD core vocabulary)
        if ko:
            score += 400  # Has Korean meaning
        if yt:
            score += 300  # Has YouTube sign video
        # Shorter, non-compound Khmer words tend to be higher-frequency core words
        kh_len = len(rec["kh"])
        if 2 <= kh_len <= 8:
            score += 250
        elif kh_len <= 14:
            score += 100
        # Penalize parenthetical disambiguations slightly so base words appear first
        if "(" in rec["kh"] or "/" in rec["kh"]:
            score -= 150

        items.append({
            "nk": nk,
            "kh": rec["kh"],
            "en": en,
            "ko": ko,
            "img": rec["img"],
            "yt": yt,
            "sheet_cat_kh": cat_kh,
            "sheet_cat_en": cat_en,
            "is_core": is_core,
            "priority_score": score,
            "has_desc": nk in desc_nk,
        })

    items.sort(key=lambda x: (-x["priority_score"], x["kh"]))

    # Assign initial tiers (1: 500, 2: 501..1000, 3: 1001..2000, 4: 2001..end)
    for idx, it in enumerate(items, start=1):
        it["rank"] = idx
        if idx <= 500:
            it["tier"] = 1
        elif idx <= 1000:
            it["tier"] = 2
        elif idx <= 2000:
            it["tier"] = 3
        else:
            it["tier"] = 4

    out_path = OUT_DIR / "raw_inventory.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    t1 = [x for x in items if x["tier"] == 1]
    t2 = [x for x in items if x["tier"] == 2]
    t3 = [x for x in items if x["tier"] == 3]
    t4 = [x for x in items if x["tier"] == 4]
    print(f"\n=== INVENTORY READY: {out_path} ===", flush=True)
    print(f"  Total unique valid Khmer words: {len(items)}", flush=True)
    print(f"  Tier 1 (Vol 1): {len(t1)} (with YT: {sum(1 for x in t1 if x['yt'])}, with EN: {sum(1 for x in t1 if x['en'])})", flush=True)
    print(f"  Tier 2 (Vol 2 add): {len(t2)} (with YT: {sum(1 for x in t2 if x['yt'])}, with EN: {sum(1 for x in t2 if x['en'])})", flush=True)
    print(f"  Tier 3 (Vol 3 add): {len(t3)} (with YT: {sum(1 for x in t3 if x['yt'])}, with EN: {sum(1 for x in t3 if x['en'])})", flush=True)
    print(f"  Tier 4 (Vol 4 add): {len(t4)} (with YT: {sum(1 for x in t4 if x['yt'])}, with EN: {sum(1 for x in t4 if x['en'])})", flush=True)

if __name__ == "__main__":
    main()
