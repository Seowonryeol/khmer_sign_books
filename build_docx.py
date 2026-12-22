"""
build_docx.py
Generates editable Microsoft Word (.docx) books matching the exact structure,
Khmer-first hierarchy, 2-column card layout, 10-page TOC/Chapter blocks,
KOICA footer logo, continuous page numbers, and YouTube QR codes of build_book.py.

Large volumes (> ~420 pages) are automatically split at clean chapter boundaries
into comfortable ~350-400 page parts so Microsoft Word opens and edits smoothly.
"""
import argparse
import hashlib
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageChops

import docx
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Mm, Pt, RGBColor

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(r"D:\khmer_sign_books")
sys.path.insert(0, str(BASE_DIR))

from build_book import (
    VOL_CONFIGS,
    LOGO_PATH,
    QR_CACHE_DIR,
    IMG_CACHE_DIR,
    load_and_group_chapters,
    to_kh_num,
    get_cached_img_uri,
    get_qr_file_uri,
)

DOCX_OUT_DIR = BASE_DIR / "output_docx"
DOCX_OUT_DIR.mkdir(parents=True, exist_ok=True)
TRIMMED_LOGO_PATH = BASE_DIR / "tmp_build" / "koica_logo_trimmed.png"
TRIMMED_LOGO_PATH.parent.mkdir(parents=True, exist_ok=True)

NAVY = RGBColor(0x0F, 0x17, 0x2A)
BLUE = RGBColor(0x1E, 0x3A, 0x5F)
LINK_BLUE = RGBColor(0x1D, 0x4E, 0xD8)
SLATE = RGBColor(0x47, 0x55, 0x69)
DARK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x64, 0x74, 0x8B)
RED = RGBColor(0xB9, 0x1C, 0x1C)
AMBER_DARK = RGBColor(0x92, 0x40, 0x0E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CREAM = RGBColor(0xFE, 0xF3, 0xC7)
LIGHT_SLATE = RGBColor(0xCB, 0xD5, 0xE1)
GREEN = RGBColor(0x05, 0x96, 0x69)


def ensure_trimmed_logo() -> Path:
    if not TRIMMED_LOGO_PATH.exists():
        with Image.open(LOGO_PATH) as im:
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
            im.save(TRIMMED_LOGO_PATH, format="PNG", optimize=True)
    return TRIMMED_LOGO_PATH


def get_cached_img_path(img_path: str) -> Path:
    get_cached_img_uri(img_path)  # ensures cache exists
    h = hashlib.md5(img_path.encode("utf-8")).hexdigest()[:16]
    return IMG_CACHE_DIR / f"{h}.jpg"


def get_cached_qr_path(url: str) -> Path:
    get_qr_file_uri(url)  # ensures QR cache exists
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:16]
    return QR_CACHE_DIR / f"{h}.png"


def set_run_font(run, font_name="Noto Sans Khmer", size_pt=9.0, bold=False, color=DARK, east_asia="Malgun Gothic"):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), "Noto Sans Khmer")
    rFonts.set(qn("w:eastAsia"), east_asia)


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top_mm=1.5, bottom_mm=1.5, left_mm=2.5, right_mm=2.5):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top_mm), ("bottom", bottom_mm), ("left", left_mm), ("right", right_mm)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(int(val * 56.6929)))  # 1mm = 56.6929 dxa
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_borders(cell, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side, spec in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        if spec is None:
            continue
        b = OxmlElement(f"w:{side}")
        val, sz, color = spec
        b.set(qn("w:val"), val)
        if val != "none":
            b.set(qn("w:sz"), str(sz))  # eighths of a point
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), color)
        tcBorders.append(b)
    tcPr.append(tcBorders)


def set_table_borders(table, val="single", sz=4, color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_no_borders(table):
    set_table_borders(table, val="none", sz=0, color="auto")


def set_table_fixed_layout(table, total_width_mm: float):
    tblPr = table._tbl.tblPr
    tblLayout = parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>')
    tblPr.append(tblLayout)
    tblW = parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(total_width_mm * 56.6929)}" w:type="dxa"/>')
    tblPr.append(tblW)


def set_cell_width_mm(cell, width_mm: float):
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn("w:tcW"))
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.append(tcW)
    tcW.set(qn("w:w"), str(int(width_mm * 56.6929)))
    tcW.set(qn("w:type"), "dxa")


def set_row_height_mm(row, height_mm: float, rule="exact"):
    trPr = row._tr.get_or_add_trPr()
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(int(height_mm * 56.6929)))
    trHeight.set(qn("w:hRule"), rule)
    trPr.append(trHeight)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def set_paragraph_bottom_border(p, color="0F172A", sz=10):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="2" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def set_run_shading(run, fill_hex: str):
    rPr = run._r.get_or_add_rPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    rPr.append(shd)


