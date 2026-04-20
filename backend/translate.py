"""Translate Thai construction-material names/categories/units to English
by applying a rule-based glossary. Produces an _en field per item while
keeping the original Thai text as _th."""
import json
import re
from pathlib import Path

# Order matters — longer phrases first
GLOSSARY = [
    # Categories
    ("งานขุดดิน", "Excavation Work"),
    ("งานเสาเข็ม", "Piling Work"),
    ("งานแบบหล่อคอนกรีต", "Formwork"),
    ("งานคอนกรีตโครงสร้าง", "Structural Concrete"),
    ("งานเหล็กเสริมคอนกรีต", "Rebar / Reinforcement"),
    ("งานเหล็กโครงสร้างรูปพรรณ", "Structural Steel"),
    ("งานพืนคอนกรีตสําเร็จรูปอัดแรง", "Precast Prestressed Concrete Slabs"),
    ("งานมุงหลังคา", "Roofing"),
    ("งานฝ้ าเพดาน และแผงบังแดด", "Ceiling & Sun Shades"),
    ("งานฝ้าเพดาน", "Ceiling"),
    ("งานพืน", "Flooring"),
    ("งานผนัง", "Walls"),
    ("งานบัวเชิงผนัง", "Baseboards"),
    ("งานฉาบปูน", "Plastering"),
    ("งานบันได - ระเบียงทางเดิน", "Stairs & Walkways"),
    ("งานบันได", "Stairs"),
    ("งานสุขภัณฑ์ ( เคลือบขาว )", "Sanitary Fixtures (White)"),
    ("งานสุขภัณฑ์", "Sanitary Fixtures"),
    ("งานทาสี", "Painting"),
    ("งานเดินท่อโสโครก ท่อนําทิง ( กรณีคิดเฉลียต่อจุด )", "Waste & Drain Piping"),
    ("งานเดินท่อนําดี ( กรณีคิดเฉลียต่อจุด )", "Potable Water Piping"),
    ("งานเดินระบบท่อแนวดิง ( เฉพาะระบบประปาและสุขาภิบาล )", "Vertical Plumbing System"),
    ("งานสุขาภิบาล ดับเพลิง และระบบความปลอดภัย", "Plumbing, Fire & Safety Systems"),
    ("งานดวงโคมไฟฟ้", "Electrical Light Fixtures"),
    ("งานก่อสร้างทั่วไป", "General Construction"),

    # Common compounds
    ("ปูนซีเมนต์ปอร์ตแลนด์", "Portland Cement"),
    ("ปูนซีเมนต์ผสม ก่อ ฉาบ", "Mortar Cement"),
    ("ปูนซีเมนต์ผสม", "Mixed Cement"),
    ("ปูนซีเมนต์", "Cement"),
    ("ปูน ก่อ ฉาบ", "Mortar"),
    ("ปูน", "Mortar"),
    ("คอนกรีตผสมเสร็จ", "Ready-mix Concrete"),
    ("คอนกรีตหยาบ", "Lean Concrete"),
    ("คอนกรีตโครงสร้าง", "Structural Concrete"),
    ("คอนกรีต", "Concrete"),
    ("เหล็กเส้นกลมผิวเรียบ", "Round Smooth Rebar"),
    ("เหล็กเส้นข้ออ้อย", "Deformed Rebar"),
    ("เหล็กเส้น", "Rebar"),
    ("เหล็กแท่งสีเหลียมตัน", "Solid Square Steel Bar"),
    ("เหล็กแท่ง", "Steel Bar"),
    ("เหล็กรูปพรรณ", "Structural Steel"),
    ("เหล็กโครง", "Structural Steel"),
    ("เหล็กฉาก", "Angle Steel"),
    ("เหล็กตัวซี", "C-Channel Steel"),
    ("เหล็กรางน้ำ", "Channel Steel"),
    ("เหล็กแผ่น", "Steel Plate"),
    ("เหล็กท่อกลม", "Round Steel Pipe"),
    ("เหล็กท่อเหลี่ยม", "Square Steel Pipe"),
    ("เหล็กกล่อง", "Steel Tubing"),
    ("เหล็กกลวงสีเหลียมจัตุรสั", "Square Hollow Steel"),
    ("เหล็กกลวงสีเหลียมผืนผ้า", "Rectangular Hollow Steel"),
    ("เหล็ก", "Steel"),
    ("อิฐมอญ", "Clay Brick"),
    ("อิฐบล็อก", "Concrete Block"),
    ("อิฐมวลเบา", "Autoclaved Aerated Block (AAC)"),
    ("อิฐ", "Brick"),
    ("กระเบืองลอนคู่", "Double-Roman Roof Tile"),
    ("กระเบืองคอนกรีต", "Concrete Roof Tile"),
    ("กระเบืองเซรามิก", "Ceramic Tile"),
    ("กระเบืองยาง", "Rubber Tile"),
    ("กระเบือง", "Tile"),
    ("หลังคา", "Roof"),
    ("ไม้ยูคาลิปตัส", "Eucalyptus Wood"),
    ("ไม้สน", "Pine Wood"),
    ("ไม้เนือแข็ง", "Hardwood"),
    ("ไม้แบบ", "Form Lumber"),
    ("ไม้อัด", "Plywood"),
    ("ไม้", "Wood"),
    ("เสาเข็มเจาะ", "Bored Pile"),
    ("เสาเข็ม คอร. รูปตัวไอ", "Reinforced Concrete I-Pile"),
    ("เสาเข็ม คอร. สีเหลียมตัน", "Reinforced Concrete Square Pile"),
    ("เสาเข็ม คอร. รูปกลมกลวง", "Reinforced Concrete Hollow Round Pile"),
    ("เสาเข็ม คอร.", "Reinforced Concrete Pile"),
    ("เสาเข็ม", "Pile"),
    ("ค่าสกัดหัวเสาเข็ม", "Pile-Head Breaking"),
    ("ท่อเหล็ก", "Steel Pipe"),
    ("ท่อ PVC", "PVC Pipe"),
    ("ท่อพีวีซี", "PVC Pipe"),
    ("ท่อระบายนํา", "Drain Pipe"),
    ("ท่อประปา", "Water Pipe"),
    ("ท่อ", "Pipe"),
    ("สายไฟฟ้า", "Electrical Cable"),
    ("สายไฟ", "Electrical Wire"),
    ("สายล่อฟ้า", "Lightning Arrester Wire"),
    ("สายโทรศัพท์", "Telephone Cable"),
    ("สายสัญญาณ", "Signal Cable"),
    ("ดวงโคมไฟฟ้า", "Light Fixture"),
    ("หลอดไฟ", "Light Bulb"),
    ("หลอดฟลูออเรสเซนต์", "Fluorescent Tube"),
    ("หลอด LED", "LED Bulb"),
    ("หลอด", "Bulb"),
    ("สวิทซ์ไฟฟ้า", "Electrical Switch"),
    ("เต้ารับ", "Outlet"),
    ("ปลั๊ก", "Plug"),
    ("ตู้ควบคุมกระแสไฟฟ้า", "Electrical Control Panel"),
    ("ตู้คอนซูเมอร์", "Consumer Unit"),
    ("ประตู", "Door"),
    ("หน้าต่าง", "Window"),
    ("กระจก", "Glass"),
    ("พืน", "Floor"),
    ("ผนัง", "Wall"),
    ("ฝ้า", "Ceiling"),
    ("บันได", "Staircase"),
    ("ระเบียงทางเดิน", "Balcony / Walkway"),
    ("สุขภัณฑ์", "Sanitary Fixture"),
    ("โถส้วม", "Toilet Bowl"),
    ("อ่างล้างหน้า", "Sink"),
    ("อ่างอาบน้ำ", "Bathtub"),
    ("ก๊อกน้ำ", "Faucet"),
    ("ฝักบัว", "Shower Head"),
    ("ทรายหยาบ", "Coarse Sand"),
    ("ทรายละเอียด", "Fine Sand"),
    ("ทรายถม", "Fill Sand"),
    ("ทราย", "Sand"),
    ("หินเกล็ด", "Stone Chip"),
    ("หินคลุก", "Crushed Stone"),
    ("หิน", "Stone"),
    ("ตะปูคอนกรีต", "Concrete Nail"),
    ("ตะปู", "Nail"),
    ("น็อต", "Bolt"),
    ("สกรู", "Screw"),
    ("ลวด", "Wire Mesh"),
    ("รองพืน", "Base"),
    ("หล่อคอนกรีต", "Concrete Formwork"),

    # Colors & finishes
    ("สีนามัน", "Oil-based Paint"),
    ("สีน้ำมัน", "Oil-based Paint"),
    ("สีอะคริลิก", "Acrylic Paint"),
    ("สีโพลียูรีเทน", "Polyurethane Paint"),
    ("สีทาภายใน", "Interior Paint"),
    ("สีทาภายนอก", "Exterior Paint"),
    ("สีรองพืนกันสนิม", "Anti-rust Primer"),
    ("สีรองพืน", "Primer"),
    ("ทาสี", "Paint"),

    # Sizes / modifiers
    ("ขนาด", "size"),
    ("หนา", "thick"),
    ("ยาว", "long"),
    ("กว้าง", "wide"),
    ("สูง", "high"),
    ("เส้นผ่าศูนย์กลาง", "diameter"),
    ("นิ้ว", "inch"),
    ("มม.", "mm"),
    ("ซม.", "cm"),
    ("มิลลิเมตร", "mm"),
    ("เซนติเมตร", "cm"),
    ("เมตร", "m"),
    ("ม.", "m"),
    ("กก.", "kg"),
    ("กิโลกรัม", "kg"),
    ("ลิตร", "L"),
    ("ประเภท", "Type"),
    ("ชนิด", "Type"),
    ("กลม", "round"),
    ("เหลียม", "square"),
    ("กลวง", "hollow"),
    ("ตัน", "solid"),

    # connectors
    (" กับ ", " with "),
    (" และ ", " and "),
    (" หรือ ", " or "),
    ("ไม่รวม", "excluding"),
    ("รวม", "including"),
    ("ต่อ ", "per "),

    # Additional construction terms
    ("ขุดดินทัวไป", "General Excavation"),
    ("ขุดดินทั่วไป", "General Excavation"),
    ("ขุดดิน", "Excavation"),
    ("ขุดลอกร่องนํา", "Trench Dredging"),
    ("ขุดลอกร่องน้ำ", "Trench Dredging"),
    ("ขุดสระนํา", "Pond Excavation"),
    ("ขุดสระน้ำ", "Pond Excavation"),
    ("เครืองจักรกล", "Machinery"),
    ("เครื่องจักรกล", "Machinery"),
    ("เครืองจักร", "Machine"),
    ("เครื่องจักร", "Machine"),
    ("หักกระทุง้ แน่น", "Compacted Crushed"),
    ("หักกระทุ้งแน่น", "Compacted Crushed"),
    ("รองพืน", "Base Course"),
    ("รองพื้น", "Base Course"),
    ("หยาบ", "Coarse"),
    ("ละเอียด", "Fine"),
    ("ทั่วไป", "General"),
    ("ทัวไป", "General"),
    ("ก่ออิฐ", "Brick Masonry"),
    ("ก่อฉาบ", "Build & Plaster"),
    ("ก่อ", "Build"),
    ("ฉาบ", "Plaster"),
    ("บล็อก", "Block"),
    ("อัดแรง", "Prestressed"),
    ("สําเร็จรูป", "Prefab"),
    ("สำเร็จรูป", "Prefab"),
    ("ท้องเรียบ", "Flat-bottom"),
    ("แผ่น", "Sheet"),
    ("ครึง", "Half"),
    ("ครึ่ง", "Half"),
    ("เต็ม", "Full"),
    ("ขาว", "White"),
    ("ดํา", "Black"),
    ("แดง", "Red"),
    ("เขียว", "Green"),
    ("เหลือง", "Yellow"),
    ("นํา", "Water"),
    ("น้ำ", "Water"),
    ("ทิง", "Waste"),
    ("ทิ้ง", "Waste"),
    ("โสโครก", "Sewage"),
    ("ระบายนํา", "Drainage"),
    ("ระบายน้ำ", "Drainage"),
    ("ดับเพลิง", "Fire Suppression"),
    ("ป้องกันอัคคีภัย", "Fire Protection"),
    ("ลอนคู่", "Double-Roman"),
    ("ลอนเดียว", "Single-Roman"),
    ("มุงหลังคา", "Roofing"),
    ("ฝ้าเพดาน", "Ceiling"),
    ("ฝ้ าเพดาน", "Ceiling"),
    ("แผงบังแดด", "Sun Shade Panel"),
    ("บัวเชิง", "Baseboard"),
    ("เชิง", "Base"),
    ("เคลือบ", "Coated"),
    ("สี", "Color"),
    ("ชันเดียว", "Single-story"),
    ("ชั้นเดียว", "Single-story"),
    ("โครงสร้าง", "Structure"),
    ("ติดดิน", "Ground-level"),
    ("ชน ั(cid:202) เดียว", "Single-story"),
    ("ขึน", "Up"),
    ("ขึ้น", "Up"),
    ("ไป", "Forward"),
    ("ยาว", "Long"),
    ("ตาข่าย", "Mesh"),
    ("แหวน", "Ring"),
    ("ปลอก", "Sleeve"),
    ("ฝา", "Cover"),
    ("บ่อ", "Manhole"),
    ("วงแหวน", "Ring"),
    ("ชาม", "Bowl"),
    ("ถัง", "Tank"),
    ("โอ่ง", "Jar"),
    ("หัว", "Head"),
    ("ท้าย", "Tail"),
    ("ปลาย", "End"),
    ("กลาง", "Middle"),
    ("ข้าง", "Side"),
    ("หน้า", "Front"),
    ("หลัง", "Back"),
    ("ใน", "In"),
    ("นอก", "Out"),
    ("บน", "Top"),
    ("ล่าง", "Bottom"),
    ("ใต้", "Under"),
    ("เหนือ", "Above"),

    # Thai digits if any
    ("๐","0"), ("๑","1"), ("๒","2"), ("๓","3"), ("๔","4"),
    ("๕","5"), ("๖","6"), ("๗","7"), ("๘","8"), ("๙","9"),
]

