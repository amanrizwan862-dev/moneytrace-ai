import csv
import io
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from zipfile import BadZipFile, ZipFile

from pydantic import BaseModel, Field


MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_UNPACKED_BYTES = 64 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 80
MAX_CELLS = 1_000_000
MAX_CELL_LENGTH = 1024
REQUIRED_FIELDS = ("timestamp", "sender_account", "receiver_account", "amount")
BALANCES = ("sender_balance_before", "sender_balance_after", "receiver_balance_before", "receiver_balance_after")
COUNTRY_FIELDS = ("sender_country", "receiver_country")
OPTIONAL_FIELDS = ("transaction_id", "currency", "transaction_type", *COUNTRY_FIELDS, *BALANCES, "label")
ALL_FIELDS = (*REQUIRED_FIELDS, *OPTIONAL_FIELDS)
ALIASES = {
    "timestamp": ("date", "datetime", "transaction_date", "transaction_time", "time"),
    "sender_account": ("sender", "source_account", "origin_account", "nameOrig", "account_from", "from"),
    "receiver_account": ("receiver", "destination_account", "nameDest", "account_to", "to"),
    "amount": ("transaction_amount", "transfer_amount", "value", "amount_paid"),
    "transaction_id": ("txn_id", "id", "ref", "reference"),
    "currency": ("payment_currency", "receiving_currency", "currency_code"),
    "transaction_type": ("type", "payment_format", "payment_type"),
    "sender_country": ("source_country", "origin_country", "from_country", "sender_country_code"),
    "receiver_country": ("destination_country", "beneficiary_country", "to_country", "receiver_country_code"),
    "sender_balance_before": ("oldbalanceOrg",),
    "sender_balance_after": ("newbalanceOrig",),
    "receiver_balance_before": ("oldbalanceDest",),
    "receiver_balance_after": ("newbalanceDest",),
    "label": ("is_laundering", "is_fraud", "isFraud"),
}
DATE_FORMATS = {
    "iso": "ISO8601",
    "day_first": "%d/%m/%Y",
    "month_first": "%m/%d/%Y",
}
AMOUNT_PATTERN = re.compile(r"[+-]?(?:\d+(?:\.\d{1,6})?|\.\d{1,6})", re.ASCII)


class DatasetInputError(ValueError):
    pass


class MappingOptions(BaseModel):
    mapping: dict[str, str] = Field(max_length=len(ALL_FIELDS))
    date_format: str = Field(default="iso", max_length=16)
    exclude_invalid: bool = False


def file_info(filename: str) -> tuple[str, str]:
    name = filename.replace("\\", "/").split("/")[-1].strip()
    extension = PurePath(name).suffix.casefold()
    if extension not in {".csv", ".xlsx", ".xls"}:
        raise DatasetInputError("Use a CSV, XLSX, or XLS file.")
    if not name or len(name) > 255 or any(ord(char) < 32 for char in name):
        raise DatasetInputError("The filename is invalid.")
    return name, extension


def parse_file(data: bytes, extension: str) -> tuple[list[str], list[list[str]]]:
    try:
        if extension == ".csv":
            decoded = data.decode("utf-8-sig")
            if "\x00" in decoded:
                raise DatasetInputError("CSV files must contain UTF-8 text.")
            records = csv.reader(io.StringIO(decoded, newline=""), strict=True)
            header = next(records, [])
            rows = read_csv_rows(records, len(header))
        else:
            header, rows = read_excel(data, extension)
    except DatasetInputError:
        raise
    except (UnicodeError, csv.Error, BadZipFile, ValueError, OSError, EOFError, TypeError, KeyError) as exc:
        raise DatasetInputError("The file could not be read in the selected format.") from exc
    except Exception as exc:
        if extension == ".csv":
            raise
        raise DatasetInputError("The workbook could not be parsed. Upload an unencrypted Excel file.") from exc

    columns = [value.strip() for value in header]
    if not columns or not rows:
        raise DatasetInputError("The file must contain a header row and at least one data row.")
    if any(not column or len(column) > 200 for column in columns):
        raise DatasetInputError("Every column requires a non-empty header of at most 200 characters.")
    if len({column.casefold() for column in columns}) != len(columns):
        raise DatasetInputError("Column names must be unique.")
    if any(len(value) > MAX_CELL_LENGTH for row in rows for value in row):
        raise DatasetInputError(f"Cell content must be at most {MAX_CELL_LENGTH} characters.")
    return columns, rows


