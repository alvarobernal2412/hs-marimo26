"""Discover and load local XES and delimited event logs without dataset presets."""

import csv
import gzip
from io import StringIO, TextIOWrapper
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pandas as pd

from process_analysis.case_load import PreparedLog, prepare_log


SUPPORTED_SUFFIXES = (".xes", ".xes.gz", ".csv", ".csv.gz", ".tsv", ".tsv.gz")
DEFAULT_COLUMNS = {
    "case_column": "case:concept:name",
    "activity_column": "concept:name",
    "timestamp_column": "time:timestamp",
    "lifecycle_column": "lifecycle:transition",
}
_ALIASES = {
    "case_column": ("case:concept:name", "case_id", "caseid", "case", "trace_id", "case id"),
    "activity_column": ("concept:name", "activity", "activity_name", "event", "task", "activity name"),
    "timestamp_column": ("time:timestamp", "timestamp", "event_time", "datetime", "time", "complete timestamp"),
    "lifecycle_column": ("lifecycle:transition", "lifecycle", "transition"),
}


def discover_event_logs(directory: str | Path) -> list[Path]:
    """Include nested files, with deterministic ordering and original filenames."""
    return sorted(
        (path for path in Path(directory).rglob("*")
         if path.is_file() and path.name.lower().endswith(SUPPORTED_SUFFIXES)),
        key=lambda path: path.as_posix().lower(),
    )


def _path(path: str | Path) -> Path:
    path = Path(path).expanduser()
    if not path.name.lower().endswith(SUPPORTED_SUFFIXES):
        raise ValueError("Choose an XES, CSV or TSV event log (optionally gzip compressed).")
    if not path.is_file():
        raise ValueError(f"Event log does not exist: {path}")
    return path


def _open(path: Path):
    return gzip.open(path, "rb") if path.suffix.lower() == ".gz" else path.open("rb")


def _csv_separator(path: Path) -> str:
    if path.name.lower().endswith((".tsv", ".tsv.gz")):
        return "\t"
    with _open(path) as stream, TextIOWrapper(stream, encoding="utf-8-sig") as text:
        # Read characters so the sample cannot split a multibyte activity name.
        sample = text.read(65536)
    delimiters = ",;\t|"
    matching = []
    for delimiter in delimiters:
        reader = csv.reader(StringIO(sample), delimiter=delimiter, strict=True)
        try:
            header = next((row for row in reader if row), [])
        except csv.Error:
            continue
        columns = suggest_columns(header)
        if all(columns[role] is not None for role in ("case_column", "activity_column", "timestamp_column")):
            matching.append(delimiter)
    if len(matching) == 1:
        # Delimiters appearing in unused columns can fool the sniffer, even
        # when only one separator exposes the standard event columns.
        return matching[0]
    try:
        return csv.Sniffer().sniff(sample, delimiters=delimiters).delimiter
    except csv.Error:
        # A malformed/truncated data row must not obscure a valid header.
        header = next((line for line in sample.splitlines() if line.strip()), "")
        try:
            return csv.Sniffer().sniff(header, delimiters=delimiters).delimiter
        except csv.Error:
            return ","


def _table_rows(path: Path):
    """Yield a unique header and validated records, retaining literal strings."""
    # pandas accepted large text fields; keep that support with csv.reader.
    csv.field_size_limit(max(csv.field_size_limit(), 2**31 - 1))
    with _open(path) as stream, TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
        reader = csv.reader(text, delimiter=_csv_separator(path), strict=True)
        try:
            header = next((row for row in reader if row), None)
        except csv.Error as error:
            raise ValueError(f"Invalid CSV header: {error}") from error
        if not header:
            raise ValueError("The event table has no header.")
        if len(set(header)) != len(header) or any(not name.strip() for name in header):
            raise ValueError("Event column names must be unique and nonblank.")
        yield header
        try:
            for row in reader:
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError(
                        f"Invalid event record at line {reader.line_num}: expected "
                        f"{len(header)} fields, found {len(row)}. Check delimiters and quoting."
                    )
                yield row
        except csv.Error as error:
            raise ValueError(f"Invalid CSV quoting near line {reader.line_num}: {error}") from error


def _attributes(element) -> dict[str, str]:
    # Nested/list attributes are not case IDs, activity names or timestamps.
    return {child.get("key"): child.get("value") for child in element
            if "key" in child.attrib and "value" in child.attrib}


def _xes_traces(path: Path):
    """Stream one trace at a time and release processed XML nodes."""
    defaults = {"trace": {}, "event": {}}
    with _open(path) as stream:
        context = ET.iterparse(stream, events=("start", "end"))
        _, root = next(context)
        if root.tag.rsplit("}", 1)[-1] != "log":
            raise ValueError("An XES event log must have a <log> root element.")
        for event, element in context:
            if event != "end":
                continue
            tag = element.tag.rsplit("}", 1)[-1]
            if tag == "global" and element.get("scope") in defaults:
                defaults[element.get("scope")].update(_attributes(element))
            elif tag == "trace":
                yield element, defaults
                # Release XML nodes after extracting the minimal event table.
                root.clear()


