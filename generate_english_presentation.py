import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # Color Palette
    C_BG = RGBColor(0xF8, 0xFA, 0xFC)         # #F8FAFC slate-50
    C_NAVY = RGBColor(0x11, 0x1C, 0x3D)       # #111C3D deep navy
    C_TEAL = RGBColor(0x0A, 0x9F, 0x96)       # #0A9F96 teal accent
    C_ROSE = RGBColor(0xD7, 0x63, 0x80)       # #D76380 rose accent
    C_CORAL = RGBColor(0xD9, 0x5F, 0x02)      # #D95F02 coral
    C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)      # #FFFFFF pure white
    C_BORDER = RGBColor(0xE2, 0xE8, 0xF0)     # #E2E8F0 border gray
    C_TEXT_DARK = RGBColor(0x11, 0x1C, 0x3D)  # #111C3D header text
    C_TEXT_BODY = RGBColor(0x37, 0x41, 0x51)  # #374151 body dark
    C_TEXT_MUTED = RGBColor(0x6B, 0x72, 0x80) # #6B7280 muted gray
    C_CARD_ALT = RGBColor(0xF1, 0xF5, 0xF9)   # #F1F5F9 light gray card
    C_TINT_BLUE = RGBColor(0xEE, 0xF2, 0xFF)  # #EEF2FF
    C_TINT_GREEN = RGBColor(0xEC, 0xFD, 0xF5) # #ECFDF5
    C_TINT_PURPLE = RGBColor(0xF3, 0xF0, 0xFF)# #F3F0FF
    C_PURPLE = RGBColor(0x68, 0x55, 0xD7)     # #6855D7

    FONT_FAMILY = "Arial"

    def add_base_decorations(slide, slide_num, total_slides=5, accent_color=C_TEAL):
        # Background rect
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_BG
        bg.line.fill.background()

        # Top accent bar
        top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.06))
        top_bar.fill.solid()
        top_bar.fill.fore_color.rgb = accent_color
        top_bar.line.fill.background()

        # Bottom source & slide count
        foot_tx = slide.shapes.add_textbox(Inches(0.5), Inches(7.05), Inches(9.0), Inches(0.3))
        tf = foot_tx.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.text = "A/B TESTING METHODOLOGY  •  COOKIE CATS DATASET  •  SOURCE: COOKIE-CATS-AB-TESTING-EDA.IPYNB"
        p.font.name = FONT_FAMILY
        p.font.size = Pt(8.5)
        p.font.bold = True
        p.font.color.rgb = C_TEXT_MUTED

        page_tx = slide.shapes.add_textbox(Inches(11.5), Inches(7.05), Inches(1.333), Inches(0.3))
        ptf = page_tx.text_frame
        ptf.margin_left = ptf.margin_top = ptf.margin_right = ptf.margin_bottom = 0
        pp = ptf.paragraphs[0]
        pp.text = f"{slide_num:02d} / {total_slides:02d}"
        pp.alignment = PP_ALIGN.RIGHT
        pp.font.name = FONT_FAMILY
        pp.font.size = Pt(9)
        pp.font.bold = True
        pp.font.color.rgb = C_TEXT_MUTED

    def add_header(slide, category, title, subtitle, accent_color=C_TEAL):
        # Category indicator bar & badge
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(0.32), Inches(0.04), Inches(0.18))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_color
        bar.line.fill.background()

        cat_tx = slide.shapes.add_textbox(Inches(0.6), Inches(0.3), Inches(8.0), Inches(0.22))
        ctf = cat_tx.text_frame
        ctf.margin_left = ctf.margin_top = ctf.margin_right = ctf.margin_bottom = 0
        cp = ctf.paragraphs[0]
        cp.text = category.upper()
        cp.font.name = FONT_FAMILY
        cp.font.size = Pt(9)
        cp.font.bold = True
        cp.font.color.rgb = accent_color

        # Title
        t_tx = slide.shapes.add_textbox(Inches(0.5), Inches(0.56), Inches(12.333), Inches(0.48))
        ttf = t_tx.text_frame
        ttf.word_wrap = True
        ttf.margin_left = ttf.margin_top = ttf.margin_right = ttf.margin_bottom = 0
        tp = ttf.paragraphs[0]
        tp.text = title
        tp.font.name = FONT_FAMILY
        tp.font.size = Pt(20)
        tp.font.bold = True
        tp.font.color.rgb = C_TEXT_DARK

        # Subtitle
        s_tx = slide.shapes.add_textbox(Inches(0.5), Inches(1.08), Inches(12.333), Inches(0.35))
        stf = s_tx.text_frame
        stf.word_wrap = True
        stf.margin_left = stf.margin_top = stf.margin_right = stf.margin_bottom = 0
        sp = stf.paragraphs[0]
        sp.text = subtitle
        sp.font.name = FONT_FAMILY
        sp.font.size = Pt(11)
        sp.font.color.rgb = C_TEXT_MUTED

    def add_key_takeaway_banner(slide, text):
        bg = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(6.55), Inches(12.333), Inches(0.38))
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_NAVY
        bg.line.fill.background()

        tx = slide.shapes.add_textbox(Inches(0.65), Inches(6.6), Inches(12.0), Inches(0.28))
        tf = tx.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.text = "TAKEAWAY: " + text
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9.5)
        p.font.bold = True
        p.font.color.rgb = C_WHITE

    # ==========================================
    # SLIDE 1: A/B Design & Data Schema
    # ==========================================
    slide1 = prs.slides.add_slide(blank_layout)
    add_base_decorations(slide1, 1, 5, C_TEAL)
    add_header(
        slide1,
        "01 / EXPERIMENTAL DESIGN & DATA ARCHITECTURE",
        "A/B Test Design & Cookie Cats Dataset Schema",
        "Research Question: Does delaying the progression gate from Level 30 to Level 40 improve player retention? (90,189 players × 5 features, 14-day study)"
    )
    add_key_takeaway_banner(
        slide1,
        "Randomized split by userid (0 nulls, 0 dupes); Chi-Square (α = 0.05) & Bootstrap (500 resamples) evaluated on N = 90,188 clean records."
    )

    # Left Container: Variants & Hypotheses
    left_card = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.52), Inches(4.7), Inches(4.88))
    left_card.fill.solid()
    left_card.fill.fore_color.rgb = C_WHITE
    left_card.line.color.rgb = C_BORDER
    left_card.line.width = Pt(1)

    # Left Card Header 1
    t1 = slide1.shapes.add_textbox(Inches(0.7), Inches(1.68), Inches(4.3), Inches(0.25))
    p1 = t1.text_frame.paragraphs[0]
    p1.text = "TEST VARIANTS (CLEAN N = 90,188)"
    p1.font.name = FONT_FAMILY
    p1.font.size = Pt(11)
    p1.font.bold = True
    p1.font.color.rgb = C_NAVY

    # Variant A Box
    va = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(2.0), Inches(2.08), Inches(1.85))
    va.fill.solid()
    va.fill.fore_color.rgb = C_TINT_PURPLE
    va.line.fill.background()
    vat = slide1.shapes.add_textbox(Inches(0.8), Inches(2.1), Inches(1.88), Inches(1.65))
    vtf = vat.text_frame
    vtf.word_wrap = True
    vtf.margin_left = vtf.margin_top = vtf.margin_right = vtf.margin_bottom = 0
    p = vtf.paragraphs[0]
    p.text = "CONTROL / GROUP A"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = C_PURPLE
    p = vtf.add_paragraph()
    p.text = "gate_30"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    p.space_after = Pt(4)
    p = vtf.add_paragraph()
    p.text = "Gate at Level 30\n(Production Baseline)\n44,699 users (49.56%)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = C_TEXT_BODY

    # Variant B Box
    vb = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(2.9), Inches(2.0), Inches(2.1), Inches(1.85))
    vb.fill.solid()
    vb.fill.fore_color.rgb = C_TINT_GREEN
    vb.line.fill.background()
    vbt = slide1.shapes.add_textbox(Inches(3.0), Inches(2.1), Inches(1.9), Inches(1.65))
    vbtf = vbt.text_frame
    vbtf.word_wrap = True
    vbtf.margin_left = vbtf.margin_top = vbtf.margin_right = vbtf.margin_bottom = 0
    p = vbtf.paragraphs[0]
    p.text = "TREATMENT / GROUP B"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = C_TEAL
    p = vbtf.add_paragraph()
    p.text = "gate_40"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    p.space_after = Pt(4)
    p = vbtf.add_paragraph()
    p.text = "Gate at Level 40\n(Test Variant)\n45,489 users (50.44%)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = C_TEXT_BODY

    # Left Card Header 2
    t2 = slide1.shapes.add_textbox(Inches(0.7), Inches(4.02), Inches(4.3), Inches(0.25))
    p2 = t2.text_frame.paragraphs[0]
    p2.text = "STATISTICAL HYPOTHESES (SIGNIFICANCE α = 0.05)"
    p2.font.name = FONT_FAMILY
    p2.font.size = Pt(10.5)
    p2.font.bold = True
    p2.font.color.rgb = C_NAVY

    # H0 Box
    h0 = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(4.35), Inches(4.3), Inches(0.88))
    h0.fill.solid()
    h0.fill.fore_color.rgb = C_TINT_BLUE
    h0.line.fill.background()
    h0t = slide1.shapes.add_textbox(Inches(0.85), Inches(4.45), Inches(4.0), Inches(0.7))
    htf = h0t.text_frame
    htf.word_wrap = True
    htf.margin_left = htf.margin_top = htf.margin_right = htf.margin_bottom = 0
    p = htf.paragraphs[0]
    p.text = "Null Hypothesis (H₀: p₃₀ = p₄₀)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    p = htf.add_paragraph()
    p.text = "Gate placement has no impact on 1-day or 7-day retention rates."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = C_TEXT_BODY

    # H1 Box
    h1 = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(5.35), Inches(4.3), Inches(0.88))
    h1.fill.solid()
    h1.fill.fore_color.rgb = RGBColor(0xFD, 0xEF, 0xF3)
    h1.line.fill.background()
    h1t = slide1.shapes.add_textbox(Inches(0.85), Inches(5.45), Inches(4.0), Inches(0.7))
    h1tf = h1t.text_frame
    h1tf.word_wrap = True
    h1tf.margin_left = h1tf.margin_top = h1tf.margin_right = h1tf.margin_bottom = 0
    p = h1tf.paragraphs[0]
    p.text = "Alternative Hypothesis (H₁: p₃₀ ≠ p₄₀)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)
    p = h1tf.add_paragraph()
    p.text = "Gate placement creates a statistically significant difference in retention."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = C_TEXT_BODY

    # Right Container: Data Schema Cards
    right_card = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.4), Inches(1.52), Inches(7.433), Inches(4.88))
    right_card.fill.solid()
    right_card.fill.fore_color.rgb = C_WHITE
    right_card.line.color.rgb = C_BORDER
    right_card.line.width = Pt(1)

    rt1 = slide1.shapes.add_textbox(Inches(5.6), Inches(1.68), Inches(7.0), Inches(0.25))
    rp1 = rt1.text_frame.paragraphs[0]
    rp1.text = "DATASET SCHEMA (90,189 ROWS × 5 FEATURES  •  100% COMPLETE)"
    rp1.font.name = FONT_FAMILY
    rp1.font.size = Pt(11)
    rp1.font.bold = True
    rp1.font.color.rgb = C_NAVY

    features = [
        ("userid", "int64", "Unit of Divergence", "Unique player ID assigned randomly; fixed variant mapping with 0 duplicates.", C_TINT_BLUE, C_NAVY),
        ("version", "object", "Treatment Variable", "Designates assigned group: gate_30 (49.56%) or gate_40 (50.44%).", C_TINT_GREEN, C_TEAL),
        ("sum_gamerounds", "int64", "Engagement Metric", "Total game rounds played in 14 days; Median = 16, Q3 = 51 (1 outlier filtered).", C_TINT_PURPLE, C_PURPLE),
        ("retention_1", "bool", "Secondary KPI (Day 1)", "Returned 1 day post-install (0/1); Baseline: 44.52% (measures onboarding hook).", C_TINT_BLUE, C_NAVY),
        ("retention_7", "bool", "Primary KPI (Day 7)", "Returned 7 days post-install (0/1); Baseline: 18.61% (measures long-term retention).", RGBColor(0xFD, 0xEF, 0xF3), RGBColor(0xBE, 0x12, 0x3C))
    ]

    card_y = 2.02
    card_h = 0.8
    card_gap = 0.08
    for col_name, dtype, tag, desc, bg_color, tag_color in features:
        # Row card
        rc = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.6), Inches(card_y), Inches(7.033), Inches(card_h))
        rc.fill.solid()
        rc.fill.fore_color.rgb = C_CARD_ALT
        rc.line.color.rgb = C_BORDER
        rc.line.width = Pt(0.75)

        # Left tag badge inside row
        tb = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.72), Inches(card_y + 0.12), Inches(1.9), Inches(0.56))
        tb.fill.solid()
        tb.fill.fore_color.rgb = bg_color
        tb.line.fill.background()
        tbt = slide1.shapes.add_textbox(Inches(5.77), Inches(card_y + 0.14), Inches(1.8), Inches(0.52))
        ttf = tbt.text_frame
        ttf.margin_left = ttf.margin_top = ttf.margin_right = ttf.margin_bottom = 0
        p = ttf.paragraphs[0]
        p.text = col_name
        p.font.name = FONT_FAMILY
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = tag_color
        p = ttf.add_paragraph()
        p.text = f"{dtype} • {tag}"
        p.font.name = FONT_FAMILY
        p.font.size = Pt(7.5)
        p.font.color.rgb = C_TEXT_MUTED

        # Description text
        dt = slide1.shapes.add_textbox(Inches(7.75), Inches(card_y + 0.15), Inches(4.75), Inches(0.52))
        dtf = dt.text_frame
        dtf.word_wrap = True
        dtf.margin_left = dtf.margin_top = dtf.margin_right = dtf.margin_bottom = 0
        p = dtf.paragraphs[0]
        p.text = desc
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9.5)
        p.font.color.rgb = C_TEXT_BODY

        card_y += card_h + card_gap

    # ==========================================
    # SLIDE 2: Data Hygiene & Gameplay EDA
    # ==========================================
    slide2 = prs.slides.add_slide(blank_layout)
    add_base_decorations(slide2, 2, 5, C_TEAL)
    add_header(
        slide2,
        "02 / DATA PREPROCESSING & EXPLORATORY ANALYSIS",
        "Data Hygiene & Gameplay Distribution Behavior",
        "Dataset quality audit on 90,188 clean users reveals extreme right-skewed gameplay; 50% churn before ever encountering the Level 30 gate."
    )
    add_key_takeaway_banner(
        slide2,
        "50% of players churn before Level 16 (median = 16-17 rounds); both variants show near-identical gameplay distributions prior to gate exposure."
    )

    # Left Column: Data Cleaning & Percentiles (Width = ~5.0")
    # Card 1: Data Cleaning
    dc_card = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.52), Inches(5.1), Inches(2.25))
    dc_card.fill.solid()
    dc_card.fill.fore_color.rgb = C_NAVY
    dc_card.line.fill.background()

    dct = slide2.shapes.add_textbox(Inches(0.7), Inches(1.68), Inches(4.7), Inches(0.25))
    p = dct.text_frame.paragraphs[0]
    p.text = "DATA CLEANING & INTEGRITY AUDIT"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_TEAL

    # Before -> After stats
    b1 = slide2.shapes.add_textbox(Inches(0.7), Inches(2.05), Inches(2.0), Inches(0.9))
    bf = b1.text_frame
    bf.margin_left = bf.margin_top = bf.margin_right = bf.margin_bottom = 0
    p = bf.paragraphs[0]
    p.text = "90,189"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = C_WHITE
    p = bf.add_paragraph()
    p.text = "Raw user records\n(0 nulls, 0 duplicates)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    arr = slide2.shapes.add_textbox(Inches(2.7), Inches(2.1), Inches(0.5), Inches(0.5))
    af = arr.text_frame
    af.margin_left = af.margin_top = af.margin_right = af.margin_bottom = 0
    p = af.paragraphs[0]
    p.text = "→"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = C_TEAL

    b2 = slide2.shapes.add_textbox(Inches(3.2), Inches(2.05), Inches(2.2), Inches(0.9))
    bf2 = b2.text_frame
    bf2.margin_left = bf2.margin_top = bf2.margin_right = bf2.margin_bottom = 0
    p = bf2.paragraphs[0]
    p.text = "90,188"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = C_WHITE
    p = bf2.add_paragraph()
    p.text = "Clean records retained\n(1 extreme outlier filtered)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(9.5)
    p.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    # Footnote inside cleaning card
    b3 = slide2.shapes.add_textbox(Inches(0.7), Inches(3.1), Inches(4.7), Inches(0.55))
    bf3 = b3.text_frame
    bf3.word_wrap = True
    bf3.margin_left = bf3.margin_top = bf3.margin_right = bf3.margin_bottom = 0
    p = bf3.paragraphs[0]
    p.text = "• Outlier removed: userid 6390605 played 49,854 rounds (gate_30) in 14 days (~3.5 rounds/min nonstop).\n• Retention flags standardized from boolean to binary (0 / 1)."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Card 2: Percentiles
    pct_card = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(3.92), Inches(5.1), Inches(2.48))
    pct_card.fill.solid()
    pct_card.fill.fore_color.rgb = C_WHITE
    pct_card.line.color.rgb = C_BORDER
    pct_card.line.width = Pt(1)

    pct_t = slide2.shapes.add_textbox(Inches(0.7), Inches(4.08), Inches(4.7), Inches(0.25))
    p = pct_t.text_frame.paragraphs[0]
    p.text = "GAMEPLAY ROUND PERCENTILES (SUM_GAMEROUNDS)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = C_NAVY

    # Percentile chips (P25, P50, P75, P90)
    chips = [
        ("P25", "5", C_TINT_BLUE, C_NAVY),
        ("P50 (Median)", "16", C_TINT_GREEN, C_TEAL),
        ("P75", "51", C_TINT_BLUE, C_NAVY),
        ("P90", "134", C_TINT_PURPLE, C_PURPLE)
    ]
    chip_x = 0.7
    for label, val, bg_c, txt_c in chips:
        box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(chip_x), Inches(4.45), Inches(1.08), Inches(0.95))
        box.fill.solid()
        box.fill.fore_color.rgb = bg_c
        box.line.fill.background()
        btx = slide2.shapes.add_textbox(Inches(chip_x + 0.05), Inches(4.5), Inches(0.98), Inches(0.85))
        btf = btx.text_frame
        btf.margin_left = btf.margin_top = btf.margin_right = btf.margin_bottom = 0
        p = btf.paragraphs[0]
        p.text = label
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(8)
        p.font.bold = True
        p.font.color.rgb = txt_c
        p = btf.add_paragraph()
        p.text = val
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(20)
        p.font.bold = True
        p.font.color.rgb = C_NAVY
        chip_x += 1.2

    # Churn at install insight
    ch_t = slide2.shapes.add_textbox(Inches(0.7), Inches(5.55), Inches(4.7), Inches(0.7))
    chf = ch_t.text_frame
    chf.word_wrap = True
    chf.margin_left = chf.margin_top = chf.margin_right = chf.margin_bottom = 0
    p = chf.paragraphs[0]
    p.text = "• Immediate Drop-off (0 rounds): 3,994 players (4.43%) installed the app but churned without playing a single round.\n• Exposure Rate: Only ~38% of players ever reached Level 30."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.color.rgb = C_TEXT_BODY

    # Right Column: Chart
    right_card2 = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.8), Inches(1.52), Inches(7.033), Inches(4.88))
    right_card2.fill.solid()
    right_card2.fill.fore_color.rgb = C_WHITE
    right_card2.line.color.rgb = C_BORDER
    right_card2.line.width = Pt(1)

    chart_t = slide2.shapes.add_textbox(Inches(6.0), Inches(1.68), Inches(6.6), Inches(0.25))
    p = chart_t.text_frame.paragraphs[0]
    p.text = "DISTRIBUTION OF GAME ROUNDS (0 TO 100 ROUNDS)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_NAVY

    slide2.shapes.add_picture('assets_en/chart_distribution.png', Inches(6.0), Inches(2.05), width=Inches(6.633))

    # ==========================================
    # SLIDE 3: Retention Rate Results
    # ==========================================
    slide3 = prs.slides.add_slide(blank_layout)
    add_base_decorations(slide3, 3, 5, C_ROSE)
    add_header(
        slide3,
        "03 / EXPERIMENT OUTCOMES • RETENTION IMPACT",
        "Retention Results: gate_30 Outperforms on Both Day 1 & Day 7",
        "Moving the gate to Level 40 reduced player re-engagement across both horizons; Day-7 retention shows a clear, critical disadvantage for gate_40."
    )
    add_key_takeaway_banner(
        slide3,
        "Loyal core users (active on both Day 1 & Day 7) reached 14.94% in gate_30 vs 14.30% in gate_40 (+0.64 pp advantage for gate_30)."
    )

    # Left Column: Summary of Retention Differences
    left_card3 = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.52), Inches(4.8), Inches(4.88))
    left_card3.fill.solid()
    left_card3.fill.fore_color.rgb = C_WHITE
    left_card3.line.color.rgb = C_BORDER
    left_card3.line.width = Pt(1)

    l3_t = slide3.shapes.add_textbox(Inches(0.7), Inches(1.68), Inches(4.4), Inches(0.25))
    p = l3_t.text_frame.paragraphs[0]
    p.text = "RETENTION PERFORMANCE COMPARISON"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_NAVY

    # Day 1 Card
    c_d1 = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(2.05), Inches(4.4), Inches(1.95))
    c_d1.fill.solid()
    c_d1.fill.fore_color.rgb = C_TINT_PURPLE
    c_d1.line.fill.background()

    d1_tx = slide3.shapes.add_textbox(Inches(0.85), Inches(2.15), Inches(4.1), Inches(1.75))
    d1_tf = d1_tx.text_frame
    d1_tf.word_wrap = True
    d1_tf.margin_left = d1_tf.margin_top = d1_tf.margin_right = d1_tf.margin_bottom = 0
    p = d1_tf.paragraphs[0]
    p.text = "DAY-1 RETENTION (SHORT-TERM HOOK)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = C_PURPLE
    p = d1_tf.add_paragraph()
    p.text = "gate_30: 44.82%    vs    gate_40: 44.23%"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    p.space_after = Pt(2)
    p = d1_tf.add_paragraph()
    p.text = "Difference: +0.59 pp (gate_30 leading)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_PURPLE
    p = d1_tf.add_paragraph()
    p.text = "Slight edge for gate_30, but does not cross conventional 5% significance threshold (p = 0.07501)."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.color.rgb = C_TEXT_BODY

    # Day 7 Card
    c_d7 = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(4.15), Inches(4.4), Inches(2.05))
    c_d7.fill.solid()
    c_d7.fill.fore_color.rgb = C_TINT_GREEN
    c_d7.line.fill.background()

    d7_tx = slide3.shapes.add_textbox(Inches(0.85), Inches(4.25), Inches(4.1), Inches(1.85))
    d7_tf = d7_tx.text_frame
    d7_tf.word_wrap = True
    d7_tf.margin_left = d7_tf.margin_top = d7_tf.margin_right = d7_tf.margin_bottom = 0
    p = d7_tf.paragraphs[0]
    p.text = "DAY-7 RETENTION (PRIMARY DECISION KPI)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = C_TEAL
    p = d7_tf.add_paragraph()
    p.text = "gate_30: 19.02%    vs    gate_40: 18.20%"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    p.space_after = Pt(2)
    p = d7_tf.add_paragraph()
    p.text = "Difference: +0.82 pp (Significant advantage)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_TEAL
    p = d7_tf.add_paragraph()
    p.text = "Moving to Level 40 causes a -4.30% relative decrease in retained users. Statistically conclusive (p = 0.00164)."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.color.rgb = C_TEXT_BODY

    # Right Column: Side-by-Side Charts
    r3_1 = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.5), Inches(1.52), Inches(3.6), Inches(4.88))
    r3_1.fill.solid()
    r3_1.fill.fore_color.rgb = C_WHITE
    r3_1.line.color.rgb = C_BORDER
    r3_1.line.width = Pt(1)

    t_ch1 = slide3.shapes.add_textbox(Inches(5.65), Inches(1.68), Inches(3.3), Inches(0.25))
    p = t_ch1.text_frame.paragraphs[0]
    p.text = "DAY-1 RETENTION (%)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    slide3.shapes.add_picture('assets_en/chart_retention_1.png', Inches(5.65), Inches(2.1), width=Inches(3.3))

    r3_2 = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.3), Inches(1.52), Inches(3.533), Inches(4.88))
    r3_2.fill.solid()
    r3_2.fill.fore_color.rgb = C_WHITE
    r3_2.line.color.rgb = C_BORDER
    r3_2.line.width = Pt(1)

    t_ch2 = slide3.shapes.add_textbox(Inches(9.45), Inches(1.68), Inches(3.2), Inches(0.25))
    p = t_ch2.text_frame.paragraphs[0]
    p.text = "DAY-7 RETENTION (%)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = C_NAVY
    slide3.shapes.add_picture('assets_en/chart_retention_7.png', Inches(9.45), Inches(2.1), width=Inches(3.2))

    # ==========================================
    # SLIDE 4: Statistical Testing & Bootstrap
    # ==========================================
    slide4 = prs.slides.add_slide(blank_layout)
    add_base_decorations(slide4, 4, 5, C_ROSE)
    add_header(
        slide4,
        "04 / STATISTICAL INFERENCE & ROBUSTNESS AUDIT",
        "Chi-Square Independence Test & Bootstrap Simulation",
        "Day-7 retention gap achieves rigorous statistical significance (p = 0.00164 < 0.05) and is verified across 500 Bootstrap iterations."
    )
    add_key_takeaway_banner(
        slide4,
        "95% Confidence Interval for (gate_40 - gate_30) Day-7 delta is [-1.33%, -0.31%], strictly excluding zero (confirming gate_30 superiority)."
    )

    # Left Container: Table + Bootstrap KPI
    left_card4 = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.52), Inches(5.4), Inches(4.88))
    left_card4.fill.solid()
    left_card4.fill.fore_color.rgb = C_WHITE
    left_card4.line.color.rgb = C_BORDER
    left_card4.line.width = Pt(1)

    l4_t = slide4.shapes.add_textbox(Inches(0.7), Inches(1.68), Inches(5.0), Inches(0.25))
    p = l4_t.text_frame.paragraphs[0]
    p.text = "CHI-SQUARE TEST OF INDEPENDENCE (α = 0.05)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_NAVY

    # Native PowerPoint Table for Chi-Square Test
    rows = 3
    cols = 4
    table_shape = slide4.shapes.add_table(rows, cols, Inches(0.7), Inches(2.05), Inches(5.0), Inches(1.75))
    tbl = table_shape.table
    tbl.columns[0].width = Inches(1.6)
    tbl.columns[1].width = Inches(1.0)
    tbl.columns[2].width = Inches(1.0)
    tbl.columns[3].width = Inches(1.4)

    headers = ["Metric", "Chi-Square", "p-value", "Conclusion"]
    for c_idx, h in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9)
        p.font.bold = True
        p.font.color.rgb = C_WHITE

    row1_data = ["Retention Day 1", "3.1698", "0.07501", "Fail to Reject H₀"]
    for c_idx, val in enumerate(row1_data):
        cell = tbl.cell(1, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_CARD_ALT
        p = cell.text_frame.paragraphs[0]
        p.text = val
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9)
        p.font.color.rgb = C_TEXT_BODY

    row2_data = ["Retention Day 7", "9.9153", "0.00164", "Reject H₀ (Sig.)"]
    for c_idx, val in enumerate(row2_data):
        cell = tbl.cell(2, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_TINT_GREEN
        p = cell.text_frame.paragraphs[0]
        p.text = val
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9)
        p.font.bold = (c_idx == 3)
        p.font.color.rgb = C_TEAL if c_idx == 3 else C_TEXT_DARK

    # Bootstrap Callout Box
    boot_box = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(4.0), Inches(5.0), Inches(2.2))
    boot_box.fill.solid()
    boot_box.fill.fore_color.rgb = C_NAVY
    boot_box.line.fill.background()

    b_tx = slide4.shapes.add_textbox(Inches(0.9), Inches(4.15), Inches(4.6), Inches(1.9))
    btf = b_tx.text_frame
    btf.word_wrap = True
    btf.margin_left = btf.margin_top = btf.margin_right = btf.margin_bottom = 0
    p = btf.paragraphs[0]
    p.text = "100% PROBABILITY OF SUPERIORITY"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = C_TEAL
    p = btf.add_paragraph()
    p.text = "500 / 500 Bootstrap Resamples confirm gate_30 > gate_40"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = C_WHITE
    p.space_after = Pt(4)
    p = btf.add_paragraph()
    p.text = "• In every single simulated trial (500/500 iterations), the 7-day retention of gate_30 exceeded gate_40.\n• Non-parametric verification guarantees this result is immune to distributional assumptions and sample clustering.\n• Empirical difference curve lies strictly to the right of zero."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Right Container: Bootstrap Chart
    right_card4 = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.1), Inches(1.52), Inches(6.733), Inches(4.88))
    right_card4.fill.solid()
    right_card4.fill.fore_color.rgb = C_WHITE
    right_card4.line.color.rgb = C_BORDER
    right_card4.line.width = Pt(1)

    r4_t = slide4.shapes.add_textbox(Inches(6.3), Inches(1.68), Inches(6.3), Inches(0.25))
    p = r4_t.text_frame.paragraphs[0]
    p.text = "BOOTSTRAP RETENTION DIFFERENCE DISTRIBUTION (DAY 7)"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = C_NAVY

    slide4.shapes.add_picture('assets_en/chart_bootstrap_7.png', Inches(6.3), Inches(2.05), width=Inches(6.333))

    # ==========================================
    # SLIDE 5: Strategic Recommendations (Single Unified Layout)
    # ==========================================
    slide5 = prs.slides.add_slide(blank_layout)
    add_base_decorations(slide5, 5, 5, C_ROSE)
    add_header(
        slide5,
        "05 / PRODUCT RECOMMENDATION & STRATEGIC DECISION",
        "Evidence-Based Decision: Retain Progression Gate at Level 30",
        "Empirical experiment results decisively reject moving the gate to Level 40; keeping Level 30 optimizes retention through hedonic regulation."
    )
    add_key_takeaway_banner(
        slide5,
        "Keep gate_30 in production. Controlled pacing prevents player burnout, delivering a significant +0.82 pp lift in 7-day retention."
    )

    # 1. Top Executive Decision Hero Banner (Full Width: 12.333")
    hero_box = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.52), Inches(12.333), Inches(1.85))
    hero_box.fill.solid()
    hero_box.fill.fore_color.rgb = C_NAVY
    hero_box.line.fill.background()

    # Left inside Hero: Badge + Headline
    badge = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.72), Inches(2.7), Inches(0.32))
    badge.fill.solid()
    badge.fill.fore_color.rgb = RGBColor(0x1F, 0x2E, 0x58)
    badge.line.fill.background()
    btx = slide5.shapes.add_textbox(Inches(0.85), Inches(1.77), Inches(2.5), Inches(0.25))
    p = btx.text_frame.paragraphs[0]
    p.text = "FINAL PRODUCT DECISION"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = C_TEAL

    head_tx = slide5.shapes.add_textbox(Inches(0.75), Inches(2.15), Inches(5.8), Inches(1.05))
    head_tf = head_tx.text_frame
    head_tf.word_wrap = True
    head_tf.margin_left = head_tf.margin_top = head_tf.margin_right = head_tf.margin_bottom = 0
    p = head_tf.paragraphs[0]
    p.text = "MAINTAIN gate_30"
    p.font.name = FONT_FAMILY
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = C_WHITE
    p = head_tf.add_paragraph()
    p.text = "Do not deploy Level 40 gate to production."
    p.font.name = FONT_FAMILY
    p.font.size = Pt(11)
    p.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    # Right inside Hero: 3 Key Result Metric Chips
    stat_chips = [
        ("+0.82 pp", "Day-7 Retention Lift", C_TEAL),
        ("p = 0.0016", "Statistically Significant", C_WHITE),
        ("100%", "Bootstrap Certainty (500/500)", C_TEAL)
    ]
    sx = 6.8
    for main_stat, sub_stat, col in stat_chips:
        sc = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(sx), Inches(1.72), Inches(1.85), Inches(1.45))
        sc.fill.solid()
        sc.fill.fore_color.rgb = RGBColor(0x1A, 0x27, 0x4E)
        sc.line.color.rgb = RGBColor(0x2A, 0x3A, 0x68)
        sc.line.width = Pt(0.75)

        sct = slide5.shapes.add_textbox(Inches(sx + 0.1), Inches(1.85), Inches(1.65), Inches(1.2))
        scf = sct.text_frame
        scf.word_wrap = True
        scf.margin_left = scf.margin_top = scf.margin_right = scf.margin_bottom = 0
        p = scf.paragraphs[0]
        p.text = main_stat
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(18)
        p.font.bold = True
        p.font.color.rgb = col
        p = scf.add_paragraph()
        p.text = sub_stat
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_FAMILY
        p.font.size = Pt(8.5)
        p.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
        sx += 1.95

    # 2. Bottom 3 Rationale Cards (Full Width: 12.333")
    rationale_cards = [
        (
            "PACING & REST",
            C_TINT_PURPLE,
            C_PURPLE,
            "Enforced Pacing at Level 30",
            "• Natural Break: Placing the barrier at Level 30 forces players to take a required pause during their first gaming sessions.\n\n• Preserving Novelty: Rather than letting players binge continuously, this mandatory pause keeps the game fresh and builds anticipation for their next session."
        ),
        (
            "BEHAVIORAL PSYCHOLOGY",
            C_TINT_GREEN,
            C_TEAL,
            "Preventing Hedonic Burnout",
            "• Hedonic Adaptation: When players play without restriction all the way to Level 40, they experience rapid pleasure fatigue (hedonic burnout).\n\n• Churn Prevention: Once players binge to exhaustion in a single session, their likelihood of returning after a week drops significantly."
        ),
        (
            "BUSINESS & LTV IMPACT",
            RGBColor(0xFD, 0xEF, 0xF3),
            RGBColor(0xBE, 0x12, 0x3C),
            "Maximizing Long-Term Retention",
            "• Retention Gain: gate_30 delivers +0.82 pp higher Day-7 retention, preventing a -4.3% relative loss in loyal users.\n\n• Commercial Value: A larger 7-day active user base directly increases Customer Lifetime Value (LTV), ad views, and in-app purchase conversion."
        )
    ]

    card_w = 3.95
    card_gap = 0.241
    cx = 0.5
    for tag, bg_tag, txt_tag, card_title, card_body in rationale_cards:
        card = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(3.52), Inches(card_w), Inches(2.88))
        card.fill.solid()
        card.fill.fore_color.rgb = C_WHITE
        card.line.color.rgb = C_BORDER
        card.line.width = Pt(1)

        # Tag badge
        tb = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx + 0.2), Inches(3.72), Inches(2.4), Inches(0.28))
        tb.fill.solid()
        tb.fill.fore_color.rgb = bg_tag
        tb.line.fill.background()
        tbt = slide5.shapes.add_textbox(Inches(cx + 0.25), Inches(3.75), Inches(2.3), Inches(0.22))
        ttf = tbt.text_frame
        ttf.margin_left = ttf.margin_top = ttf.margin_right = ttf.margin_bottom = 0
        p = ttf.paragraphs[0]
        p.text = tag
        p.font.name = FONT_FAMILY
        p.font.size = Pt(8)
        p.font.bold = True
        p.font.color.rgb = txt_tag

        # Card Title
        ct = slide5.shapes.add_textbox(Inches(cx + 0.2), Inches(4.12), Inches(card_w - 0.4), Inches(0.35))
        ctf = ct.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_top = ctf.margin_right = ctf.margin_bottom = 0
        p = ctf.paragraphs[0]
        p.text = card_title
        p.font.name = FONT_FAMILY
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = C_NAVY

        # Card Body Text
        cb = slide5.shapes.add_textbox(Inches(cx + 0.2), Inches(4.55), Inches(card_w - 0.4), Inches(1.7))
        cbf = cb.text_frame
        cbf.word_wrap = True
        cbf.margin_left = cbf.margin_top = cbf.margin_right = cbf.margin_bottom = 0
        p = cbf.paragraphs[0]
        p.text = card_body
        p.font.name = FONT_FAMILY
        p.font.size = Pt(9)
        p.font.color.rgb = C_TEXT_BODY

        cx += card_w + card_gap

    output_path = "AB_Testing_ThietKe_KetQua_5Slides.pptx"
    prs.save(output_path)
    print(f"Presentation saved successfully to {output_path}")

if __name__ == "__main__":
    create_presentation()
