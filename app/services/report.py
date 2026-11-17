"""The personal progress report as a PDF (reportlab, charts drawn with reportlab graphics)."""

from __future__ import annotations

import io
import os
from datetime import date
from pathlib import Path

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ACCENT = colors.HexColor("#5b55d6")
INK = colors.HexColor("#25234a")
MUTED = colors.HexColor("#55537a")

# a font with Cyrillic letters; the first one found is used
FONT_CANDIDATES = [
    os.environ.get("PDF_FONT", ""),
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]

TEXTS = {
    "bg": {
        "title": "Elix: отчет за напредъка",
        "period": "Период: {first} – {last}",
        "for": "За: {name}",
        "overview": "Обобщение",
        "journal": "Записи в дневника",
        "checkins": "Отбелязвания на настроение",
        "avg_mood": "Средно настроение (от −2 до +2)",
        "streak": "Поредни дни със запис",
        "emotions": "Най-чести емоции",
        "emotion": "Емоция",
        "times": "Пъти",
        "intensity": "Средна сила (1–5)",
        "weekdays": "Настроение по дни от седмицата",
        "trend": "Настроение по седмици",
        "triggers": "С какво е свързано",
        "trigger": "Тема",
        "links": "Връзки между дейности и настроение",
        "factor": "Фактор",
        "association": "Връзка",
        "none_yet": "Още няма достатъчно данни.",
        "weekday_names": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"],
        "strength": {"none": "няма ясна", "weak": "слаба", "moderate": "умерена", "strong": "силна"},
        "direction": {"positive": "заедно нагоре", "negative": "в обратни посоки", "none": ""},
        "note": "Това са връзки в записаното, не причини. Elix е инструмент за самонаблюдение, "
        "не е психолог и не поставя диагнози. Ако ти е трудно, говори с възрастен, на когото имаш "
        "доверие, или се обади на 116 111 (безплатно, денонощно). При опасност: 112.",
    },
    "en": {
        "title": "Elix: progress report",
        "period": "Period: {first} – {last}",
        "for": "For: {name}",
        "overview": "Overview",
        "journal": "Journal entries",
        "checkins": "Mood check-ins",
        "avg_mood": "Average mood (−2 to +2)",
        "streak": "Days in a row with an entry",
        "emotions": "Most frequent emotions",
        "emotion": "Emotion",
        "times": "Times",
        "intensity": "Average intensity (1–5)",
        "weekdays": "Mood by weekday",
        "trend": "Mood week by week",
        "triggers": "What it is linked to",
        "trigger": "Topic",
        "links": "Activities and mood",
        "factor": "Factor",
        "association": "Association",
        "none_yet": "Not enough data yet.",
        "weekday_names": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "strength": {"none": "no clear", "weak": "weak", "moderate": "moderate", "strong": "strong"},
        "direction": {"positive": "move together", "negative": "move in opposite ways", "none": ""},
        "note": "These are associations in what you recorded, not causes. Elix is a tool for "
        "self-observation; it is not a psychologist and does not give a diagnosis. If things feel "
        "hard, talk to an adult you trust or call 116 111 (free, 24/7). In danger: 112.",
    },
}


def _font() -> tuple[str, bool]:
    """(font name, has Cyrillic)."""
    if "ElixSans" in pdfmetrics.getRegisteredFontNames():
        return "ElixSans", True
    for candidate in FONT_CANDIDATES:
        if candidate and Path(candidate).is_file():
            try:
                pdfmetrics.registerFont(TTFont("ElixSans", candidate))
                return "ElixSans", True
            except Exception:  # a broken font file: try the next one
                continue
    return "Helvetica", False


def _label(key: str, kind: str, locale: str) -> str:
    """Translated name of an emotion, trigger or factor key."""
    try:
        from app.i18n import t

        text = t(f"emotions.{kind}.{key}", locale=locale)
        return key if text == f"emotions.{kind}.{key}" else text
    except ImportError:
        return key


def _table(rows: list[list], font: str, widths: list[float]) -> Table:
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), font, 10),
                ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#d5d3ee")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f5ff")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _bar_chart(labels: list[str], values: list[float], font: str) -> Drawing:
    drawing = Drawing(170 * mm, 55 * mm)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 12 * mm, 8 * mm, 150 * mm, 42 * mm
    chart.data = [values]
    chart.valueAxis.valueMin, chart.valueAxis.valueMax, chart.valueAxis.valueStep = -2, 2, 1
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = font
    chart.valueAxis.labels.fontName = font
    chart.bars[0].fillColor = ACCENT
    chart.bars[0].strokeColor = None
    drawing.add(chart)
    return drawing


