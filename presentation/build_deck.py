from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "NutriFlow_AI_群聯二面.pptx"
UI_SCREENSHOT = ROOT / "assets" / "nutriflow_ui.png"

W = Inches(13.333)
H = Inches(7.5)

CREAM = RGBColor(247, 245, 236)
WHITE = RGBColor(255, 255, 255)
INK = RGBColor(17, 36, 28)
GREEN = RGBColor(32, 117, 78)
MINT = RGBColor(225, 241, 220)
PALE = RGBColor(237, 242, 235)
GRAY = RGBColor(101, 113, 106)
LIGHT_GRAY = RGBColor(220, 225, 219)
ORANGE = RGBColor(225, 134, 70)
RED = RGBColor(180, 64, 64)
BLUE = RGBColor(67, 112, 168)

FONT = "PingFang TC"
MONO = "SF Mono"


def add_text(slide, text, x, y, w, h, size=20, color=INK, bold=False,
             align=PP_ALIGN.LEFT, font=FONT, valign=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    p.space_after = Pt(0)
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return box


def add_rich_text(slide, parts, x, y, w, h, size=20, align=PP_ALIGN.LEFT,
                  valign=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    for text, color, bold in parts:
        r = p.add_run()
        r.text = text
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return box


def add_box(slide, x, y, w, h, fill=WHITE, line=LIGHT_GRAY, radius=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line
    shp.line.width = Pt(1)
    return shp


def add_box_text(slide, title, body, x, y, w, h, accent=GREEN, tag=None):
    add_box(slide, x, y, w, h)
    add_text(slide, title, x + .22, y + .18, w - .44, .35, 18, accent, True)
    if tag:
        pill_w = max(.7, .11 * len(tag) + .35)
        add_pill(slide, tag, x + w - pill_w - .18, y + .15, pill_w, .34, MINT, GREEN, 10)
    add_text(slide, body, x + .22, y + .62, w - .44, h - .78, 14, INK)


def add_pill(slide, text, x, y, w, h, fill=MINT, color=GREEN, size=11):
    shp = add_box(slide, x, y, w, h, fill, fill)
    shp.text_frame.clear()
    shp.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = shp.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color
    return shp


def add_arrow(slide, x1, y1, x2, y2, color=GREEN, width=2.2):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    line.line.color.rgb = color
    line.line.width = Pt(width)
    line.line.end_arrowhead = True
    return line


def add_header(slide, title, kicker=None, page=None):
    if kicker:
        add_text(slide, kicker.upper(), .7, .42, 6, .28, 10, GREEN, True, font=MONO)
    add_text(slide, title, .7, .72, 12, .7, 30, INK, True)
    slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(.7), Inches(1.45), Inches(.7), Inches(.055)).fill.solid()
    bar = slide.shapes[-1]
    bar.fill.fore_color.rgb = GREEN
    bar.line.fill.background()
    if page is not None:
        add_text(slide, f"{page:02d}", 12.15, .44, .5, .25, 10, GREEN, True, PP_ALIGN.RIGHT, MONO)


def add_footer(slide, text="NutriFlow AI｜群聯 AI 賦能工程師面試專案"):
    add_text(slide, text, .7, 7.12, 8, .2, 9, GRAY)


def new_slide(prs, title, kicker, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = CREAM
    add_header(slide, title, kicker, page)
    add_footer(slide)
    return slide


def icon_circle(slide, label, x, y, color=GREEN):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(.52), Inches(.52))
    shp.fill.solid(); shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    shp.text_frame.clear(); shp.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = shp.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = label; r.font.name = FONT; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = WHITE
    return shp


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    # 1 — cover
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid(); slide.background.fill.fore_color.rgb = CREAM
    add_text(slide, "GROUNDED NUTRITION ASSISTANT", .82, 1.0, 7.5, .3, 12, GREEN, True, font=MONO)
    add_rich_text(slide, [("NutriFlow", INK, True), (" AI", GREEN, True)], .78, 1.43, 11.5, 1.15, 48)
    add_text(slide, "讓 AI 負責理解與整理，讓程式與資料負責正確性。", .82, 2.72, 10.8, .52, 23, INK)
    add_text(slide, "可信飲食 RAG × 自動化工作流 × Kubernetes / DevSecOps", .82, 3.36, 11, .42, 17, GRAY)
    add_box(slide, .82, 4.28, 11.7, 1.25, INK, INK)
    add_text(slide, "專案核心", 1.12, 4.58, 1.4, .3, 13, MINT, True)
    add_text(slide, "精確數字不交給 LLM 猜；每個回答都能追溯來源。", 2.55, 4.48, 9.4, .5, 22, WHITE, True)
    add_pill(slide, "FastAPI", .82, 6.25, 1.2, .38)
    add_pill(slide, "Ollama", 2.12, 6.25, 1.15, .38)
    add_pill(slide, "RAG", 3.38, 6.25, .82, .38)
    add_pill(slide, "Kubernetes", 4.31, 6.25, 1.48, .38)
    add_pill(slide, "Trivy", 5.90, 6.25, .9, .38)
    add_text(slide, "AI 賦能工程師｜二面專案報告", 9.15, 6.31, 3.35, .25, 12, GRAY, False, PP_ALIGN.RIGHT)

    # 2 — problem statement
    slide = new_slide(prs, "問題不是缺少飲食資訊，而是資訊難以信任與使用", "Problem Statement", 2)
    add_box_text(slide, "01  資料難查", "食物代換表是 PDF；使用者要翻頁、找欄位，無法用自然語言快速查詢。", .7, 1.82, 3.72, 2.05, GREEN)
    add_box_text(slide, "02  LLM 會猜", "通用模型可能把購買重量、可食重量或不同食物分類混在一起。", 4.8, 1.82, 3.72, 2.05, RED)
    add_box_text(slide, "03  知道卻做不到", "查完資料後仍要手算代換、記錄餐點，再自行整理每日營養素剩餘量。", 8.9, 1.82, 3.72, 2.05, ORANGE)
    add_box(slide, .7, 4.35, 11.92, 1.5, PALE, PALE)
    add_text(slide, "因此我把需求拆成三種不同工作", 1.0, 4.64, 3.5, .32, 17, INK, True)
    add_rich_text(slide, [("文件問題 → ", GRAY, False), ("RAG", GREEN, True)], 4.55, 4.56, 2.25, .45, 18)
    add_rich_text(slide, [("精確換算 → ", GRAY, False), ("Python", GREEN, True)], 6.85, 4.56, 2.6, .45, 18)
    add_rich_text(slide, [("日常追蹤 → ", GRAY, False), ("自動化", GREEN, True)], 9.45, 4.56, 2.55, .45, 18)
    add_text(slide, "設計原則：先判斷問題類型，再交給適合的元件處理。", 1.0, 5.18, 10.8, .34, 16, GREEN, True)

    # 3 — user journey
    slide = new_slide(prs, "從一份 PDF，到可以真正使用的飲食流程", "User Journey", 3)
    steps = [
        ("1", "匯入資料", "上傳可信 PDF\n保留頁碼"),
        ("2", "自然語言查詢", "混合檢索\n附來源回答"),
        ("3", "食物代換", "同類食物\n程式精確換算"),
        ("4", "餐點確認", "解析口語輸入\n人工確認後寫入"),
        ("5", "個人化摘要", "營養剩餘量\n常吃食物優先"),
    ]
    xs = [.75, 3.18, 5.61, 8.04, 10.47]
    for i, ((num, title, body), x) in enumerate(zip(steps, xs)):
        if i < len(steps) - 1:
            add_arrow(slide, x + 1.78, 3.05, xs[i + 1] - .13, 3.05, LIGHT_GRAY, 2)
        add_box(slide, x, 2.18, 1.95, 2.25)
        icon_circle(slide, num, x + .16, 2.36)
        add_text(slide, title, x + .16, 3.02, 1.62, .42, 17, INK, True)
        add_text(slide, body, x + .16, 3.52, 1.65, .67, 13, GRAY)
    add_box(slide, .75, 5.05, 11.67, .9, INK, INK)
    add_text(slide, "使用者不需要理解 RAG、Embedding 或 Kubernetes；只要問問題、確認結果。", 1.0, 5.28, 11.1, .36, 20, WHITE, True, PP_ALIGN.CENTER)

    # 4 — actual UI
    slide = new_slide(prs, "實際介面：查資料、做代換、留下可確認的紀錄", "Product Demo", 4)
    if UI_SCREENSHOT.exists():
        slide.shapes.add_picture(str(UI_SCREENSHOT), Inches(.72), Inches(1.72), width=Inches(8.18))
    add_box(slide, 9.2, 1.72, 3.42, 4.85, INK, INK)
    add_text(slide, "介面刻意保持簡單", 9.52, 2.05, 2.78, .42, 20, WHITE, True)
    bullets = [
        "PDF 匯入後直接建立索引",
        "回答附文件頁碼",
        "代換由 Python 計算",
        "低信心輸入不自動保存",
        "營養目標與常吃推薦",
        "API Key 只留在 session",
    ]
    y = 2.72
    for b in bullets:
        add_text(slide, "●", 9.52, y, .24, .25, 11, MINT, True)
        add_text(slide, b, 9.82, y - .02, 2.45, .46, 14, WHITE)
        y += .55
    add_pill(slide, "真實 K8s 環境截圖", 9.52, 6.08, 2.25, .38, MINT, GREEN, 11)

    # 5 — principle
    slide = new_slide(prs, "最重要的設計決策：LLM 不負責算數字", "Design Principle", 5)
    add_box(slide, .8, 1.86, 5.55, 3.95, WHITE, LIGHT_GRAY)
    add_text(slide, "容易出錯的作法", 1.12, 2.16, 2.5, .35, 19, RED, True)
    add_text(slide, "問題 → LLM → 直接回答", 1.12, 2.85, 4.9, .58, 25, INK, True, PP_ALIGN.CENTER)
    add_text(slide, "模型同時要理解文字、找資料、辨認欄位、完成換算；任一步判斷錯，答案看起來仍可能很合理。", 1.2, 3.78, 4.7, 1.15, 16, GRAY, False, PP_ALIGN.CENTER)
    add_pill(slide, "不可驗證", 2.74, 5.18, 1.55, .4, RGBColor(249, 226, 222), RED, 12)
    add_box(slide, 6.95, 1.86, 5.55, 3.95, INK, INK)
    add_text(slide, "NutriFlow 的作法", 7.27, 2.16, 2.8, .35, 19, MINT, True)
    add_text(slide, "理解交給 AI；真值交給資料與程式", 7.27, 2.78, 4.88, .8, 24, WHITE, True, PP_ALIGN.CENTER)
    add_text(slide, "精確食物資料 → 人工核對資料庫\n重量與份數 → Python 計算\n文字整理 → LLM\n依據 → 原始 PDF 頁碼", 7.58, 3.77, 4.3, 1.35, 16, WHITE)
    add_pill(slide, "可追溯、可測試", 8.88, 5.18, 1.72, .4, MINT, GREEN, 12)

    # 6 — system architecture
    slide = new_slide(prs, "系統架構：依問題類型分流，而不是所有事都交給模型", "System Architecture", 6)
    add_box(slide, .65, 2.55, 1.55, 1.15, INK, INK)
    add_text(slide, "Web UI", .82, 2.86, 1.2, .35, 20, WHITE, True, PP_ALIGN.CENTER)
    add_arrow(slide, 2.2, 3.12, 3.05, 3.12)
    add_box(slide, 3.05, 2.38, 1.85, 1.5, GREEN, GREEN)
    add_text(slide, "FastAPI", 3.28, 2.67, 1.4, .35, 21, WHITE, True, PP_ALIGN.CENTER)
    add_text(slide, "驗證・路由・API Key", 3.21, 3.2, 1.54, .3, 11, WHITE, False, PP_ALIGN.CENTER)
    # upper branch
    add_arrow(slide, 4.9, 2.78, 5.82, 2.02)
    add_box(slide, 5.82, 1.48, 2.22, 1.05, WHITE, GREEN)
    add_text(slide, "結構化食物資料", 6.0, 1.72, 1.86, .3, 16, GREEN, True, PP_ALIGN.CENTER)
    add_text(slide, "69 種人工核對", 6.06, 2.05, 1.74, .24, 11, GRAY, False, PP_ALIGN.CENTER)
    add_arrow(slide, 8.04, 2.02, 9.02, 2.02)
    add_box(slide, 9.02, 1.48, 2.2, 1.05, PALE, PALE)
    add_text(slide, "Python 計算", 9.25, 1.72, 1.72, .3, 17, INK, True, PP_ALIGN.CENTER)
    add_text(slide, "份數・重量・差異提醒", 9.18, 2.05, 1.9, .24, 10, GRAY, False, PP_ALIGN.CENTER)
    # lower branch
    add_arrow(slide, 4.9, 3.46, 5.82, 4.24)
    add_box(slide, 5.82, 3.72, 2.22, 1.05, WHITE, BLUE)
    add_text(slide, "Hybrid RAG", 6.02, 3.96, 1.82, .3, 17, BLUE, True, PP_ALIGN.CENTER)
    add_text(slide, "關鍵字＋Embedding", 6.0, 4.29, 1.86, .24, 11, GRAY, False, PP_ALIGN.CENTER)
    add_arrow(slide, 8.04, 4.24, 9.02, 4.24)
    add_box(slide, 9.02, 3.72, 2.2, 1.05, PALE, PALE)
    add_text(slide, "Ollama / Qwen", 9.2, 3.96, 1.82, .3, 16, INK, True, PP_ALIGN.CENTER)
    add_text(slide, "只整理檢索內容", 9.2, 4.29, 1.82, .24, 11, GRAY, False, PP_ALIGN.CENTER)
    # output
    add_arrow(slide, 11.22, 2.02, 12.03, 3.05)
    add_arrow(slide, 11.22, 4.24, 12.03, 3.20)
    add_box(slide, 12.0, 2.54, .75, 1.28, INK, INK)
    add_text(slide, "可信\n回答", 12.08, 2.83, .59, .64, 14, WHITE, True, PP_ALIGN.CENTER)
    add_box(slide, 3.05, 5.26, 8.17, .72, PALE, PALE)
    add_text(slide, "SQLite / PDF Index / Meal Records  →  PVC 保存", 3.4, 5.47, 7.5, .27, 16, INK, True, PP_ALIGN.CENTER)

    # 7 — RAG pipeline
    slide = new_slide(prs, "RAG 流程：先找證據，再讓模型整理", "RAG Pipeline", 7)
    pipeline = [
        ("PDF", "擷取文字\n保留頁碼"),
        ("Chunk", "分段並建立\n文件索引"),
        ("Hybrid", "關鍵字＋\n向量相似度"),
        ("Context", "選出最相關\n原文片段"),
        ("LLM", "限制只能依\n片段作答"),
        ("Answer", "答案＋\n文件頁碼"),
    ]
    xs = [.6, 2.68, 4.76, 6.84, 8.92, 11.0]
    for i, ((title, body), x) in enumerate(zip(pipeline, xs)):
        if i < 5:
            add_arrow(slide, x + 1.53, 3.12, xs[i+1] - .12, 3.12, LIGHT_GRAY, 2)
        fill = INK if i in (0, 5) else WHITE
        line = INK if i in (0, 5) else GREEN
        add_box(slide, x, 2.34, 1.55, 1.62, fill, line)
        title_color = WHITE if fill == INK else GREEN
        body_color = WHITE if fill == INK else GRAY
        add_text(slide, title, x + .14, 2.6, 1.27, .3, 17, title_color, True, PP_ALIGN.CENTER)
        add_text(slide, body, x + .14, 3.06, 1.27, .58, 12, body_color, False, PP_ALIGN.CENTER)
    add_box(slide, 1.06, 4.7, 11.18, 1.07, PALE, PALE)
    add_text(slide, "為何混合檢索？", 1.35, 4.98, 2.0, .3, 17, INK, True)
    add_text(slide, "食物名稱與數字適合關鍵字；同義問法與語意相近問題適合 Embedding。兩者互補。", 3.22, 4.92, 8.55, .5, 17, GREEN, True)

    # 8 — failure case
    slide = new_slide(prs, "真實失敗案例：模型把香蕉的兩個欄位看反了", "Failure → Fix", 8)
    add_box(slide, .75, 1.82, 5.55, 3.95, WHITE, RGBColor(235, 205, 201))
    add_pill(slide, "錯誤輸出", 1.05, 2.12, 1.28, .38, RGBColor(249, 226, 222), RED, 11)
    add_text(slide, "香蕉一份是多少公克？", 1.05, 2.75, 4.92, .38, 21, INK, True)
    add_text(slide, "LLM 回答：95 g", 1.05, 3.38, 4.92, .45, 25, RED, True, PP_ALIGN.CENTER)
    add_text(slide, "原表其實同時有「購買量 95 g」與「可食量 70 g」。模型找到附近文字，卻沒有可靠地辨認欄位。", 1.17, 4.23, 4.66, 1.03, 15, GRAY, False, PP_ALIGN.CENTER)
    add_box(slide, 6.95, 1.82, 5.55, 3.95, INK, INK)
    add_pill(slide, "修正後", 7.25, 2.12, 1.18, .38, MINT, GREEN, 11)
    add_text(slide, "精確問題先查結構化資料", 7.25, 2.75, 4.92, .38, 21, WHITE, True)
    add_text(slide, "可食量：70 g", 7.25, 3.38, 4.92, .45, 25, MINT, True, PP_ALIGN.CENTER)
    add_text(slide, "69 種常用食物由人工核對欄位；Python 根據同類別份數換算。LLM 只負責把結果講清楚。", 7.37, 4.23, 4.66, 1.03, 15, WHITE, False, PP_ALIGN.CENTER)
    add_text(slide, "這次錯誤讓架構從「模型優先」改成「資料與規則優先」。", 1.1, 6.18, 11.15, .36, 19, GREEN, True, PP_ALIGN.CENTER)

    # 9 — HITL
    slide = new_slide(prs, "AI 自動化不代表完全不需要人：關鍵節點保留確認", "Human in the Loop", 9)
    add_box(slide, .75, 2.02, 3.45, 2.8, WHITE, LIGHT_GRAY)
    add_text(slide, "使用者輸入", 1.03, 2.32, 2.9, .35, 18, GREEN, True)
    add_text(slide, "「早餐吃 80 克白飯和\n60 克雞胸肉」", 1.03, 3.12, 2.9, .85, 22, INK, True, PP_ALIGN.CENTER)
    add_arrow(slide, 4.2, 3.42, 4.9, 3.42)
    add_box(slide, 4.9, 2.02, 3.45, 2.8, PALE, PALE)
    add_text(slide, "AI / 規則解析", 5.18, 2.32, 2.9, .35, 18, GREEN, True)
    add_text(slide, "辨認食物、重量、類別\n標記：待使用者確認", 5.18, 3.12, 2.9, .85, 19, INK, True, PP_ALIGN.CENTER)
    add_arrow(slide, 8.35, 3.42, 9.05, 3.42)
    add_box(slide, 9.05, 2.02, 3.45, 2.8, INK, INK)
    add_text(slide, "人工確認後寫入", 9.33, 2.32, 2.9, .35, 18, MINT, True)
    add_text(slide, "確認 / 修改 / 取消\n才更新正式飲食紀錄", 9.33, 3.12, 2.9, .85, 19, WHITE, True, PP_ALIGN.CENTER)
    add_box(slide, 2.05, 5.42, 9.22, .76, PALE, PALE)
    add_text(slide, "模糊單位（片、根、顆）沒有文件依據時，不自動猜重量。", 2.32, 5.62, 8.67, .31, 17, INK, True, PP_ALIGN.CENTER)

    # 10 — automation
    slide = new_slide(prs, "自動化工作流：每天主動把可行動的摘要送到使用者手上", "AI Automation", 10)
    nodes = [
        ("Meal DB", "當日飲食紀錄", .72, INK),
        ("K8s CronJob", "定時觸發摘要", 3.2, GREEN),
        ("NutriFlow API", "計算已吃／剩餘營養", 5.68, BLUE),
        ("Discord Bot", "Slash Commands＋確認按鈕", 8.16, ORANGE),
        ("Discord", "互動查詢＋每日推送", 10.64, INK),
    ]
    for i, (title, body, x, color) in enumerate(nodes):
        if i < len(nodes)-1:
            add_arrow(slide, x + 1.82, 3.04, nodes[i+1][2] - .12, 3.04, LIGHT_GRAY, 2)
        add_box(slide, x, 2.3, 1.84, 1.48, WHITE, color)
        add_text(slide, title, x + .12, 2.58, 1.6, .3, 16, color, True, PP_ALIGN.CENTER)
        add_text(slide, body, x + .12, 3.04, 1.6, .44, 11, GRAY, False, PP_ALIGN.CENTER)
    add_box(slide, .95, 4.64, 11.45, 1.12, INK, INK)
    add_text(slide, "不只是『傳一則訊息』", 1.25, 4.9, 2.65, .34, 17, MINT, True)
    add_text(slide, "7 個 Slash Commands 可查詢、設定、記錄與推薦；n8n 仍保留為選用工作流層。", 3.75, 4.86, 8.15, .43, 17, WHITE, True)

    # 11 — K8s architecture
    slide = new_slide(prs, "Kubernetes 部署：把 API、模型、資料與排程分開管理", "Kubernetes", 11)
    add_box(slide, .7, 1.8, 11.95, 4.82, RGBColor(250, 250, 247), GREEN)
    add_pill(slide, "namespace: nutriflow", .98, 2.08, 1.95, .38, MINT, GREEN, 11)
    # API lane
    add_box(slide, 1.03, 2.76, 2.42, 1.18, WHITE, GREEN)
    add_text(slide, "FastAPI Deployment", 1.2, 3.02, 2.08, .3, 16, GREEN, True, PP_ALIGN.CENTER)
    add_text(slide, "readiness / liveness", 1.2, 3.38, 2.08, .25, 10, GRAY, False, PP_ALIGN.CENTER)
    add_arrow(slide, 3.45, 3.35, 4.16, 3.35)
    add_box(slide, 4.16, 2.76, 1.72, 1.18, PALE, PALE)
    add_text(slide, "Data PVC", 4.36, 3.02, 1.32, .3, 16, INK, True, PP_ALIGN.CENTER)
    add_text(slide, "SQLite / PDF", 4.36, 3.38, 1.32, .25, 10, GRAY, False, PP_ALIGN.CENTER)
    # Ollama lane
    add_box(slide, 7.02, 2.76, 2.42, 1.18, WHITE, BLUE)
    add_text(slide, "Ollama Deployment", 7.2, 3.02, 2.06, .3, 16, BLUE, True, PP_ALIGN.CENTER)
    add_text(slide, "Qwen generation / embedding", 7.16, 3.38, 2.15, .25, 10, GRAY, False, PP_ALIGN.CENTER)
    add_arrow(slide, 9.44, 3.35, 10.14, 3.35)
    add_box(slide, 10.14, 2.76, 1.72, 1.18, PALE, PALE)
    add_text(slide, "Model PVC", 10.31, 3.02, 1.38, .3, 16, INK, True, PP_ALIGN.CENTER)
    add_text(slide, "6 GiB", 10.31, 3.38, 1.38, .25, 10, GRAY, False, PP_ALIGN.CENTER)
    # batch
    add_box(slide, 1.03, 4.65, 3.04, 1.12, WHITE, ORANGE)
    add_text(slide, "CronJob：每日摘要", 1.28, 4.92, 2.54, .3, 16, ORANGE, True, PP_ALIGN.CENTER)
    add_box(slide, 4.48, 4.65, 3.04, 1.12, WHITE, BLUE)
    add_text(slide, "Job：模型下載", 4.73, 4.92, 2.54, .3, 16, BLUE, True, PP_ALIGN.CENTER)
    add_box(slide, 7.94, 4.65, 3.92, 1.12, INK, INK)
    add_text(slide, "SecurityContext＋NetworkPolicy", 8.15, 4.92, 3.5, .3, 15, WHITE, True, PP_ALIGN.CENTER)
    add_text(slide, "目前 kind 實測：API / Ollama 皆 1/1 Ready、PVC Bound、Jobs 完成", 1.1, 6.08, 11.15, .28, 14, GREEN, True, PP_ALIGN.CENTER)

    # 12 — CI security
    slide = new_slide(prs, "從 push 到可部署映像：品質與安全檢查自動化", "CI / DevSecOps", 12)
    stages = [
        ("1", "Push / PR", "觸發 GitHub Actions"),
        ("2", "Lint + Test", "Ruff、pytest、coverage"),
        ("3", "Trivy FS", "依賴、Secret、K8s 設定"),
        ("4", "Build Image", "非 root Docker image"),
        ("5", "Trivy Image", "High / Critical = fail"),
    ]
    xs = [.73, 3.16, 5.59, 8.02, 10.45]
    for i, ((num, title, body), x) in enumerate(zip(stages, xs)):
        if i < 4:
            add_arrow(slide, x + 1.9, 3.05, xs[i+1] - .1, 3.05, LIGHT_GRAY, 2)
        add_box(slide, x, 2.13, 1.98, 1.9, WHITE, GREEN if i != 4 else INK)
        icon_circle(slide, num, x + .73, 1.87, GREEN if i != 4 else INK)
        add_text(slide, title, x + .14, 2.63, 1.7, .3, 16, INK, True, PP_ALIGN.CENTER)
        add_text(slide, body, x + .14, 3.18, 1.7, .48, 11, GRAY, False, PP_ALIGN.CENTER)
    add_box(slide, 1.42, 4.76, 10.5, 1.1, INK, INK)
    add_text(slide, "安全門檻", 1.72, 5.03, 1.45, .3, 16, MINT, True)
    add_text(slide, "repository：0 High/Critical、0 misconfiguration、0 Secret", 3.12, 4.94, 4.15, .45, 15, WHITE, True)
    add_text(slide, "image：0 High/Critical、0 Secret", 7.54, 4.94, 3.85, .45, 15, WHITE, True)

    # 13 — results
    slide = new_slide(prs, "目前做到什麼程度：用可重現的結果回答", "Verification", 13)
    metrics = [
        ("69", "種人工核對食物"),
        ("14", "個自動化測試"),
        ("79%", "測試覆蓋率"),
        ("0", "High / Critical 漏洞"),
    ]
    xs = [.76, 3.85, 6.94, 10.03]
    for (value, label), x in zip(metrics, xs):
        add_box(slide, x, 1.9, 2.55, 1.42, WHITE, LIGHT_GRAY)
        add_text(slide, value, x + .15, 2.15, 2.25, .55, 31, GREEN, True, PP_ALIGN.CENTER)
        add_text(slide, label, x + .15, 2.78, 2.25, .25, 12, GRAY, False, PP_ALIGN.CENTER)
    checks = [
        "API 與 Ollama：1/1 Ready",
        "兩個 PVC：Bound",
        "模型下載 Job：Completed",
        "每日摘要 Job：Completed",
        "K8s 內完整 RAG：實測成功",
        "頁碼引用與 API Key：測試覆蓋",
    ]
    add_box(slide, .76, 3.75, 11.82, 2.18, PALE, PALE)
    for i, item in enumerate(checks):
        col = i % 3; row = i // 3
        x = 1.08 + col * 3.82; y = 4.12 + row * .72
        add_text(slide, "✓", x, y, .28, .3, 16, GREEN, True)
        add_text(slide, item, x + .34, y, 3.12, .36, 14, INK, True)

    # 14 — tradeoffs
    slide = new_slide(prs, "我刻意保留的限制，以及下一步如何擴展", "Trade-offs", 14)
    rows = [
        ("SQLite 只開 1 個 API replica", "個人 MVP 簡單可靠", "改 PostgreSQL + pgvector 後再水平擴展"),
        ("精確資料目前 69 種", "人工核對成本較高", "建立資料後台、版本與審核流程"),
        ("單一 API Key", "足夠保護展示環境", "多人使用時換 OAuth / RBAC"),
        ("本機 kind + Ollama", "零 token 成本、資料不外送", "正式環境加入 GPU node 與監控"),
    ]
    add_text(slide, "限制", .82, 1.76, 3.2, .3, 15, GRAY, True)
    add_text(slide, "當下取捨", 4.28, 1.76, 3.2, .3, 15, GRAY, True)
    add_text(slide, "可演進方向", 8.2, 1.76, 3.8, .3, 15, GRAY, True)
    y = 2.18
    for limitation, why, next_step in rows:
        add_box(slide, .72, y, 11.9, .88, WHITE, LIGHT_GRAY)
        add_text(slide, limitation, .92, y + .18, 3.15, .45, 14, INK, True)
        add_text(slide, why, 4.25, y + .18, 3.35, .45, 14, GRAY)
        add_text(slide, next_step, 8.18, y + .18, 4.0, .45, 14, GREEN, True)
        y += 1.03
    add_text(slide, "我沒有為了看起來厲害而過度拆服務；先讓資料正確、流程可驗證，再擴展。", 1.05, 6.45, 11.2, .35, 17, INK, True, PP_ALIGN.CENTER)

    # 15 — roadmap
    slide = new_slide(prs, "下一階段：把工具升級成可持續營運的飲食知識平台", "Roadmap", 15)
    roads = [
        ("Now", "可信 MVP", "RAG、代換、紀錄\n本機 LLM、K8s、CI"),
        ("Next", "資料治理", "食物版本、修訂紀錄\n人工審核與回饋"),
        ("Scale", "可觀測與擴展", "PostgreSQL / pgvector\nmetrics、tracing、GPU"),
        ("Agent", "有邊界的自動化", "依規則產生建議\n送審後才執行動作"),
    ]
    xs = [.76, 3.84, 6.92, 10.0]
    for i, ((tag, title, body), x) in enumerate(zip(roads, xs)):
        if i < 3:
            add_arrow(slide, x + 2.5, 3.45, xs[i+1] - .15, 3.45, LIGHT_GRAY, 2)
        fill = INK if i == 0 else WHITE
        add_box(slide, x, 2.18, 2.55, 2.82, fill, INK if i == 0 else LIGHT_GRAY)
        add_pill(slide, tag, x + .2, 2.42, .82 if tag != "Agent" else 1.02, .36, MINT, GREEN, 10)
        c = WHITE if i == 0 else INK
        c2 = WHITE if i == 0 else GRAY
        add_text(slide, title, x + .2, 3.08, 2.15, .38, 19, c, True)
        add_text(slide, body, x + .2, 3.77, 2.15, .8, 14, c2)
    add_box(slide, 1.52, 5.65, 10.3, .72, PALE, PALE)
    add_text(slide, "Agent 的價值不是無限制自主，而是能根據狀態選擇工具、留下紀錄，並在高風險步驟停下來等人確認。", 1.76, 5.84, 9.82, .34, 15, GREEN, True, PP_ALIGN.CENTER)

    # 16 — closing
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid(); slide.background.fill.fore_color.rgb = INK
    add_text(slide, "WHY THIS PROJECT MATTERS", .78, .78, 6.5, .3, 11, MINT, True, font=MONO)
    add_text(slide, "我想展示的不是我用了多少工具，\n而是我如何讓 AI 可靠地進入一個真實流程。", .78, 1.35, 11.8, 1.55, 34, WHITE, True)
    add_box(slide, .78, 3.43, 3.7, 1.5, RGBColor(28, 55, 43), RGBColor(28, 55, 43))
    add_text(slide, "問題拆解", 1.08, 3.73, 3.1, .35, 19, MINT, True)
    add_text(slide, "AI、規則與資料各司其職", 1.08, 4.24, 3.1, .35, 15, WHITE)
    add_box(slide, 4.82, 3.43, 3.7, 1.5, RGBColor(28, 55, 43), RGBColor(28, 55, 43))
    add_text(slide, "工程落地", 5.12, 3.73, 3.1, .35, 19, MINT, True)
    add_text(slide, "API、K8s、自動化與測試", 5.12, 4.24, 3.1, .35, 15, WHITE)
    add_box(slide, 8.86, 3.43, 3.7, 1.5, RGBColor(28, 55, 43), RGBColor(28, 55, 43))
    add_text(slide, "風險意識", 9.16, 3.73, 3.1, .35, 19, MINT, True)
    add_text(slide, "可追溯、安全掃描、人機協作", 9.16, 4.24, 3.1, .35, 15, WHITE)
    add_text(slide, "NutriFlow AI", .78, 6.28, 5, .5, 25, MINT, True)
    add_text(slide, "THANK YOU", 9.88, 6.34, 2.7, .35, 18, WHITE, True, PP_ALIGN.RIGHT, MONO)

    prs.core_properties.title = "NutriFlow AI｜群聯 AI 賦能工程師二面專案報告"
    prs.core_properties.subject = "可信飲食 RAG、自動化工作流、Kubernetes 與 DevSecOps"
    prs.core_properties.author = "NutriFlow AI"
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