def add_hyperlink(paragraph, url: str, text: str, size_pt=7.8):
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Noto Sans Khmer")
    rFonts.set(qn("w:hAnsi"), "Noto Sans Khmer")
    rFonts.set(qn("w:cs"), "Noto Sans Khmer")
    rPr.append(rFonts)
    c = OxmlElement("w:color")
    c.set(qn("w:val"), "1D4ED8")
    rPr.append(c)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)
    b = OxmlElement("w:b")
    rPr.append(b)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size_pt * 2)))
    rPr.append(sz)
    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def add_page_number_field(paragraph):
    run = paragraph.add_run()
    set_run_font(run, size_pt=9.0, bold=True, color=SLATE)
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def set_section_start_page(section, start_page: int):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:start"), str(start_page))


def configure_doc_base(wpp: int, is_first_part: bool, start_page: int, logo_path: Path):
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Noto Sans Khmer"
    normal.font.size = Pt(9)
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), "Noto Sans Khmer")
    rFonts.set(qn("w:hAnsi"), "Noto Sans Khmer")
    rFonts.set(qn("w:cs"), "Noto Sans Khmer")
    rFonts.set(qn("w:eastAsia"), "Malgun Gothic")

    sec = doc.sections[0]
    sec.page_width = Mm(210)
    sec.page_height = Mm(297)
    if wpp == 3:
        sec.top_margin = Mm(10)
        sec.bottom_margin = Mm(14)
        sec.left_margin = Mm(12)
        sec.right_margin = Mm(12)
        usable_w = 186.0
    else:
        sec.top_margin = Mm(9)
        sec.bottom_margin = Mm(13.5)
        sec.left_margin = Mm(11)
        sec.right_margin = Mm(11)
        usable_w = 188.0

    sec.footer_distance = Mm(4.5)
    sec.header_distance = Mm(4.0)
    sec.different_first_page_header_footer = is_first_part
    set_section_start_page(sec, start_page)

    # Configure standard footer (p2+ on Part 1, all pages on Part 2+)
    footer = sec.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.space_after = Pt(0)

    ftbl = footer.add_table(rows=1, cols=3, width=Mm(usable_w))
    ftbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_no_borders(ftbl)
    set_table_fixed_layout(ftbl, usable_w)
    c_w = usable_w / 3.0
    for idx, cell in enumerate(ftbl.rows[0].cells):
        set_cell_width_mm(cell, c_w)
        set_cell_margins(cell, 0, 0, 0, 0)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # Center cell: KOICA logo
    p_mid = ftbl.rows[0].cells[1].paragraphs[0]
    p_mid.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_mid.paragraph_format.space_before = Pt(0)
    p_mid.paragraph_format.space_after = Pt(0)
    p_mid.add_run().add_picture(str(logo_path), height=Mm(7.2))

    # Right cell: continuous page number
    p_rt = ftbl.rows[0].cells[2].paragraphs[0]
    p_rt.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_rt.paragraph_format.space_before = Pt(0)
    p_rt.paragraph_format.space_after = Pt(0)
    add_page_number_field(p_rt)

    # Remove empty default paragraph above footer table if possible
    if len(footer.paragraphs) > 0 and footer.paragraphs[0].text == "":
        p_el = footer.paragraphs[0]._element
        p_el.getparent().remove(p_el)

    return doc, usable_w


