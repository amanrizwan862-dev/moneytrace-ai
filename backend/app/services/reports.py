import csv
import io
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
from sqlalchemy import func, select

from app.database.models import AccountResult, InvestigationCase, Transaction, TransactionResult
from app.services.workspace_data import DateRange, account_currency_totals, require_completed, transaction_rows


TITLES = {
    "transactions": "Transaction Analysis Report",
    "accounts": "Suspicious Account Report",
    "network": "Network Investigation Report",
    "investigation": "AI Investigation Summary",
    "quality": "Dataset Quality Report",
    "evaluation": "Model Evaluation Report",
}
DISCLAIMER = "Screening findings help prioritize human investigation. A risk score does not establish wrongdoing."


@dataclass
class ReportData:
    title: str
    dataset: str
    generated: str
    run: str
    headers: list[str]
    rows: list[list]
    notes: list[str] = field(default_factory=list)


def build_report_data(session, dataset, run, kind, case_id, limit, *, case=None):
    notes = ["Synthetic demo data. The records and labels are fictional."] if dataset.demo_key else []
    run_id = run.id if run else "Unavailable"
    if kind == "transactions":
        run = require_completed(run)
        query = transaction_rows(dataset.id, run.id, DateRange())
        total = session.scalar(select(func.count()).select_from(query.with_only_columns(Transaction.id).subquery()))
        rows = [
            [row.transaction_id or f"Row {row.source_row}", row.timestamp, row.sender_account, row.receiver_account,
             row.amount, row.currency or "Unspecified", score.risk_score, score.risk_band,
             "; ".join(f"{item['code']}: {item['explanation']}" for item in score.evidence)]
            for row, score in session.execute(query.order_by(TransactionResult.risk_score.desc(), Transaction.id).limit(limit))
        ]
        headers = ["Transaction", "UTC timestamp", "Sender", "Receiver", "Amount", "Currency", "Risk", "Band", "Evidence"]
        notes.append(f"Showing {len(rows):,} of {total:,} scored transactions, ordered by highest risk.")
    elif kind == "accounts":
        run = require_completed(run)
        conditions = AccountResult.run_id == run.id
        accounts = session.scalars(select(AccountResult).where(conditions)
            .order_by(AccountResult.score.desc(), AccountResult.account_identifier).limit(limit)).all()
        total = session.scalar(select(func.count(AccountResult.id)).where(conditions))
        volumes = account_currency_totals(session, dataset.id, [account.account_identifier for account in accounts])
        headers = ["Account", "Transfers", "Flagged", "Risk", "Band", "Currency", "Incoming", "Outgoing", "Average"]
        rows = [
            [account.account_identifier, account.transaction_count, account.flagged_count, account.score, account.category,
             values["currency"], values["incoming"], values["outgoing"], values["average"]]
            for account in accounts for values in volumes.get(account.account_identifier, ())
        ]
        notes.append(f"Showing {len(accounts):,} of {total:,} accounts, with a row for each currency.")
    elif kind == "network":
        run = require_completed(run)
        graph = run.summary["graph"]
        headers = ["Source record", "UTC timestamp", "Sender", "Receiver", "Currency", "Amount", "Network evidence"]
        rows = []
        for row, outcome in session.execute(
            transaction_rows(dataset.id, run.id, DateRange()).order_by(TransactionResult.risk_score.desc(), Transaction.id)
        ):
            evidence = [item for item in outcome.evidence if item["code"] in {"circular_flow", "rapid_movement", "high_connectivity"}]
            if evidence and len(rows) < limit:
                rows.append([row.transaction_id or f"Row {row.source_row}", row.timestamp, row.sender_account,
                             row.receiver_account, row.currency or "Unspecified", row.amount,
                             "; ".join(f"{item['code']}: {item['explanation']}" for item in evidence)])
            if len(rows) >= limit:
                break
        notes.append(f"{graph['account_count']} accounts and {graph['edge_count']} transfers across {graph['weak_components']} connected groups.")
        notes.append(f"{graph['cyclic_components']} connected components contain directed cycles. Listing up to {limit:,} source records with network evidence.")
    elif kind == "investigation":
        if case is None:
            case = session.scalar(select(InvestigationCase).where(
                InvestigationCase.dataset_id == dataset.id, InvestigationCase.id == case_id,
            ))
        if case is None:
            raise LookupError("Select a saved investigation case for this dataset.")
        run_id = case.run_id
        headers = ["Evidence", "Method", "Accounts", "Related record IDs", "Finding"]
        rows = [
            [item["id"], item["method"], ", ".join(item["accounts"]),
             ", ".join(map(str, item["transaction_ids"])), item["explanation"]]
            for item in case.findings["evidence"]
        ]
        notes.extend([case.title, case.report["summary"]])
        source = "Gemini-assisted review guidance" if case.report["source"] == "gemini" else "Local evidence-based review guidance"
        notes.extend(f"{source} ({item['evidence_id']}): {item['text']}" for item in case.report["interpretations"])
    elif kind == "quality":
        quality = dataset.processing_summary
        if quality is None:
            raise LookupError("Import this dataset before generating a quality report.")
        headers = ["Source row", "Exclusion reasons"]
        rows = [[item["row"], "; ".join(item["reasons"])] for item in (dataset.row_issues or [])[:limit]]
        notes.extend([
            f"{quality['total_rows']} source rows, {quality['valid_rows']} valid and {quality['excluded_rows']} excluded.",
            f"Showing {len(rows):,} of {quality['excluded_rows']:,} excluded source rows.",
        ])
    else:
        run = require_completed(run)
        evaluation = run.summary["evaluation"]
        headers = ["Method", "Accuracy", "Precision", "Recall", "F1", "False positive rate", "False negative rate", "TN / FP / FN / TP"]
        rows = []
        if evaluation["available"]:
            for method, measures in evaluation["methods"].items():
                rows.append([
                    method,
                    *(f"{measures[key]:.2%}" for key in (
                        "accuracy", "precision", "recall", "f1", "false_positive_rate", "false_negative_rate",
                    )),
                    " / ".join(str(value) for line in measures["confusion_matrix"] for value in line),
                ])
            notes.append(f"Chronological evaluation: {evaluation['training_rows']} earlier rows and {evaluation['labeled_holdout_rows']} labeled holdout rows.")
            review = evaluation.get("ai_review")
            if review and "budget" in review:
                baseline, candidate = review["baseline"], review["candidate"]
                notes.append(
                    f"AI review comparison for the top {review['budget']:,} labeled transfers: "
                    f"Hybrid identified {baseline['true_positives']:,}, blended ranking identified {candidate['true_positives']:,}."
                )
        else:
            notes.append(evaluation["reason"])
    if not rows:
        notes.append("There were no detail rows for this report.")
    return ReportData(TITLES[kind], dataset.filename, datetime.now(UTC).isoformat(timespec="seconds"),
                      run_id, headers, rows, notes)


