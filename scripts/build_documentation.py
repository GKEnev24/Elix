"""Build the project documentation (Appendix 1): submission/Elix.docx and submission/Elix.pdf.

    .venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt
    .venv\\Scripts\\python.exe scripts\\build_documentation.py

Both files come from the same CONTENT list. Layout: A4, margins 2 cm left and
right, 1.8 cm top and bottom, Times New Roman 12 pt, line spacing 1.5 (18 pt).
The PDF is made with reportlab using the same fonts and leading; its page count
is the reference and must stay at most 5. Text in square brackets is a
placeholder the authors fill in (see submission/README.md).
"""

from __future__ import annotations

import io
import math
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission" / "Elix.docx"
SHOTS = ROOT / "submission" / "screenshots"
FONT = "Times New Roman"
MAX_PAGES = 5

SCREENSHOTS = [
    ("03-dashboard.png", "Табло с „3 малки стъпки“"),
    ("04-mood-calendar.png", "Календар с лица по дни"),
    ("05-mood-map.png", "Карта на настроението"),
    ("06-statistics.png", "Прогноза и прозрения"),
    ("13-safety-plan.png", "План за безопасност"),
    ("10-phone-dashboard.png", "Изглед на телефон"),
]

# ----------------------------------------------------------------- content

CONTENT: list[tuple] = [
    ("title", "Elix – емоционална осъзнатост с изкуствен интелект"),
    ("subtitle", "Категория „Софтуерно приложение“ · Бургас, 2026"),
    ("field", "Тема: ", "Elix – уеб приложение за проследяване на настроението и емоциите на ученици с локален "
                        "модел за анализ на текст."),
    ("field", "Автори: ", "Галин Енев, 10 клас, и Мария Павлова, 10 клас, ПГКПИ, гр. Бургас. "
                          "Контакт: GKEnev24@codingburgas.bg."),
    ("field", "Ръководител: ", "Росица Бъндева, ПГКПИ, гр. Бургас"),
    ("field", "Изходен код: ", "https://github.com/GKEnev24/Elix (GNU GPL v3)."),
    ("heading", "Резюме", 13),
    ("para", "Много ученици усещат стрес или униние, но трудно казват защо и не забелязват какво се повтаря. "
             "В Elix ученикът отбелязва настроението и емоциите си с едно докосване, а в „Анализ“ може да опише "
             "ситуация на български или английски. Локален езиков модел посочва емоциите и тяхната сила, вероятните "
             "причини и 2–3 малки стъпки. Календарът показва всеки ден с лице и цвят на настроението, а картата на настроението и "
             "прогнозата – какво се повтаря. Личният план за безопасност е готов за трудните моменти. "
             "Приложението е инструмент за самонаблюдение, не психолог, и никога не поставя диагнози."),
    ("heading", "Цели", 12),
    ("bullets", [
        ("Осъзнатост: ", "да помогне на ученика да назове емоциите си и да види какво ги съпровожда."),
        ("Закономерности: ", "карта на настроението, сравнения по дни, сън и училищно натоварване, винаги с "
                             "броя дни и като връзка, а не като причина."),
        ("Поверителност: ", "анализът се прави само на компютъра на потребителя; без съгласие нищо не "
                            "стига до модела; данните могат да се изтеглят или изтрият."),
        ("Безопасност: ", "при тревожен текст вместо съвети се показват телефоните 116 111 и 112 и личният "
                          "план за безопасност (по модела на Stanley и Brown)."),
        ("Лесно за всеки: ", "малко за попълване, кратки текстове и ясна следваща стъпка, включително за "
                             "ученици с ADD/ADHD."),
    ]),
    ("heading", "Етапи на разработка", 12),
    ("bullets", [
        ("1. Прототип: ", "дневник и анализ с Next.js и SQLite, за да проверим идеята."),
        ("2. Нова основа: ", "Flask и PostgreSQL заради по-ясна структура, сигурност и работа с много "
                             "потребители."),
        ("3. Функции: ", "профили, отметки за настроението, AI анализ и чат, календар, статистика, карта на "
                         "настроението, експерименти, училищни събития, известия, план за безопасност."),
        ("4. Скорост и сигурност: ", "страници от сървъра, компресия, ограничения на опитите, CSRF защита, "
                                     "HTTPS, PIN заключване, инсталиране като приложение."),
        ("5. Проверка: ", "близо 600 автоматични теста на SQLite и PostgreSQL, на двата езика, и "
                          "натоварващ тест на сървъра."),
        ("6. Публикуване: ", "виртуална машина в Microsoft Azure; моделът работи на компютър с видеокарта и "
                             "е свързан през криптиран SSH тунел."),
    ]),
    ("heading", "Сложност", 12),
    ("para", "Най-трудно беше моделът да работи надеждно и бързо на обикновен компютър: отговорът се проверява "
             "по схема, неизвестните емоции се отхвърлят, при грешка записът се запазва и анализът може да се "
             "повтори, а страниците никога не чакат модела – показват запазен резултат. Друга трудност бяха "
             "честните статистики: всяко сравнение посочва броя дни и под 4 дни на група казва, че данните не "
             "стигат. Трябваше и строга поверителност: всяка заявка е ограничена до данните на собственика, а "
             "при достъп от интернет са нужни HTTPS, защитени бисквитки и защита от отгатване на пароли."),
    ("heading", "Архитектура", 12),
    ("para", "Браузърът получава готови страници от Flask (шаблони Jinja2), а промените минават през JSON API. "
             "Flask чете и пише в PostgreSQL чрез SQLAlchemy и пита модела Gemma 3 4B през Ollama – на същия "
             "компютър или през SSH тунел до компютър с видеокарта. Caddy осигурява HTTPS (фиг. 1). Текст на "
             "другия език се превежда от същия локален модел, без да напуска системата."),
    ("diagram", "Фиг. 1. Части на системата и връзките между тях"),
    ("heading", "Избор на технологии", 12),
    ("bullets", [
        ("Python и Flask: ", "лесни за четене, с готови разширения за вход, CSRF и ограничения на опитите."),
        ("PostgreSQL и SQLAlchemy: ", "надеждна база с ограничения и индекси; миграции с Alembic."),
        ("Jinja2, HTML, CSS, JavaScript: ", "страници от сървъра без компилиране; бързо първо зареждане; "
                                            "Chart.js за графиките."),
        ("Ollama и Gemma 3 4B: ", "модел, който работи локално и разбира български; записите не напускат "
                                  "компютъра."),
        ("pydantic: ", "проверка на всяка заявка и на всеки отговор на модела."),
        ("waitress и Caddy: ", "сървър за production и автоматичен HTTPS; хостинг в Microsoft Azure."),
        ("pytest: ", "автоматични тестове, включително че един потребител не вижда данните на друг."),
    ]),
    ("heading", "Стартиране", 12),
    ("para", "Нужни са Python 3.12+, PostgreSQL и Ollama. Стъпки: python -m venv .venv; "
             "pip install -r requirements.txt; копиране на .env.example като .env; flask db upgrade; "
             "flask seed --jury; ollama pull gemma3:4b; python serve.py. Подробни инструкции, включително "
             "HTTPS и профили за журито, има в README.md и в папката submission/deployment."),
    ("heading", "Заключение", 12),
    ("para", "Elix показва, че AI може да помага на ученици да разбират емоциите си, без личните им записи да "
             "напускат компютъра. Приложението работи на два езика, на телефон и компютър, и представя "
             "резултатите честно – като възможна връзка, а не като диагноза. Следващи стъпки: проверка с повече "
             "ученици, планиране на изпитния период, игра за „речник на емоциите“ и анонимни обобщения за "
             "училищния психолог само със съгласие на учениците."),
    ("heading", "Интерфейс", 12),
    ("shots",),
]