def add_cover_page(doc: Document, vcfg: dict, total_words: int, num_chapters: int, today_str: str, usable_w: float, part_label: str = ""):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed_layout(tbl, usable_w)
    set_table_no_borders(tbl)
    row = tbl.rows[0]
    set_row_height_mm(row, 268.0, rule="exact")
    set_row_cant_split(row)
    cell = row.cells[0]
    set_cell_width_mm(cell, usable_w)
    set_cell_shading(cell, "0F172A")
    set_cell_margins(cell, top_mm=18, bottom_mm=18, left_mm=16, right_mm=16)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p_top = cell.paragraphs[0]
    p_top.paragraph_format.space_after = Pt(24)
    r_top = p_top.add_run("សៀវភៅភាសាសញ្ញាខ្មែរ · KHMER SIGN LANGUAGE EDITION   |   KOICA · KSD ARCHIVE")
    set_run_font(r_top, size_pt=9.0, bold=False, color=LIGHT_SLATE)
    set_paragraph_bottom_border(p_top, color="334155", sz=6)

    p_badge = cell.add_paragraph()
    p_badge.paragraph_format.space_before = Pt(16)
    p_badge.paragraph_format.space_after = Pt(14)
    badge_txt = f"  {vcfg['badge']}  "
    if part_label:
        badge_txt = f"  {vcfg['badge']} · {part_label}  "
    rb = p_badge.add_run(badge_txt)
    set_run_font(rb, size_pt=9.5, bold=True, color=NAVY)
    set_run_shading(rb, "F59E0B")

    p_kh = cell.add_paragraph()
    p_kh.paragraph_format.space_after = Pt(8)
    r_kh = p_kh.add_run(vcfg["title_kh"])
    set_run_font(r_kh, size_pt=28.0, bold=True, color=CREAM)

    p_en = cell.add_paragraph()
    p_en.paragraph_format.space_after = Pt(5)
    r_en = p_en.add_run(vcfg["title_en"])
    set_run_font(r_en, size_pt=15.0, bold=True, color=WHITE)

    p_ko = cell.add_paragraph()
    p_ko.paragraph_format.space_after = Pt(22)
    r_ko = p_ko.add_run(vcfg["title_ko"])
    set_run_font(r_ko, size_pt=12.5, bold=False, color=LIGHT_SLATE)

    # Description box with amber left border
    desc_tbl = cell.add_table(rows=1, cols=1)
    set_table_no_borders(desc_tbl)
    set_table_fixed_layout(desc_tbl, usable_w - 34)
    dc = desc_tbl.rows[0].cells[0]
    set_cell_width_mm(dc, usable_w - 34)
    set_cell_shading(dc, "172554")
    set_cell_borders(dc, left=("single", 18, "F59E0B"))
    set_cell_margins(dc, top_mm=4, bottom_mm=4, left_mm=5, right_mm=4)
    dp1 = dc.paragraphs[0]
    dp1.paragraph_format.space_after = Pt(5)
    dr1 = dp1.add_run(vcfg["desc_kh"])
    set_run_font(dr1, size_pt=10.0, color=WHITE)
    dp2 = dc.add_paragraph()
    dp2.paragraph_format.space_after = Pt(0)
    dr2 = dp2.add_run(vcfg["desc_sub"])
    set_run_font(dr2, size_pt=8.8, color=LIGHT_SLATE)

    p_foot = cell.add_paragraph()
    p_foot.paragraph_format.space_before = Pt(48)
    p_foot.paragraph_format.space_after = Pt(0)
    rf = p_foot.add_run(
        f"ពាក្យសរុប៖ {to_kh_num(total_words)} ពាក្យ ({to_kh_num(num_chapters)} ជំពូក) · "
        f"Total: {total_words:,} words ({num_chapters} chapters)     |     កាលបរិច្ឆេទ៖ {today_str}"
    )
    set_run_font(rf, size_pt=9.0, color=LIGHT_SLATE)

    doc.add_page_break()


def format_word_toc_text(w: dict) -> str:
    return f"{w['kh']} - ({w['en']}, {w['ko']})"