def _xes_rows(path: Path, fields):
    selected = {column for column in fields if column is not None}
    for trace, defaults in _xes_traces(path):
        case_attributes = {f"case:{key}": value for key, value in
                           (defaults["trace"] | _attributes(trace)).items()}
        inherited = defaults["event"] | case_attributes
        event_fields = selected - case_attributes.keys()
        for element in trace:
            if element.tag.rsplit("}", 1)[-1] != "event":
                continue
            attributes = {child.get("key"): child.get("value") for child in element
                          if child.get("key") in event_fields and "value" in child.attrib}
            yield tuple(attributes.get(field, inherited.get(field)) for field in fields)


def event_log_columns(path: str | Path) -> list[str]:
    """Read a table header or sample the first nonempty XES trace for mapping.

    XES trace attributes are exposed with the same case: prefix as PM4Py.
    Uncommon attributes absent from that sample can still be used through the
    Python loader API. Loading always validates every event, not just the sample.
    """
    path = _path(path)
    if not path.name.lower().endswith((".xes", ".xes.gz")):
        rows = _table_rows(path)
        try:
            return next(rows)
        finally:
            rows.close()
    traces = _xes_traces(path)
    try:
        for trace, defaults in traces:
            columns = {f"case:{key}" for key in defaults["trace"] | _attributes(trace)}
            columns.update(defaults["event"])
            found_event = False
            for child in trace:
                if child.tag.rsplit("}", 1)[-1] == "event":
                    columns.update(_attributes(child))
                    found_event = True
            if found_event:
                return sorted(columns)
    finally:
        traces.close()
    raise ValueError("The XES log contains no events.")


def suggest_columns(columns: list[str]) -> dict[str, str | None]:
    """Prefer standard XES keys, then common table headers; never guess by position."""
    def normalize(name):
        return re.sub(r"[^a-z0-9]", "", name.lower())

    by_normalized_name = {normalize(column): column for column in reversed(columns)}
    exact_names = set(columns)
    result = {}
    for role, aliases in _ALIASES.items():
        result[role] = None
        for alias in aliases:
            column = alias if alias in exact_names else by_normalized_name.get(normalize(alias))
            if column is not None:
                result[role] = column
                break
    return result


def _resolve_columns(columns, explicit, lifecycle_column, *, is_xes):
    detected = suggest_columns(columns)
    mapping = {role: value if value is not None else detected[role] for role, value in explicit.items()}
    missing = [role.removesuffix("_column") for role, value in mapping.items() if value is None]
    if missing:
        raise ValueError(f"Choose columns for: {', '.join(missing)}.")
    if len(set(mapping.values())) != 3:
        raise ValueError("Case ID, activity and timestamp must use different columns.")
    if lifecycle_column == DEFAULT_COLUMNS["lifecycle_column"]:
        lifecycle_column = detected["lifecycle_column"] or (lifecycle_column if is_xes else None)
    if lifecycle_column in mapping.values():
        raise ValueError("Lifecycle must use a separate column.")
    mapping["lifecycle_column"] = lifecycle_column
    # An explicit XES field may be absent from the sample and occur later.
    if not is_xes:
        missing_columns = {column for column in mapping.values() if column is not None} - set(columns)
        if missing_columns:
            raise ValueError(f"Missing event columns: {sorted(missing_columns)}")
    return mapping


def load_event_log(
    path: str | Path,
    *,
    case_column: str | None = None,
    activity_column: str | None = None,
    timestamp_column: str | None = None,
    lifecycle_column: str | None = "lifecycle:transition",
    timestamp_format: str | None = None,
) -> PreparedLog:
    """Load XES/CSV/TSV with explicit mapping or common-column detection.

    Only required attributes are retained. Every source event is preserved;
    missing identifiers/timestamps fail validation rather than being discarded.
    XES case columns refer to trace attributes prefixed with case:.
    """
    path = _path(path)
    explicit = {"case_column": case_column, "activity_column": activity_column,
                "timestamp_column": timestamp_column}
    if path.name.lower().endswith((".xes", ".xes.gz")):
        mapping = _resolve_columns(event_log_columns(path), explicit, lifecycle_column, is_xes=True)
        events = pd.DataFrame(_xes_rows(path, tuple(mapping.values())), columns=list(DEFAULT_COLUMNS.values()))
        if lifecycle_column not in (None, DEFAULT_COLUMNS["lifecycle_column"]) and events[
            DEFAULT_COLUMNS["lifecycle_column"]
        ].isna().all():
            raise ValueError(f"Missing event columns: {[lifecycle_column]}")
    else:
        records = _table_rows(path)
        try:
            header = next(records)
            mapping = _resolve_columns(header, explicit, lifecycle_column, is_xes=False)
            positions = [header.index(column) if column is not None else None for column in mapping.values()]
            events = pd.DataFrame(
                (tuple(row[position] if position is not None else pd.NA for position in positions)
                 for row in records), columns=list(DEFAULT_COLUMNS.values()),
            )
        finally:
            records.close()
    return prepare_log(events, **DEFAULT_COLUMNS, timestamp_format=timestamp_format)