# ----------------------------------------------------------------- pictures


def _font(size: int):
    for name in ("C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


DIAGRAM_SIZE = (2200, 900)
DIAGRAM_WIDTH_CM = 15.5


def architecture_diagram() -> io.BytesIO:
    """Four boxes with room around them: browser, Flask, PostgreSQL and the local model."""
    img = Image.new("RGB", DIAGRAM_SIZE, "white")
    d = ImageDraw.Draw(img)
    big, small = _font(52), _font(40)
    w, h = 580, 250
    boxes = {
        "browser": ((40, 325), "Браузър / телефон", "HTML, CSS, JavaScript\n(като приложение)"),
        "flask": ((810, 325), "Flask (waitress)", "страници и JSON API,\nвход, CSRF, лимити"),
        "db": ((1580, 40), "PostgreSQL", "записи и статистика\n(SQLAlchemy)"),
        "model": ((1580, 610), "Ollama: Gemma 3 4B", "анализ, чат, обобщения\n(само на компютъра)"),
    }
    for (x, y), name, desc in boxes.values():
        d.rounded_rectangle([x, y, x + w, y + h], radius=28, outline="black", width=5)
        d.text((x + 34, y + 30), name, font=big, fill="black")
        d.multiline_text((x + 34, y + 118), desc, font=small, fill="black", spacing=10)

    def arrow(x1, y1, x2, y2, both=False):
        d.line([x1, y1, x2, y2], fill="black", width=5)
        for (ax, ay, bx, by) in ([(x1, y1, x2, y2)] + ([(x2, y2, x1, y1)] if both else [])):
            angle = math.atan2(by - ay, bx - ax)
            for side in (-0.42, 0.42):
                d.line([bx, by, bx - 32 * math.cos(angle + side), by - 32 * math.sin(angle + side)],
                       fill="black", width=5)

    def label(text, cx, cy):
        box = d.textbbox((0, 0), text, font=small)
        tw, th = box[2] - box[0], box[3] - box[1]
        d.text((cx - tw / 2, cy - th / 2), text, font=small, fill="black")

    # browser <-> Flask, label above the line
    arrow(620, 450, 810, 450, both=True)
    label("HTTPS", 715, 400)
    # Flask -> PostgreSQL and Flask -> model, labels beside the lines, away from the boxes
    arrow(1390, 390, 1580, 200, both=True)
    label("SQL", 1440, 270)
    arrow(1390, 510, 1580, 700, both=True)
    label("HTTP", 1440, 630)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf


def screenshot(name: str) -> io.BytesIO:
    """The top of a full-page capture, small and compressed."""
    img = Image.open(SHOTS / name).convert("RGB")
    w, h = img.size
    phone = w < 1000  # desktop captures are 1280 px wide, phone ones 780 px; both can be tall
    img = img.crop((0, 0, w, min(h, int(w * 1.6) if phone else int(w * 0.625))))
    img.thumbnail((900, 900))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=78, optimize=True)
    buf.seek(0)
    return buf