def _line_chart(labels: list[str], values: list[float], font: str) -> Drawing:
    drawing = Drawing(170 * mm, 55 * mm)
    chart = HorizontalLineChart()
    chart.x, chart.y, chart.width, chart.height = 12 * mm, 8 * mm, 150 * mm, 42 * mm
    chart.data = [values]
    chart.valueAxis.valueMin, chart.valueAxis.valueMax, chart.valueAxis.valueStep = -2, 2, 1
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = font
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontName = font
    chart.lines[0].strokeColor = ACCENT
    chart.lines[0].strokeWidth = 2
    drawing.add(chart)
    return drawing


def build_pdf(data: dict, locale: str) -> bytes:
    """`data` holds: name, first, last, journal, checkins, avg_mood, streak,
    emotions [(key, count, avg_intensity)], weekdays [avg per weekday, 0 = Monday],
    weeks [(date, avg)], triggers [(key, count, avg_mood)], correlations [(factor, r, strength, direction)].
    """
    font, cyrillic = _font()
    if not cyrillic:
        locale = "en"  # without a Cyrillic font the Bulgarian text would not print
    tx = TEXTS.get(locale, TEXTS["en"])

    styles = {
        "title": ParagraphStyle("title", fontName=font, fontSize=20, leading=24, textColor=INK, spaceAfter=4),
        "h2": ParagraphStyle("h2", fontName=font, fontSize=13, leading=16, textColor=ACCENT, spaceBefore=10, spaceAfter=6),
        "body": ParagraphStyle("body", fontName=font, fontSize=10, leading=14, textColor=INK),
        "muted": ParagraphStyle("muted", fontName=font, fontSize=9, leading=12, textColor=MUTED),
    }
    first: date = data["first"]
    last: date = data["last"]
    story = [
        Paragraph(tx["title"], styles["title"]),
        Paragraph(tx["period"].format(first=first.strftime("%d.%m.%Y"), last=last.strftime("%d.%m.%Y")), styles["muted"]),
        Paragraph(tx["for"].format(name=data["name"]), styles["muted"]),
        Spacer(1, 6),
        Paragraph(tx["overview"], styles["h2"]),
        _table(
            [
                [tx["overview"], ""],
                [tx["journal"], str(data["journal"])],
                [tx["checkins"], str(data["checkins"])],
                [tx["avg_mood"], "—" if data["avg_mood"] is None else f"{data['avg_mood']:+.2f}"],
                [tx["streak"], str(data["streak"])],
            ],
            font,
            [110 * mm, 50 * mm],
        ),
    ]

    story.append(Paragraph(tx["emotions"], styles["h2"]))
    if data["emotions"]:
        rows = [[tx["emotion"], tx["times"], tx["intensity"]]]
        rows += [[_label(k, "emotion", locale) if not k.startswith("custom:") else data["custom_names"].get(k, k), str(c), f"{i:.1f}"] for k, c, i in data["emotions"][:8]]
        story.append(_table(rows, font, [80 * mm, 30 * mm, 50 * mm]))
    else:
        story.append(Paragraph(tx["none_yet"], styles["body"]))

    story.append(Paragraph(tx["weekdays"], styles["h2"]))
    story.append(_bar_chart(tx["weekday_names"], data["weekdays"], font))

    if len(data["weeks"]) >= 2:
        story.append(Paragraph(tx["trend"], styles["h2"]))
        story.append(_line_chart([d.strftime("%d.%m") for d, _ in data["weeks"]], [v for _, v in data["weeks"]], font))

    if data["triggers"]:
        story.append(Paragraph(tx["triggers"], styles["h2"]))
        rows = [[tx["trigger"], tx["times"], tx["avg_mood"]]]
        rows += [[_label(k, "trigger", locale), str(c), f"{m:+.2f}"] for k, c, m in data["triggers"][:8]]
        story.append(_table(rows, font, [70 * mm, 30 * mm, 60 * mm]))

    known = [c for c in data["correlations"] if c[2] != "none"]
    if known:
        story.append(Paragraph(tx["links"], styles["h2"]))
        rows = [[tx["factor"], tx["association"], "r"]]
        rows += [
            [_label(f, "factor", locale), f"{tx['strength'][s]}, {tx['direction'][d]}".strip(", "), f"{r:+.2f}"]
            for f, r, s, d in known
        ]
        story.append(_table(rows, font, [60 * mm, 75 * mm, 25 * mm]))

    story += [Spacer(1, 10), Paragraph(tx["note"], styles["muted"])]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=tx["title"], author="Elix",
    )
    doc.build(story)
    return buffer.getvalue()
