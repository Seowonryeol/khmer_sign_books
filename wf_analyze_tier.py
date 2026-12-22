import json
from pathlib import Path

OUT_DIR = Path(r"D:\khmer_sign_books")
INV_PATH = OUT_DIR / "raw_inventory.json"
DB_PATH = OUT_DIR / "descriptions_db.json"

target_tier = int(args.get("tier", 1))
max_items = int(args.get("max_items", 500))
batch_size = int(args.get("batch_size", 10))
wave_size = int(args.get("wave_size", 8))

with open(INV_PATH, "r", encoding="utf-8") as f:
    inventory = json.load(f)

db = {}
if DB_PATH.exists():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        db = json.load(f)

# Find items in target_tier that do not yet have desc_kh + cat_35
pending = []
for it in inventory:
    if it["tier"] != target_tier:
        continue
    kh = it["kh"]
    existing = db.get(kh)
    if existing and existing.get("desc_kh") and existing.get("desc_en") and existing.get("cat_35"):
        continue
    pending.append(it)
    if len(pending) >= max_items:
        break

log(f"Tier {target_tier}: {len(pending)} pending items to analyze (already in DB: {len(db)})")

CAT_LIST_STR = """1:Greetings/Politeness, 2:Khmer Alphabet/Symbols, 3:Numbers/Units, 4:Family/Relationships, 5:Occupations,
6:Body/Anatomy, 7:Health/Medicine, 8:Dishes/Cooking, 9:Drinks/Snacks/Seasonings, 10:Fruits/Vegetables/Grains,
11:House/Furniture, 12:Kitchen/Tools, 13:Clothing/Beauty, 14:School/Education, 15:Math/Geometry,
16:Natural Sciences, 17:IT/Media, 18:Buildings/Public Places, 19:Geography/Countries, 20:Transport/Travel,
21:Mammals/Wild Animals, 22:Birds/Fish/Insects, 23:Plants/Flowers/Farming, 24:Nature/Weather/Space,
25:Physical Movement Verbs, 26:Manual/Work Verbs, 27:Thinking/Communication Verbs, 28:Daily/Social Verbs,
29:Sports/Arts/Music, 30:Emotions/Psychology, 31:Personality/Ethics, 32:States/Shapes/Colors,
33:Time/Calendar/Seasons, 34:Society/Politics/Law, 35:Economy/History/Religion/Culture"""

RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kh": {"type": "string"},
                    "en": {"type": "string"},
                    "ko": {"type": "string"},
                    "cat_35": {"type": "integer"},
                    "desc_kh": {"type": "string"},
                    "desc_en": {"type": "string"},
                },
                "required": ["kh", "en", "ko", "cat_35", "desc_kh", "desc_en"],
            },
        }
    },
    "required": ["items"],
}

def make_prompt(batch):
    lines = []
    for idx, it in enumerate(batch, 1):
        lines.append(f'{idx}. kh="{it["kh"]}" | en="{it["en"]}" | ko="{it["ko"]}" | img="{it["img"]}"')
    items_txt = "\n".join(lines)
    return f"""Analyze each Khmer Sign Language illustration image below using read_file (call read_file on all images in parallel).
For EVERY item, return:
- kh: exact Khmer word given
- en: accurate concise English meaning (keep given if good, or translate if empty/wrong)
- ko: accurate concise Korean meaning (keep given if good, or translate if empty/wrong)
- cat_35: integer 1..35 from these categories:
{CAT_LIST_STR}
- desc_kh: 2.5 to 3 lines (~120-180 Khmer characters) of clear, natural Khmer prose describing the exact handshape, hand position, arrows, and movement sequence shown in the image so a Cambodian learner can perform the sign.
- desc_en: 2.5 to 3 lines (~150-220 English characters) of clear, natural English prose describing the exact same sign movement shown in the image.

Items to inspect:
{items_txt}

Call read_file on all {len(batch)} image paths, then call finish with the JSON object matching the schema."""

async def run_one_batch(batch_idx, batch):
    try:
        res = await agent(
            make_prompt(batch),
            schema=RESULT_SCHEMA,
            role=f"Analyze T{target_tier} batch {batch_idx} ({len(batch)} imgs)",
            model="flash",
        )
        return batch, res.get("items", []), None
    except Exception as e:
        return batch, [], str(e)

batches = [pending[i:i+batch_size] for i in range(0, len(pending), batch_size)]
total_saved = 0
total_errors = 0
quota_hit = False
quota_msg = ""

phase(f"Tier {target_tier} Visual Analysis ({len(batches)} batches)")
for w_start in range(0, len(batches), wave_size):
    wave = batches[w_start:w_start+wave_size]
    wave_num = (w_start // wave_size) + 1
    results = await parallel(
        list(enumerate(wave, start=w_start+1)),
        lambda pair: run_one_batch(pair[0], pair[1])
    )
    wave_saved = 0
    wave_quota_errors = 0
    for batch, out_items, err in results:
        if err:
            total_errors += 1
            if "ResourceExhausted" in err or "429" in err or "quota" in err.lower():
                wave_quota_errors += 1
                quota_msg = err[-220:]
            log(f"  Batch error: {err[:180]}")
            continue
        batch_map = {it["kh"]: it for it in batch}
        for o in out_items:
            kh = o["kh"]
            src = batch_map.get(kh)
            if not src:
                continue
            c35 = int(o.get("cat_35", 28))
            if c35 < 1 or c35 > 35:
                c35 = 28
            db[kh] = {
                "kh": kh,
                "en": o.get("en") or src.get("en", ""),
                "ko": o.get("ko") or src.get("ko", ""),
                "img": src["img"],
                "yt": src.get("yt", ""),
                "cat_35": c35,
                "desc_kh": o["desc_kh"].strip(),
                "desc_en": o["desc_en"].strip(),
            }
            wave_saved += 1
            total_saved += 1
    # Atomic checkpoint save after every wave!
    tmp_path = DB_PATH.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    tmp_path.replace(DB_PATH)
    log(f"Wave {wave_num}: +{wave_saved} saved (session total={total_saved}, DB total={len(db)}, batch_errors={total_errors})")
    if wave_quota_errors >= 2:
        quota_hit = True
        log(f"QUOTA_STOP: {quota_msg}")
        break

log(f"DONE Tier {target_tier}: saved={total_saved}, db_total={len(db)}, errors={total_errors}, quota_hit={quota_hit}")