SHOT_WIDTH_CM = 8.0
COLS = 2


def shot_size_cm(name: str) -> tuple[float, float]:
    w, h = Image.open(screenshot(name)).size
    height = SHOT_WIDTH_CM * 0.625  # every picture as tall as a desktop one
    return height * w / h, height


def available_shots() -> list[tuple[str, str]]:
    return [(n, c) for n, c in SCREENSHOTS if (SHOTS / n).exists()]


# ----------------------------------------------------------------- docx


def set_font(run, size: float = 12, bold: bool = False, italic: bool = False) -> None:
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), FONT)


def spacing(paragraph, before: float = 0, after: float = 3, single: bool = False) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE if single else WD_LINE_SPACING.ONE_POINT_FIVE
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)


def build_docx() -> Path:
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin = section.bottom_margin = Cm(1.8)
    doc.styles["Normal"].font.name = FONT
    doc.styles["Normal"].font.size = Pt(12)

    for block in CONTENT:
        kind = block[0]
        if kind in ("title", "subtitle"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            spacing(p, after=2 if kind == "title" else 4)
            set_font(p.add_run(block[1]), size=14 if kind == "title" else 12,
                     bold=kind == "title", italic=kind == "subtitle")
        elif kind in ("field", "para"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            spacing(p)
            if kind == "field":
                set_font(p.add_run(block[1]), bold=True)
                set_font(p.add_run(block[2]))
            else:
                set_font(p.add_run(block[1]))
        elif kind == "heading":
            p = doc.add_paragraph()
            spacing(p, before=4, after=2)
            p.paragraph_format.keep_with_next = True
            set_font(p.add_run(block[1]), size=block[2], bold=True)
        elif kind == "bullets":
            for lead, text in block[1]:
                p = doc.add_paragraph(style="List Bullet")
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                spacing(p, after=0)
                set_font(p.add_run(lead), bold=True)
                set_font(p.add_run(text))
        elif kind == "diagram":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            spacing(p, after=0, single=True)
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(architecture_diagram(), width=Cm(DIAGRAM_WIDTH_CM))
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            spacing(cap, after=3, single=True)
            set_font(cap.add_run(block[1]), size=10, italic=True)
        elif kind == "shots":
            shots = available_shots()
            cols = COLS
            rows = (len(shots) + cols - 1) // cols
            table = doc.add_table(rows=rows * 2, cols=cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, (name, caption) in enumerate(shots):
                r, c = divmod(i, cols)
                p = table.cell(r * 2, c).paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                spacing(p, after=0, single=True)
                width, height = shot_size_cm(name)
                p.add_run().add_picture(screenshot(name), width=Cm(width), height=Cm(height))
                cap = table.cell(r * 2 + 1, c).paragraphs[0]
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                spacing(cap, after=2, single=True)
                set_font(cap.add_run(f"Фиг. {i + 2}. {caption}"), size=10, italic=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


# ----------------------------------------------------------------- pdf


def build_pdf() -> tuple[Path, int]:
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image as RLImage
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Table, TableStyle

    fonts = Path("C:/Windows/Fonts")
    files = (("TNR", "times.ttf"), ("TNR-B", "timesbd.ttf"), ("TNR-I", "timesi.ttf"), ("TNR-BI", "timesbi.ttf"))
    if not (fonts / "times.ttf").exists():  # Linux: same letter widths, so the same page count
        fonts = Path("/usr/share/fonts/truetype/liberation")
        files = (("TNR", "LiberationSerif-Regular.ttf"), ("TNR-B", "LiberationSerif-Bold.ttf"),
                 ("TNR-I", "LiberationSerif-Italic.ttf"), ("TNR-BI", "LiberationSerif-BoldItalic.ttf"))
    for name, file in files:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

    body = ParagraphStyle("body", fontName="TNR", fontSize=12, leading=18, alignment=TA_JUSTIFY, spaceAfter=3)
    title = ParagraphStyle("title", parent=body, fontName="TNR-B", fontSize=14, leading=21, alignment=TA_CENTER, spaceAfter=2)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="TNR-I", alignment=TA_CENTER, spaceAfter=4)
    caption = ParagraphStyle("caption", parent=body, fontName="TNR-I", fontSize=10, leading=12, alignment=TA_CENTER, spaceAfter=3)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=0.63 * cm, bulletIndent=0.1 * cm, spaceAfter=0)

    def heading(size):
        return ParagraphStyle(f"h{size}", parent=body, fontName="TNR-B", fontSize=size, leading=size * 1.5,
                              spaceBefore=4, spaceAfter=2, alignment=TA_LEFT, keepWithNext=True)

    def esc(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = []
    for block in CONTENT:
        kind = block[0]
        if kind == "title":
            story.append(Paragraph(esc(block[1]), title))
        elif kind == "subtitle":
            story.append(Paragraph(esc(block[1]), subtitle))
        elif kind == "field":
            story.append(Paragraph(f"<b>{esc(block[1])}</b>{esc(block[2])}", body))
        elif kind == "heading":
            story.append(Paragraph(esc(block[1]), heading(block[2])))
        elif kind == "para":
            story.append(Paragraph(esc(block[1]), body))
        elif kind == "bullets":
            for lead, text in block[1]:
                story.append(Paragraph(f"<b>{esc(lead)}</b>{esc(text)}", bullet, bulletText="•"))
        elif kind == "diagram":
            w, h = DIAGRAM_SIZE
            img = RLImage(architecture_diagram(), width=DIAGRAM_WIDTH_CM * cm, height=DIAGRAM_WIDTH_CM * cm * h / w)
            story.append(KeepTogether([img, Paragraph(esc(block[1]), caption)]))
        elif kind == "shots":
            rows, row, caps = [], [], []
            for i, (name, cap) in enumerate(available_shots()):
                width, height = shot_size_cm(name)
                row.append(RLImage(screenshot(name), width=width * cm, height=height * cm))
                caps.append(Paragraph(esc(f"Фиг. {i + 2}. {cap}"), caption))
                if len(row) == COLS:
                    rows += [row, caps]
                    row, caps = [], []
            if row:
                rows += [row + [""] * (COLS - len(row)), caps + [""] * (COLS - len(caps))]
            grid = Table(rows, colWidths=[8.4 * cm] * COLS)
            grid.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]))
            story.append(grid)

    pdf = OUT.with_suffix(".pdf")
    seen = {"pages": 0}

    def count(canvas, doc_):
        seen["pages"] = doc_.page

    doc = SimpleDocTemplate(str(pdf), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm, title="Elix", author="Elix")
    doc.build(story, onFirstPage=count, onLaterPages=count)
    return pdf, seen["pages"]


if __name__ == "__main__":
    print(f"wrote {build_docx().relative_to(ROOT)}")
    pdf, pages = build_pdf()
    print(f"wrote {pdf.relative_to(ROOT)}: {pages} pages (limit {MAX_PAGES})")
    if pages > MAX_PAGES:
        raise SystemExit("over the page limit: shorten the text or the pictures")
