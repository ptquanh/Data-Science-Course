import sys, json

with open('slides_structure.json', 'r', encoding='utf-8') as f:
    slides = json.load(f)

with open('slides_summary.txt', 'w', encoding='utf-8') as out:
    for s in slides:
        out.write(f"=== SLIDE {s['slide']} ({len(s['shapes'])} shapes) ===\n")
        for sh in s['shapes']:
            txt = sh.get('text', [])
            tbl = sh.get('table', None)
            img = sh.get('is_image', False)
            has_text = any(t.strip() for t in txt) if txt else False
            if has_text:
                out.write(f"  Shape: {sh['name']} | Box: ({sh['left']}, {sh['top']}, {sh['width']}, {sh['height']})\n")
                for line in txt:
                    if line.strip():
                        out.write(f"    - {line.strip()}\n")
            if tbl:
                out.write(f"  TABLE in {sh['name']}: {len(tbl)} rows x {len(tbl[0])} cols\n")
                for r in tbl:
                    out.write("    | " + " | ".join(c.replace("\n", " ") for c in r) + " |\n")
            if img:
                out.write(f"  IMAGE in {sh['name']} | Box: ({sh['left']}, {sh['top']}, {sh['width']}, {sh['height']})\n")
print("Done writing summary")

