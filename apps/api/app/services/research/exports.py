from io import BytesIO
from xml.sax.saxutils import escape


def markdown(report) -> str:
    data = report.content
    lines = [
        f"# {data['title']}",
        f"\n{data['question']}",
        f"\nGenerated: {report.created_at.isoformat()} UTC",
        f"Model: {data['model']}",
        "\n## Findings",
    ]
    for finding in data["findings"]:
        lines.append(f"- {finding['text']} " + " ".join(f"[{c}]" for c in finding["evidence_ids"]))
    for snapshot in data["financials"]:
        lines.extend(
            [
                f"\n## {snapshot['company']['ticker']}: annual financial evidence",
                "| Fiscal year | Period end | Metric | Value | Unit |",
                "|---|---|---|---|---|",
            ]
        )
        for p in snapshot["periods"]:
            for metric, v in p["values"].items():
                lines.append(
                    f"| {p['fiscal_year']} | {p['period_end']} | {metric} | "
                    f"{v['value']} | {v['unit']} |"
                )
    if data.get("comparison"):
        lines.extend(
            [
                "\n## Deterministic period comparisons",
                "| Company | Start | End | Revenue change (%) | Operating margin stddev (points) |",
                "|---|---|---|---|---|",
            ]
        )
        for row in data["comparison"]:
            growth = row.get("revenue_change_percent")
            stability = row.get("operating_margin_stddev_points")
            lines.append(
                f"| {row['ticker']} | {row['start']} | {row['end']} | "
                f"{growth if growth is not None else 'Unavailable'} | "
                f"{stability if stability is not None else 'Unavailable'} |"
            )
    lines.append("\n## Limitations")
    lines += ["- " + s for s in data["limitations"]]
    lines.append("\n## Evidence and sources")
    for e in data["evidence"]:
        lines.append(f"\n### {e['id']}\n{e['text']}\n")
        if e.get("url"):
            lines.append(e["url"])
        if e.get("value"):
            lines.append("Provenance: " + str(e["value"]["provenance"]))
    lines.append("\nFor financial research and education; not personalized investment advice.")
    return "\n".join(lines)


def pdf(report) -> bytes:
    from decimal import Decimal

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    output = BytesIO()
    styles = getSampleStyleSheet()
    data = report.content
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 13
    styles["Heading1"].textColor = colors.HexColor("#196d61")
    story = []

    def paragraph(value, style="BodyText"):
        printable = str(value).translate(
            {0x2010: "-", 0x2011: "-", 0x202F: " ", 0x00A0: " ", 0x2212: "-"}
        )
        story.append(Paragraph(escape(printable), styles[style]))
        story.append(Spacer(1, 7))

    paragraph(data["title"], "Heading1")
    paragraph(data["question"])
    paragraph(f"Generated {report.created_at.isoformat()} UTC · Model {data['model']}")
    paragraph("Findings and interpretation", "Heading2")
    for finding in data["findings"]:
        paragraph(finding["text"])
        paragraph("Evidence: " + ", ".join(finding["evidence_ids"]))
    for snapshot in data["financials"]:
        paragraph(snapshot["company"]["ticker"] + " · Annual financial evidence", "Heading2")
        periods = snapshot["periods"]
        keys = list(dict.fromkeys(k for p in periods for k in p["values"]))
        rows = [["Metric"] + [f"FY {p['fiscal_year']}\n{p['period_end']}" for p in periods]]
        for key in keys:
            cells = [key.replace("_", " ").capitalize()]
            for p in periods:
                value = p["values"].get(key)
                cells.append(
                    (
                        f"{Decimal(value['value']):,.2f}"
                        + (" %" if value["unit"] == "percent" else " USD")
                    )
                    if value
                    else "Unavailable"
                )
            rows.append(cells)
        if periods:
            # Wrapped cells keep large reported monetary amounts readable at five fiscal years.
            table = Table(
                [
                    [
                        Paragraph(escape(str(c)).replace("\n", "<br/>"), styles["BodyText"])
                        for c in row
                    ]
                    for row in rows
                ],
                colWidths=[140] + [375 / len(periods)] * len(periods),
                repeatRows=1,
                hAlign="LEFT",
            )
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4e9")),
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#dfe8d8")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, 15))
    if data.get("comparison"):
        paragraph("Deterministic period comparisons", "Heading2")
        for row in data["comparison"]:
            paragraph(f"{row['ticker']} · {row['start']} to {row['end']}")
            for label, key, unit in [
                ("Revenue change", "revenue_change_percent", "%"),
                ("Operating margin standard deviation", "operating_margin_stddev_points", "points"),
            ]:
                value = row.get(key)
                paragraph(
                    label
                    + ": "
                    + (f"{Decimal(value):,.4f} {unit}" if value is not None else "Unavailable")
                )
    paragraph("Coverage and limitations", "Heading2")
    for limitation in data["limitations"]:
        paragraph(limitation)
    paragraph("Evidence and original sources", "Heading2")
    for e in data["evidence"]:
        paragraph(e["id"], "Heading3")
        paragraph(e["text"])
        if e.get("section"):
            paragraph(e["section"] + " · " + e.get("location", ""))
        if e.get("url"):
            paragraph(e["url"])
        if e.get("value"):
            paragraph("Provenance: " + str(e["value"]["provenance"]))
    paragraph("For research and education. Not personalized investment advice.")
    SimpleDocTemplate(
        output, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    ).build(story)
    return output.getvalue()