def read_csv_rows(records, width):
    if width > MAX_COLUMNS:
        raise DatasetInputError(f"Files may contain at most {MAX_COLUMNS:,} columns.")
    rows = []
    for row_number, row in enumerate(records, start=2):
        check_size(row_number - 1, width)
        if len(row) > width:
            raise DatasetInputError(f"CSV record {row_number} has more cells than the header.")
        rows.append(row + [""] * (width - len(row)))
    return rows


def read_excel(data, extension):
    import pandas as pd

    if extension == ".xlsx":
        with ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 1000 or sum(member.file_size for member in members) > MAX_UNPACKED_BYTES:
                raise DatasetInputError("The workbook is too large when unpacked.")
            if "xl/workbook.xml" not in archive.namelist():
                raise DatasetInputError("The file is not an XLSX workbook.")
    elif not data.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        raise DatasetInputError("The file is not an XLS workbook.")

    if extension == ".xls":
        return read_legacy_workbook(data)
    frame = pd.read_excel(
        io.BytesIO(data), sheet_name=0, header=None, dtype=str, na_filter=False,
        nrows=MAX_ROWS + 2, engine="openpyxl",
    )
    if frame.empty:
        return [], []
    check_size(len(frame) - 1, len(frame.columns))
    return frame.iloc[0].tolist(), frame.iloc[1:].values.tolist()


def read_legacy_workbook(data):
    import xlrd

    book = xlrd.open_workbook(file_contents=data, on_demand=True)
    try:
        if not book.nsheets:
            return [], []
        sheet = book.sheet_by_index(0)
        if not sheet.nrows:
            return [], []
        check_size(sheet.nrows - 1, sheet.ncols)

        def cell_text(cell):
            if cell.ctype == xlrd.XL_CELL_DATE:
                return xlrd.xldate_as_datetime(cell.value, book.datemode).isoformat()
            if cell.ctype == xlrd.XL_CELL_BOOLEAN:
                return "true" if cell.value else "false"
            if cell.ctype == xlrd.XL_CELL_ERROR:
                return xlrd.error_text_from_code.get(cell.value, "#ERROR")
            if cell.ctype == xlrd.XL_CELL_NUMBER and cell.value.is_integer():
                return str(int(cell.value))
            return str(cell.value)

        rows = [[cell_text(cell) for cell in sheet.row(index)] for index in range(sheet.nrows)]
        return rows[0], rows[1:]
    finally:
        book.release_resources()


def check_size(rows, columns):
    if rows > MAX_ROWS or columns > MAX_COLUMNS or rows * columns > MAX_CELLS:
        raise DatasetInputError(
            f"Use at most {MAX_ROWS:,} rows, {MAX_COLUMNS:,} columns, and {MAX_CELLS:,} cells."
        )


def normalized_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.casefold())


def suggest_mapping(columns):
    candidates: dict[str, list[str]] = {}
    for column in columns:
        candidates.setdefault(normalized_name(column), []).append(column)
    mapping = {}
    for field in ALL_FIELDS:
        for alias in (field, *ALIASES[field]):
            matches = candidates.get(normalized_name(alias), [])
            if len(matches) == 1 and matches[0] not in mapping.values():
                mapping[field] = matches[0]
                break
    return mapping


def validate_mapping(columns, options):
    mapping = options.mapping
    for field in REQUIRED_FIELDS:
        if not mapping.get(field):
            raise DatasetInputError(f"Map the required field {field}.")
    if set(mapping) - set(ALL_FIELDS) or set(mapping.values()) - set(columns):
        raise DatasetInputError("The mapping contains an unknown field or source column.")
    if len(set(mapping.values())) != len(mapping):
        raise DatasetInputError("Assign each source column to only one field.")
    if options.date_format not in DATE_FORMATS:
        raise DatasetInputError("Select a supported timestamp format.")