UNIT_MAP = {
    "ถุง":"bag", "แผ่น":"sheet", "เส้น":"piece", "ท่อน":"length",
    "ต้น":"each", "ลบ.ม.":"m³", "ตร.ม.":"m²", "ตร.หลา":"yd²",
    "ม.":"m", "เมตร":"m", "กก.":"kg", "ชุด":"set", "ตัว":"pc",
    "ก้อน":"block", "ชิ้น":"pc", "อัน":"pc", "จุด":"point",
    "หลอด":"bulb", "กล่อง":"box", "ลิตร":"L", "แกลลอน":"gal",
    "ลัง":"crate", "หลัง":"each", "ชั้น":"floor", "หน่วย":"unit",
    "คู่":"pair", "บาน":"panel", "รู":"hole", "แถว":"row",
    "กป.":"can", "เบอร์":"no.",
}

# Pre-compile for speed
GLOSSARY_RE = [(re.compile(re.escape(th)), en) for th, en in GLOSSARY]


def translate(text: str) -> str:
    if not text:
        return ""
    out = text
    for pat, en in GLOSSARY_RE:
        out = pat.sub(" " + en + " ", out)
    # Strip any remaining Thai characters/PDF artifacts
    out = re.sub(r"[\u0E00-\u0E7F]+", "", out)
    out = re.sub(r"\(cid:\d+\)", "", out)
    # Tidy spacing / punctuation
    out = re.sub(r"\s+", " ", out).strip()
    out = re.sub(r"\( ", "(", out)
    out = re.sub(r" \)", ")", out)
    out = re.sub(r"\s+([,./])", r"\1", out)
    # Collapse immediate duplicates like "Steel Steel"
    out = re.sub(r"\b(\w+)\s+\1\b", r"\1", out, flags=re.IGNORECASE)
    # Capitalize first letter of each word (but preserve units like "mm", "kg")
    return out


def translate_unit(u: str) -> str:
    u = (u or "").strip()
    return UNIT_MAP.get(u, u)


def main():
    src = Path('/sessions/stoic-youthful-feynman/construction_app/materials_seed.json')
    data = json.loads(src.read_text(encoding="utf-8"))
    for m in data:
        m["name_th"] = m["name"]
        m["category_th"] = m.get("category", "")
        m["unit_th"] = m.get("unit", "")
        m["name_en"] = translate(m["name"])
        m["category_en"] = translate(m.get("category", ""))
        m["unit_en"] = translate_unit(m.get("unit", ""))
    out = Path('/sessions/stoic-youthful-feynman/construction_app/materials_en.json')
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Translated {len(data)} items → {out.name}")
    for m in data[:6]:
        print(f"  {m['code']:8} {m['name_en'][:55]:55} | {m['unit_en']:8} ฿{m['material_cost']:,.0f}")


if __name__ == "__main__":
    main()