def estimate_toc_and_layout(chapters: list, wpp: int):
    """Estimate exact-style page ranges for TOC and Chapter dividers in Word."""
    # Estimate TOC pages (~180 words per TOC page + 1 cover page)
    total_words = sum(len(ch["words"]) for ch in chapters)
    est_toc_pages = max(1, math.ceil((total_words + 60) / 170))
    front_pages = 1 + est_toc_pages

    cur_page = front_pages + 1
    ch_meta = []
    words_per_block = wpp * 10
    for ch in chapters:
        div_pages = 1 if len(ch["words"]) <= 130 else 2
        divider_page = cur_page
        first_word_page = divider_page + div_pages
        num_word_pages = math.ceil(len(ch["words"]) / wpp)
        last_word_page = first_word_page + num_word_pages - 1

        blocks = []
        for i in range(0, len(ch["words"]), words_per_block):
            chunk = ch["words"][i : i + words_per_block]
            blk_start = first_word_page + (i // wpp)
            blk_end = first_word_page + ((i + len(chunk) - 1) // wpp)
            page_label = f"{blk_start}p" if blk_start == blk_end else f"{blk_start}p~{blk_end}p"
            blocks.append({
                "page_label": page_label,
                "words_text": ", ".join(format_word_toc_text(w) for w in chunk),
            })

        ch_meta.append({
            "ch": ch,
            "divider_page": divider_page,
            "div_pages": div_pages,
            "first_word_page": first_word_page,
            "last_word_page": last_word_page,
            "num_word_pages": num_word_pages,
            "total_ch_pages": div_pages + num_word_pages,
            "blocks": blocks,
        })
        cur_page = last_word_page + 1

    return ch_meta, front_pages, cur_page


def add_global_toc(doc: Document, ch_meta: list, usable_w: float, part_info_note: str = ""):
    pk = doc.add_paragraph()
    pk.paragraph_format.space_after = Pt(1)
    rk = pk.add_run("មាតិកា · TABLE OF CONTENTS")
    set_run_font(rk, size_pt=8.5, bold=True, color=AMBER_DARK)

    pt = doc.add_paragraph()
    pt.paragraph_format.space_after = Pt(6)
    rt = pt.add_run("មាតិកា · Contents · 목차")
    set_run_font(rt, size_pt=16.5, bold=True, color=NAVY)
    set_paragraph_bottom_border(pt, color="0F172A", sz=12)

    if part_info_note:
        pn = doc.add_paragraph()
        pn.paragraph_format.space_after = Pt(5)
        rn = pn.add_run(part_info_note)
        set_run_font(rn, size_pt=8.2, bold=True, color=BLUE)

    # Guide box
    gtbl = doc.add_table(rows=1, cols=1)
    set_table_fixed_layout(gtbl, usable_w)
    set_table_borders(gtbl, val="single", sz=4, color="E2E8F0")
    gc = gtbl.rows[0].cells[0]
    set_cell_width_mm(gc, usable_w)
    set_cell_shading(gc, "F8FAFC")
    set_cell_margins(gc, top_mm=2.5, bottom_mm=2.5, left_mm=4, right_mm=4)
    gp0 = gc.paragraphs[0]
    gp0.paragraph_format.space_after = Pt(3)
    gr0 = gp0.add_run("📖 របៀបប្រើប្រាស់សៀវភៅនេះ · How to Use This Book · 책 구성 안내")
    set_run_font(gr0, size_pt=9.2, bold=True, color=NAVY)
    guides = [
        ("• ការស្វែងរកពាក្យរហ័ស៖ ", "បញ្ជីពាក្យត្រូវបានរៀបចំតាមក្រុមរៀងរាល់ ១០ ទំព័រ នៅក្នុងមាតិកា និងទំព័រដើមនៃជំពូកនីមួយៗ (10-page block TOC)."),
        ("• ផ្នែកខាងឆ្វេង (1/3) និងខាងស្តាំ (2/3)៖ ", "រូបភាពភាសាសញ្ញាផ្លូវការនៅខាងឆ្វេង និងការពន្យល់កាយវិការជាភាសាខ្មែរ និងអង់គ្លេសនៅខាងស្តាំ."),
        ("• វីដេអូ YouTube និងកូដ QR៖ ", "ស្កេនកូដ QR ដោយកាមេរ៉ាទូរស័ព្ទដើម្បីទស្សនាវីដេអូបង្ហាញកាយវិការភ្លាមៗ."),
    ]
    for lead, body in guides:
        gp = gc.add_paragraph()
        gp.paragraph_format.space_after = Pt(1.5)
        r1 = gp.add_run(lead)
        set_run_font(r1, size_pt=7.8, bold=True, color=NAVY)
        r2 = gp.add_run(body)
        set_run_font(r2, size_pt=7.8, color=DARK)

    # Chapters list
    for cm in ch_meta:
        ch = cm["ch"]
        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(4)
        sp.paragraph_format.space_after = Pt(0)

        ctbl = doc.add_table(rows=1 + len(cm["blocks"]), cols=2)
        set_table_fixed_layout(ctbl, usable_w)
        set_table_borders(ctbl, val="single", sz=4, color="E2E8F0")

        # Header merged row
        hcell = ctbl.rows[0].cells[0].merge(ctbl.rows[0].cells[1])
        set_cell_width_mm(hcell, usable_w)
        set_cell_shading(hcell, "F8FAFC")
        set_cell_margins(hcell, top_mm=1.8, bottom_mm=1.8, left_mm=3, right_mm=3)
        set_row_cant_split(ctbl.rows[0])
        hp = hcell.paragraphs[0]
        hp.paragraph_format.space_after = Pt(0)
        hp.paragraph_format.keep_with_next = True
        r_b = hp.add_run(f" ជំពូក {ch['num']:02d} ")
        set_run_font(r_b, size_pt=8.0, bold=True, color=WHITE)
        set_run_shading(r_b, "0F172A")
        r_sp = hp.add_run("  ")
        set_run_font(r_sp, size_pt=8.0)
        r_kh = hp.add_run(ch["title_kh"])
        set_run_font(r_kh, size_pt=9.8, bold=True, color=NAVY)
        r_sub = hp.add_run(f"  ({ch['title_en']} · {ch['title_ko']})  —  {len(ch['words'])} ពាក្យ · {cm['divider_page']}p")
        set_run_font(r_sub, size_pt=7.8, color=SLATE)

        for idx, b in enumerate(cm["blocks"], start=1):
            row = ctbl.rows[idx]
            set_row_cant_split(row)
            c0, c1 = row.cells[0], row.cells[1]
            set_cell_width_mm(c0, 26.0)
            set_cell_width_mm(c1, usable_w - 26.0)
            set_cell_shading(c0, "FFFBEB")
            set_cell_margins(c0, top_mm=1.2, bottom_mm=1.2, left_mm=2, right_mm=2)
            set_cell_margins(c1, top_mm=1.2, bottom_mm=1.2, left_mm=2.5, right_mm=2.5)
            p0 = c0.paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_after = Pt(0)
            r0 = p0.add_run(b["page_label"])
            set_run_font(r0, size_pt=7.2, bold=True, color=AMBER_DARK)

            p1 = c1.paragraphs[0]
            p1.paragraph_format.space_after = Pt(0)
            r1 = p1.add_run(b["words_text"])
            set_run_font(r1, size_pt=7.2, color=DARK)

    doc.add_page_break()


def add_chapter_divider(doc: Document, cm: dict, usable_w: float):
    ch = cm["ch"]
    # Top accent box
    htbl = doc.add_table(rows=1, cols=1)
    set_table_fixed_layout(htbl, usable_w)
    set_table_no_borders(htbl)
    hc = htbl.rows[0].cells[0]
    set_cell_width_mm(hc, usable_w)
    set_cell_shading(hc, "F8FAFC")
    set_cell_borders(hc, left=("single", 36, "0F172A"))
    set_cell_margins(hc, top_mm=5, bottom_mm=5, left_mm=7, right_mm=5)

    p_pill = hc.paragraphs[0]
    p_pill.paragraph_format.space_after = Pt(5)
    rp = p_pill.add_run(f"  ជំពូកទី {ch['num']:02d} · CHAPTER {ch['num']:02d}  ")
    set_run_font(rp, size_pt=9.0, bold=True, color=NAVY)
    set_run_shading(rp, "F59E0B")

    p_t = hc.add_paragraph()
    p_t.paragraph_format.space_after = Pt(3)
    rt = p_t.add_run(ch["title_kh"])
    set_run_font(rt, size_pt=20.0, bold=True, color=NAVY)

    p_sub = hc.add_paragraph()
    p_sub.paragraph_format.space_after = Pt(4)
    rs = p_sub.add_run(f"{ch['title_en']}  |  {ch['title_ko']}")
    set_run_font(rs, size_pt=11.5, bold=True, color=SLATE)

    p_d = hc.add_paragraph()
    p_d.paragraph_format.space_after = Pt(6)
    rd = p_d.add_run(ch["desc_kh"])
    set_run_font(rd, size_pt=9.2, color=DARK)

    p_c = hc.add_paragraph()
    p_c.paragraph_format.space_after = Pt(0)
    rc = p_c.add_run(f"  ចំនួនពាក្យ៖ {to_kh_num(len(ch['words']))} ពាក្យ ({len(ch['words']):,} words) · {cm['first_word_page']}p ~ {cm['last_word_page']}p  ")
    set_run_font(rc, size_pt=8.5, bold=True, color=NAVY)
    set_run_shading(rc, "E2E8F0")

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(6)
    sp.paragraph_format.space_after = Pt(0)

    # Chapter word list table (10-page blocks)
    btbl = doc.add_table(rows=1 + len(cm["blocks"]), cols=2)
    set_table_fixed_layout(btbl, usable_w)
    set_table_borders(btbl, val="single", sz=4, color="CBD5E1")

    th = btbl.rows[0].cells[0].merge(btbl.rows[0].cells[1])
    set_cell_width_mm(th, usable_w)
    set_cell_shading(th, "0F172A")
    set_cell_margins(th, top_mm=2, bottom_mm=2, left_mm=3.5, right_mm=3.5)
    set_row_header(btbl.rows[0])
    tp = th.paragraphs[0]
    tp.paragraph_format.space_after = Pt(0)
    tr = tp.add_run("📑 បញ្ជីពាក្យក្នុងជំពូកនេះ (រៀងរាល់ ១០ ទំព័រ) · Chapter Word List · 챕터 수록 단어 목차")
    set_run_font(tr, size_pt=8.2, bold=True, color=WHITE)

    for idx, b in enumerate(cm["blocks"], start=1):
        row = btbl.rows[idx]
        set_row_cant_split(row)
        c0, c1 = row.cells[0], row.cells[1]
        set_cell_width_mm(c0, 27.0)
        set_cell_width_mm(c1, usable_w - 27.0)
        set_cell_shading(c0, "FFFBEB")
        set_cell_margins(c0, top_mm=1.6, bottom_mm=1.6, left_mm=2, right_mm=2)
        set_cell_margins(c1, top_mm=1.6, bottom_mm=1.6, left_mm=3, right_mm=3)

        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(b["page_label"])
        set_run_font(r0, size_pt=7.4, bold=True, color=AMBER_DARK)

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(b["words_text"])
        set_run_font(r1, size_pt=7.3, color=DARK)

    doc.add_page_break()


def fit_picture_dims_mm(img_path: Path, max_w_mm: float, max_h_mm: float):
    with Image.open(img_path) as im:
        w, h = im.size
    if w <= 0 or h <= 0:
        return max_w_mm, None
    ratio = min(max_w_mm / w, max_h_mm / h)
    return w * ratio, h * ratio


def add_chapter_cards(doc: Document, cm: dict, wpp: int, usable_w: float, is_last_section_in_doc: bool):
    ch = cm["ch"]
    words = ch["words"]

    if wpp == 3:
        card_h = 83.0
        gap_pt = 6.0
        img_max_h = 74.0
        kh_fs, en_fs, ko_fs, no_fs = 12.0, 8.8, 8.5, 7.5
        dkh_fs, den_fs, pill_fs = 7.6, 7.4, 6.5
        qr_mm = 23.0
        yt_fs, url_fs, hint_fs = 7.0, 7.5, 6.2
    else:
        card_h = 62.5
        gap_pt = 4.0
        img_max_h = 54.0
        kh_fs, en_fs, ko_fs, no_fs = 10.5, 8.0, 7.8, 7.0
        dkh_fs, den_fs, pill_fs = 6.7, 6.5, 5.8
        qr_mm = 19.0
        yt_fs, url_fs, hint_fs = 6.3, 6.9, 5.6

    left_w = usable_w / 3.0
    right_w = usable_w - left_w
    img_max_w = left_w - 6.0

    total_pages_in_ch = math.ceil(len(words) / wpp)
    for pg_i in range(total_pages_in_ch):
        chunk = words[pg_i * wpp : (pg_i + 1) * wpp]
        for c_idx, w in enumerate(chunk):
            tbl = doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_fixed_layout(tbl, usable_w)
            set_table_borders(tbl, val="single", sz=6, color="CBD5E1")
            row = tbl.rows[0]
            set_row_height_mm(row, card_h, rule="exact")
            set_row_cant_split(row)

            c_left, c_right = row.cells[0], row.cells[1]
            set_cell_width_mm(c_left, left_w)
            set_cell_width_mm(c_right, right_w)
            set_cell_shading(c_left, "F8FAFC")
            set_cell_margins(c_left, top_mm=1.8, bottom_mm=1.8, left_mm=2.0, right_mm=2.0)
            set_cell_margins(c_right, top_mm=2.0, bottom_mm=1.8, left_mm=3.2, right_mm=3.2)
            c_left.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            c_right.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            # Left: Sign image
            img_file = get_cached_img_path(w["img"])
            pw_mm, ph_mm = fit_picture_dims_mm(img_file, img_max_w, img_max_h)
            pl = c_left.paragraphs[0]
            pl.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pl.paragraph_format.space_before = Pt(0)
            pl.paragraph_format.space_after = Pt(0)
            pl.add_run().add_picture(str(img_file), width=Mm(pw_mm))

            # Right: Header line
            ph = c_right.paragraphs[0]
            ph.paragraph_format.space_before = Pt(0)
            ph.paragraph_format.space_after = Pt(3 if wpp == 3 else 2)
            set_paragraph_bottom_border(ph, color="0F172A", sz=8)

            r_no = ph.add_run(f" #{w['no']:04d} ")
            set_run_font(r_no, size_pt=no_fs, bold=True, color=WHITE)
            set_run_shading(r_no, "0F172A")

            r_kh = ph.add_run(f"  {w['kh']} ")
            set_run_font(r_kh, size_pt=kh_fs, bold=True, color=NAVY)

            r_sep = ph.add_run("| ")
            set_run_font(r_sep, size_pt=en_fs, color=LIGHT_SLATE)

            r_en = ph.add_run(f"{w['en']} ")
            set_run_font(r_en, size_pt=en_fs, bold=True, color=BLUE)

            r_dot = ph.add_run("· ")
            set_run_font(r_dot, size_pt=ko_fs, color=MUTED)

            r_ko = ph.add_run(w["ko"])
            set_run_font(r_ko, size_pt=ko_fs, bold=False, color=SLATE)

            # Right: Khmer prose
            p_dk = c_right.add_paragraph()
            p_dk.paragraph_format.space_before = Pt(1)
            p_dk.paragraph_format.space_after = Pt(2.5 if wpp == 3 else 1.5)
            p_dk.paragraph_format.line_spacing = 1.22 if wpp == 3 else 1.12
            rtk = p_dk.add_run(" ខ្មែរ ")
            set_run_font(rtk, size_pt=pill_fs, bold=True, color=AMBER_DARK)
            set_run_shading(rtk, "FEF3C7")
            rdk = p_dk.add_run(" " + w["desc_kh"])
            set_run_font(rdk, size_pt=dkh_fs, color=DARK)

            # Right: English prose
            p_de = c_right.add_paragraph()
            p_de.paragraph_format.space_before = Pt(0)
            p_de.paragraph_format.space_after = Pt(3 if wpp == 3 else 1.5)
            p_de.paragraph_format.line_spacing = 1.15 if wpp == 3 else 1.08
            rte = p_de.add_run(" EN ")
            set_run_font(rte, size_pt=pill_fs, bold=True, color=BLUE)
            set_run_shading(rte, "E0F2FE")
            rde = p_de.add_run(" " + w["desc_en"])
            set_run_font(rde, size_pt=den_fs, color=SLATE)

            # Right: YouTube + QR nested box
            if w.get("yt"):
                inner_w = right_w - 6.8
                qr_col_w = qr_mm + 2.5
                info_col_w = inner_w - qr_col_w
                yt_tbl = c_right.add_table(rows=1, cols=2)
                set_table_fixed_layout(yt_tbl, inner_w)
                set_table_borders(yt_tbl, val="single", sz=4, color="CBD5E1")
                yrow = yt_tbl.rows[0]
                set_row_cant_split(yrow)
                yc0, yc1 = yrow.cells[0], yrow.cells[1]
                set_cell_width_mm(yc0, info_col_w)
                set_cell_width_mm(yc1, qr_col_w)
                set_cell_shading(yc0, "F8FAFC")
                set_cell_shading(yc1, "FFFFFF")
                set_cell_borders(yc0, left=("single", 18, "DC2626"))
                set_cell_margins(yc0, top_mm=1.0, bottom_mm=1.0, left_mm=2.0, right_mm=1.5)
                set_cell_margins(yc1, top_mm=0.8, bottom_mm=0.8, left_mm=0.8, right_mm=0.8)
                yc0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                yc1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

                yp0 = yc0.paragraphs[0]
                yp0.paragraph_format.space_after = Pt(1)
                yr0 = yp0.add_run("▶ វីដេអូភាសាសញ្ញា YouTube · Sign Video · 수화 영상")
                set_run_font(yr0, size_pt=yt_fs, bold=True, color=RED)

                yp1 = yc0.add_paragraph()
                yp1.paragraph_format.space_after = Pt(1)
                add_hyperlink(yp1, w["yt"], w["yt"], size_pt=url_fs)

                yp2 = yc0.add_paragraph()
                yp2.paragraph_format.space_after = Pt(0)
                yr2 = yp2.add_run("ស្កេនកូដ QR ដោយទូរស័ព្ទដើម្បីទស្សនាវីដេអូ · Scan QR to watch")
                set_run_font(yr2, size_pt=hint_fs, color=MUTED)

                qr_file = get_cached_qr_path(w["yt"])
                yqp = yc1.paragraphs[0]
                yqp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                yqp.paragraph_format.space_before = Pt(0)
                yqp.paragraph_format.space_after = Pt(0)
                yqp.add_run().add_picture(str(qr_file), width=Mm(qr_mm))

            # Spacer between cards on the same page
            if c_idx < len(chunk) - 1:
                sp = doc.add_paragraph()
                sp.paragraph_format.space_before = Pt(0)
                sp.paragraph_format.space_after = Pt(gap_pt)
                sp.paragraph_format.line_spacing = Pt(1)

        # Page break after every card page except the very last page of the whole doc
        is_very_last_page = (pg_i == total_pages_in_ch - 1) and is_last_section_in_doc
        if not is_very_last_page:
            doc.add_page_break()


def add_index_section(doc: Document, ch_meta_all: list, wpp: int, total_words: int, usable_w: float):
    pk = doc.add_paragraph()
    pk.paragraph_format.space_after = Pt(1)
    rk = pk.add_run("លិបិក្រម · INDEX")
    set_run_font(rk, size_pt=8.5, bold=True, color=AMBER_DARK)

    pt = doc.add_paragraph()
    pt.paragraph_format.space_after = Pt(6)
    rt = pt.add_run(f"លិបិក្រម · Index · 색인 ({to_kh_num(total_words)} ពាក្យ · {total_words:,} words)")
    set_run_font(rt, size_pt=15.5, bold=True, color=NAVY)
    set_paragraph_bottom_border(pt, color="0F172A", sz=12)

    col_w = [15.0, 34.0, 31.0, 24.0, 52.0, 15.0, usable_w - 171.0]
    headers = ["ល.រ", "ភាសាខ្មែរ", "English", "한국어", "ជំពូក (Chapter)", "ទំព័រ", "វីដេអូ"]

    # Build index table in chunks of 400 rows to keep Word fast
    all_rows = []
    for cm in ch_meta_all:
        ch = cm["ch"]
        for idx_in_ch, w in enumerate(ch["words"]):
            wp = cm["first_word_page"] + (idx_in_ch // wpp)
            all_rows.append((
                f"#{w['no']:04d}",
                w["kh"],
                w["en"],
                w["ko"],
                f"ជំពូក {ch['num']:02d} · {ch['title_kh']}",
                f"{wp}p",
                "✓" if w.get("yt") else "—",
            ))

    tbl = doc.add_table(rows=1 + len(all_rows), cols=7)
    set_table_fixed_layout(tbl, usable_w)
    set_table_borders(tbl, val="single", sz=4, color="E5E7EB")

    # Header row
    hrow = tbl.rows[0]
    set_row_header(hrow)
    set_row_cant_split(hrow)
    for i, title in enumerate(headers):
        c = hrow.cells[i]
        set_cell_width_mm(c, col_w[i])
        set_cell_shading(c, "0F172A")
        set_cell_margins(c, top_mm=1.4, bottom_mm=1.4, left_mm=1.5, right_mm=1.5)
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        if i in (5, 6):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        set_run_font(r, size_pt=7.4, bold=True, color=WHITE)

    for r_idx, row_vals in enumerate(all_rows, start=1):
        row = tbl.rows[r_idx]
        set_row_cant_split(row)
        is_even = (r_idx % 2 == 0)
        for i, val in enumerate(row_vals):
            c = row.cells[i]
            set_cell_width_mm(c, col_w[i])
            if is_even:
                set_cell_shading(c, "F8FAFC")
            set_cell_margins(c, top_mm=1.0, bottom_mm=1.0, left_mm=1.5, right_mm=1.5)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if i in (5, 6):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(val)
            if i == 0:
                set_run_font(r, size_pt=7.0, bold=True, color=NAVY)
            elif i == 1:
                set_run_font(r, size_pt=8.0, bold=True, color=DARK)
            elif i == 6:
                set_run_font(r, size_pt=7.5, bold=True, color=GREEN if val == "✓" else MUTED)
            else:
                set_run_font(r, size_pt=7.0, color=DARK)


def split_chapters_into_parts(ch_meta: list, front_pages: int, max_pages_per_part: int = 420):
    """Group chapters into comfortable parts (~350-420p each) without splitting inside a chapter."""
    total_est = front_pages + sum(cm["total_ch_pages"] for cm in ch_meta)
    if total_est <= max_pages_per_part + 40:
        return [ch_meta]

    parts = []
    cur_part = []
    cur_pages = front_pages  # Part 1 includes Cover + TOC
    for cm in ch_meta:
        ch_p = cm["total_ch_pages"]
        if cur_part and (cur_pages + ch_p > max_pages_per_part):
            parts.append(cur_part)
            cur_part = [cm]
            cur_pages = ch_p
        else:
            cur_part.append(cm)
            cur_pages += ch_p
    if cur_part:
        parts.append(cur_part)
    return parts


def build_volume_docx(vol: int, max_pages_per_part: int = 420):
    t0 = time.time()
    vcfg = VOL_CONFIGS[vol]
    wpp = vcfg["words_per_page"]
    today_str = datetime.now().strftime("%Y.%m.%d")
    logo_path = ensure_trimmed_logo()

    chapters = load_and_group_chapters(vol, allow_partial=False)
    total_words = sum(len(ch["words"]) for ch in chapters)
    ch_meta, front_pages, _ = estimate_toc_and_layout(chapters, wpp)
    parts = split_chapters_into_parts(ch_meta, front_pages, max_pages_per_part=max_pages_per_part)

    stem = Path(vcfg["filename"]).stem
    print(f"=== Building DOCX Vol {vol} ({stem}): {total_words:,} words, {len(chapters)} ch -> {len(parts)} part(s) ===", flush=True)

    outputs = []
    for p_idx, part_cms in enumerate(parts, start=1):
        is_first = (p_idx == 1)
        is_last = (p_idx == len(parts))
        start_pg = 1 if is_first else part_cms[0]["divider_page"]
        ch_first = part_cms[0]["ch"]["num"]
        ch_last = part_cms[-1]["ch"]["num"]

        doc, usable_w = configure_doc_base(wpp, is_first_part=is_first, start_page=start_pg, logo_path=logo_path)

        if is_first:
            part_label = f"Part 1/{len(parts)} (Ch {ch_first:02d}–{ch_last:02d})" if len(parts) > 1 else ""
            add_cover_page(doc, vcfg, total_words, len(chapters), today_str, usable_w, part_label=part_label)
            note = ""
            if len(parts) > 1:
                ranges = ", ".join(
                    f"Part {i+1}: Ch {p[0]['ch']['num']:02d}~{p[-1]['ch']['num']:02d}"
                    for i, p in enumerate(parts)
                )
                note = f"※ 대용량 편집 최적화를 위해 총 {len(parts)}개 파일로 분할되었습니다 ({ranges} + 마지막 파일에 전체 색인 수록)."
            add_global_toc(doc, ch_meta, usable_w, part_info_note=note)

        for idx_cm, cm in enumerate(part_cms):
            add_chapter_divider(doc, cm, usable_w)
            is_last_body = (idx_cm == len(part_cms) - 1) and (not is_last)
            add_chapter_cards(doc, cm, wpp, usable_w, is_last_section_in_doc=is_last_body)

        if is_last:
            add_index_section(doc, ch_meta, wpp, total_words, usable_w)

        if len(parts) == 1:
            out_path = DOCX_OUT_DIR / f"{stem}.docx"
        else:
            suffix = f"_Part{p_idx}_Ch{ch_first:02d}-{ch_last:02d}" + ("_Index" if is_last else "")
            out_path = DOCX_OUT_DIR / f"{stem}{suffix}.docx"

        doc.save(str(out_path))
        sz_mb = out_path.stat().st_size / (1024 * 1024)
        print(f"  Saved {out_path.name} ({sz_mb:.1f} MB, Ch {ch_first:02d}-{ch_last:02d}, start {start_pg}p)", flush=True)
        outputs.append((str(out_path), round(sz_mb, 2)))

    elapsed = time.time() - t0
    print(f"=== DONE DOCX Vol {vol}: {len(outputs)} file(s) in {elapsed:.1f}s ===", flush=True)
    return outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vols", type=int, nargs="+", required=True, choices=[1, 2, 3, 4, 5])
    parser.add_argument("--max-pages", type=int, default=420)
    args = parser.parse_args()
    for v in args.vols:
        build_volume_docx(v, max_pages_per_part=args.max_pages)


if __name__ == "__main__":
    main()
