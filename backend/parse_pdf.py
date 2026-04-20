"""Parse the pdftotext -layout output into structured JSON."""
import re
import json

INPUT = "/sessions/stoic-youthful-feynman/construction_app/all_pages.txt"
OUTPUT = "/sessions/stoic-youthful-feynman/construction_app/materials_seed.json"

# Known Thai units appearing in the reference
UNITS = [
    "ตร.ม.", "ลบ.ม.", "กก.", "ต้น", "ท่อน", "แผ่น", "ชุด", "เส้น",
    "ตัว", "เมตร", "ม.", "ถุง", "ก้อน", "ชิ้น", "อัน", "หลัง", "จุด",
    "ชั้น", "หน่วย", "กล่อง", "หลอด", "ตร.หลา", "ลิตร", "กป.", "ลัง",
    "แกลลอน", "เบอร์", "แถว", "คู่", "บาน", "รู", "แกลลลอน",
]
UNITS_RE = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))

# Row: CODE NAME ... UNIT MAT_COST LABOR [REMARK]
ROW_RE = re.compile(
    r"^([A-Z]\d{3,5}[A-Z]?)\s+(.+?)\s+(" + UNITS_RE + r")\s+([0-9,\.\- ]+?)\s+([0-9,\.\- ]+?)(?:\s{2,}(.*))?$"
)

def parse_num(s):
    if s is None: return None
    s = str(s).strip()
    if s in ("-", "–", ".", ""):
        return 0.0
    s = s.replace(",", "").replace(" ", "")
    # drop trailing period
    s = s.rstrip(".")
    try:
        return float(s)
    except ValueError:
        m = re.search(r"\d+\.?\d*", s)
        return float(m.group()) if m else 0.0

def clean_name(s):
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    # Common OCR/font replacements
    s = s.replace("ิว ", "ิ้ว ").replace("ิวx", "ิ้ว x").replace("ิ้้ว", "ิ้ว")
    return s

# Rough category detection by section header like "1.4 งานคอนกรีตโครงสร้าง"
# The PDF prefixes category rows with "A4. 1.4 " etc.
CATEGORY_RE = re.compile(
    r"^\s*(?:[A-Z]\d*\.\s*)?\d+\.\d+\s+(งาน[\u0E00-\u0E7F].{2,80})\s*$"
)
SUBCAT_RE = re.compile(r"^\s*(?:[ab\-]\s+)?([\u0E00-\u0E7F][\u0E00-\u0E7F\s\-,()ก-๙a-zA-Z]{8,80})$")

materials = []
current_cat = "งานก่อสร้างทั่วไป"

with open(INPUT, encoding="utf-8") as f:
    for line in f:
        line = line.rstrip()
        if not line.strip():
            continue
        m = ROW_RE.match(line.strip())
        if m:
            code, name, unit, mat, lab, remark = m.groups()
            mat_num = parse_num(mat)
            lab_num = parse_num(lab)
            if mat_num == 0 and lab_num == 0:
                continue
            materials.append({
                "code": code,
                "name": clean_name(name),
                "category": current_cat,
                "unit": unit,
                "material_cost": mat_num,
                "labor_cost": lab_num,
                "remark": (remark or "").strip(),
                "source": "บัญชีราคาค่าวัสดุและค่าแรงงาน ปี 2568 (สพฐ./designobec)",
                "source_url": "https://designobec.blogspot.com",
                "last_updated": "2025-01-01T00:00:00+07:00",
            })
        else:
            # Possible category header
            cm = CATEGORY_RE.match(line)
            if cm:
                current_cat = cm.group(1).strip()

# Dedupe by code, keep latest
seen = {}
for m in materials:
    seen[m["code"]] = m
out = list(seen.values())

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(f"Parsed {len(out)} unique materials")
print("Examples:")
for m in out[:5]:
    print(f"  {m['code']:8} {m['name'][:45]:45} {m['unit']:8} {m['material_cost']:>10,.2f}")