def decimal_text(value: str, *, positive: bool = False) -> str | None:
    if not AMOUNT_PATTERN.fullmatch(value) or len(value) > 24:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    if abs(number) >= Decimal("1000000000000") or (positive and number <= 0):
        return None
    return format(number.normalize(), "f") if number else "0"


def review_rows(dataset_id, columns, rows, options):
    import pandas as pd

    validate_mapping(columns, options)
    index = {field: columns.index(column) for field, column in options.mapping.items()}
    dates = pd.to_datetime(
        [row[index["timestamp"]].strip() for row in rows],
        format=DATE_FORMATS[options.date_format], errors="coerce", utc=True,
    )
    missing_dates = dates.isna()
    valid = []
    issues = []
    seen_ids = set()
    seen_transfers = set()

    for position, row in enumerate(rows):
        source_row = position + 2
        values = {field: row[column].strip() for field, column in index.items()}
        reasons = [f"Missing {field}" for field in REQUIRED_FIELDS if not values[field]]
        timestamp = None if missing_dates[position] else dates[position].isoformat()
        if values["timestamp"] and not timestamp:
            reasons.append("Invalid timestamp for the selected format")
        amount = decimal_text(values["amount"], positive=True)
        if values["amount"] and amount is None:
            reasons.append("Amount must be positive with at most six decimal places")

        for field in ("sender_account", "receiver_account", "transaction_id", "transaction_type"):
            if len(values.get(field, "")) > 255:
                reasons.append(f"{field} exceeds 255 characters")

        countries = {field: " ".join(values.get(field, "").split()) or None for field in COUNTRY_FIELDS}
        for field, value in countries.items():
            if value and len(value) > 80:
                reasons.append(f"{field} exceeds 80 characters")

        currency = values.get("currency", "").upper() or None
        if currency and not re.fullmatch(r"[A-Z]{3}", currency):
            reasons.append("Currency must be a three-letter code")

        balances = {}
        for field in BALANCES:
            if values.get(field):
                balance = decimal_text(values[field])
                if balance is None:
                    reasons.append(f"Invalid {field}")
                else:
                    balances[field] = balance

        label = None
        if label_text := values.get("label", "").casefold():
            if label_text in {"1", "true", "yes"}:
                label = True
            elif label_text in {"0", "false", "no"}:
                label = False
            else:
                reasons.append("Label must be 0, 1, true, false, yes, or no")

        original_id = values.get("transaction_id") or None
        transfer_key = (
            timestamp, values["sender_account"], values["receiver_account"], amount, currency,
            values.get("transaction_type"), tuple(countries.values()), tuple(balances.items()), label,
        )
        if not reasons:
            if original_id is not None and original_id in seen_ids:
                reasons.append("Duplicate transaction ID")
            if original_id is None and transfer_key in seen_transfers:
                reasons.append("Repeated transaction values without an ID")

        if reasons:
            issues.append({"row": source_row, "reasons": reasons})
            continue

        if original_id is not None:
            seen_ids.add(original_id)
        else:
            seen_transfers.add(transfer_key)
        valid.append({
            "dataset_id": dataset_id, "source_row": source_row,
            "transaction_id": original_id, "timestamp": timestamp,
            "sender_account": values["sender_account"], "receiver_account": values["receiver_account"],
            "amount": amount, "amount_units": int(Decimal(amount) * 1_000_000), "currency": currency,
            "transaction_type": values.get("transaction_type") or None, "balances": balances, "label": label,
            **countries,
        })

    counts = Counter(reason for issue in issues for reason in issue["reasons"])
    return valid, issues, {
        "total_rows": len(rows), "valid_rows": len(valid), "excluded_rows": len(issues),
        "reasons": dict(sorted(counts.items())),
    }