def safe_csv_cell(value):
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


def render_csv(data):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    metadata = [
        ["Report", data.title], ["Dataset", data.dataset], ["Generated (UTC)", data.generated],
        ["Analysis run", data.run], ["Purpose", DISCLAIMER], *[["Note", note] for note in data.notes],
    ]
    for row in (*metadata, [], data.headers, *data.rows):
        writer.writerow([safe_csv_cell(cell) for cell in row])
    return buffer.getvalue().encode("utf-8-sig")


def render_pdf(data):
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A4), title=data.title, author="MoneyTrace AI",
        leftMargin=14 * mm, rightMargin=14 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    small = ParagraphStyle("ReportCell", fontName="Helvetica", fontSize=8, leading=10, alignment=TA_LEFT, splitLongWords=True)
    heading = ParagraphStyle("ReportHeader", parent=small, fontName="Helvetica-Bold", textColor=colors.white)

    def paragraph(value, style):
        clean = "".join(char for char in str(value) if char.isprintable())
        return Paragraph(escape(clean), style)

    story = [paragraph(data.title, styles["Title"]),
             paragraph(f"Dataset {data.dataset} • Generated {data.generated} • Run {data.run}", styles["Normal"]),
             Spacer(1, 7), paragraph(DISCLAIMER, styles["Normal"]), Spacer(1, 6)]
    story.extend(paragraph(note, styles["Normal"]) for note in data.notes)
    story.append(Spacer(1, 10))
    if data.rows:
        weights = [2.3 if label in {"Evidence", "Finding", "Network evidence", "Exclusion reasons"} else 1 for label in data.headers]
        widths = [doc.width * part / sum(weights) for part in weights]
        cells = [[paragraph(label, heading) for label in data.headers]]
        cells.extend([paragraph(cell, small) for cell in row] for row in data.rows)
        table = LongTable(cells, colWidths=widths, repeatRows=1, splitByRow=1, splitInRow=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10233A")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EDF4FA")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(table)
    doc.build(story)
    return output.getvalue()
