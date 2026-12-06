"""Offline RFC 5545 writing-form checker for one iCalendar file."""

from __future__ import annotations

import os
import re
import stat
import sys
from typing import Dict, List, Optional, Tuple

MAX_BYTES = 1048576
CHECK_ORDER = (
    "until-form",
    "recurrence-id-form",
    "exdate-form",
    "end-form",
    "tzid-and-value",
    "value-unregistered",
)
FINDING_IDS = frozenset(
    ("until-form", "recurrence-id-form", "end-form", "tzid-and-value")
)
REGISTERED_VALUES = frozenset(
    (
        "BINARY",
        "BOOLEAN",
        "CAL-ADDRESS",
        "DATE",
        "DATE-TIME",
        "DURATION",
        "FLOAT",
        "INTEGER",
        "PERIOD",
        "RECUR",
        "TEXT",
        "TIME",
        "URI",
        "UTC-OFFSET",
    )
)
DATE_RE = re.compile(r"^[0-9]{8}$")
DATETIME_RE = re.compile(r"^[0-9]{8}T[0-9]{6}Z?$")
TOKEN_RE = re.compile(r"^[A-Za-z0-9-]+$")
XNAME_RE = re.compile(r"^X-[A-Za-z0-9-]*$")


class Line:
    __slots__ = ("line_no", "name", "params", "value")

    def __init__(
        self, line_no: int, name: str, params: List[Tuple[str, str]], value: str
    ) -> None:
        self.line_no = line_no
        self.name = name
        self.params = params
        self.value = value

    def param(self, key: str) -> Optional[str]:
        for name, value in self.params:
            if name == key:
                return value
        return None


def error(message: str) -> int:
    sys.stderr.write("error: %s\n" % message)
    return 2


def read_source(argv: List[str]) -> Tuple[Optional[bytes], Optional[str]]:
    if len(argv) != 2:
        return None, "expected FILE"
    arg = argv[1]
    if arg == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            return None, "too large"
        return data, None
    if arg.startswith("-"):
        return None, "expected FILE"
    if not os.path.exists(arg):
        return None, "missing"
    try:
        st = os.stat(arg)
    except OSError:
        return None, "unreadable"
    if not stat.S_ISREG(st.st_mode):
        return None, "not a file"
    if st.st_size > MAX_BYTES:
        return None, "too large"
    try:
        with open(arg, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError:
        return None, "unreadable"
    if len(data) > MAX_BYTES:
        return None, "too large"
    return data, None


def split_physical(text: str) -> List[str]:
    # Keep ends out; split on CRLF or LF. A trailing newline does not
    # add an extra empty physical line beyond the last content.
    if text == "":
        return []
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    return text.split("\n")


def unfold(physical: List[str]) -> List[Tuple[int, str]]:
    out: List[Tuple[int, str]] = []
    for index, raw in enumerate(physical):
        line_no = index + 1
        if raw.startswith(" ") or raw.startswith("\t"):
            if out:
                out[-1] = (out[-1][0], out[-1][1] + raw[1:])
            else:
                # A leading continuation is treated as its own line
                # with the leading whitespace dropped.
                out.append((line_no, raw[1:]))
            continue
        out.append((line_no, raw))
    return out


def parse_content_line(line_no: int, raw: str) -> Line:
    i = 0
    n = len(raw)
    while i < n and raw[i] not in ";:":
        i += 1
    name = raw[:i].upper()
    params: List[Tuple[str, str]] = []
    while i < n and raw[i] == ";":
        i += 1
        start = i
        while i < n and raw[i] not in "=;:":
            i += 1
        pname = raw[start:i].upper()
        pvalue = ""
        if i < n and raw[i] == "=":
            i += 1
            if i < n and raw[i] == '"':
                i += 1
                start = i
                while i < n and raw[i] != '"':
                    i += 1
                pvalue = raw[start:i]
                if i < n and raw[i] == '"':
                    i += 1
            else:
                start = i
                while i < n and raw[i] not in ";:":
                    i += 1
                pvalue = raw[start:i]
        params.append((pname, pvalue))
    if i < n and raw[i] == ":":
        i += 1
    value = raw[i:]
    return Line(line_no, name, params, value)


def value_type(line: Optional[Line], text: Optional[str] = None) -> Optional[str]:
    raw = line.value if text is None and line is not None else text
    if raw is None:
        return None
    raw = raw.strip()
    declared = line.param("VALUE") if line is not None and text is None else None
    if line is not None and text is not None:
        declared = line.param("VALUE")
    if declared == "DATE":
        return "DATE"
    if declared == "DATE-TIME":
        return "DATE-TIME"
    if DATE_RE.match(raw):
        return "DATE"
    if DATETIME_RE.match(raw):
        return "DATE-TIME"
    return None


def datetime_form(line: Line) -> Optional[str]:
    text = line.value.strip()
    if text.endswith("Z"):
        return "UTC"
    if line.param("TZID") is not None:
        return "zoned"
    return "floating"


def until_form(text: str) -> Optional[str]:
    if text.endswith("Z"):
        return "UTC"
    return "floating"


def comparable(text: str, typ: str) -> Optional[str]:
    text = text.strip()
    if typ == "DATE":
        if DATE_RE.match(text):
            return text
        return None
    if typ == "DATE-TIME":
        body = text[:-1] if text.endswith("Z") else text
        if re.match(r"^[0-9]{8}T[0-9]{6}$", body):
            return body
        return None
    return None


def uid_text(props: List[Line]) -> str:
    for prop in props:
        if prop.name == "UID":
            value = prop.value
            if value == "" or " " in value or ":" in value:
                return "no-uid"
            return value
    return "no-uid"


def first_named(props: List[Line], name: str) -> Optional[Line]:
    for prop in props:
        if prop.name == name:
            return prop
    return None


def rrule_until(value: str) -> Optional[str]:
    for part in value.split(";"):
        if "=" not in part:
            continue
        key, val = part.split("=", 1)
        if key.upper() == "UNTIL":
            return val
    return None


def split_exdate(value: str) -> List[str]:
    parts: List[str] = []
    buf = []
    in_quote = False
    for ch in value:
        if ch == '"':
            in_quote = not in_quote
            buf.append(ch)
        elif ch == "," and not in_quote:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def find_calendars(lines: List[Line]) -> Tuple[bool, List[List[Line]]]:
    has_begin = False
    calendars: List[List[Line]] = []
    current: Optional[List[Line]] = None
    depth = 0
    for line in lines:
        if line.name == "BEGIN" and line.value.strip().upper() == "VCALENDAR":
            has_begin = True
            if current is None:
                current = [line]
                depth = 1
            else:
                current.append(line)
                depth += 1
            continue
        if current is None:
            continue
        current.append(line)
        if line.name == "BEGIN":
            depth += 1
        elif line.name == "END" and line.value.strip().upper() == "VCALENDAR":
            depth -= 1
            if depth <= 0:
                calendars.append(current)
                current = None
                depth = 0
        elif line.name == "END":
            depth -= 1
            if depth < 1:
                depth = 1
    if current is not None:
        calendars.append(current)
    return has_begin, calendars


def walk_components(
    lines: List[Line], wanted: Tuple[str, ...]
) -> List[Tuple[str, List[Line], int, int]]:
    """Return (kind, property lines, start_index, end_index) for wanted kinds.

    Indices are into the calendar line list, inclusive start, exclusive end,
    covering the BEGIN/END pair.
    """
    found: List[Tuple[str, List[Line], int, int]] = []
    stack: List[Tuple[str, int]] = []
    for index, line in enumerate(lines):
        if line.name == "BEGIN":
            stack.append((line.value.strip().upper(), index))
        elif line.name == "END" and stack:
            kind, start = stack.pop()
            if line.value.strip().upper() == kind and kind in wanted:
                props = [
                    item
                    for item in lines[start + 1 : index]
                    if item.name not in ("BEGIN", "END")
                ]
                # Exclude nested component property lines by cutting inner spans.
                # Simpler: only take properties at the component's own depth.
                props = _direct_props(lines, start, index)
                found.append((kind, props, start, index + 1))
    return found


def _direct_props(lines: List[Line], start: int, end: int) -> List[Line]:
    props: List[Line] = []
    depth = 0
    for line in lines[start + 1 : end]:
        if line.name == "BEGIN":
            depth += 1
            continue
        if line.name == "END":
            if depth > 0:
                depth -= 1
            continue
        if depth == 0:
            props.append(line)
    return _direct_all_lines(lines, start, end, props)


def _direct_all_lines(
    lines: List[Line], start: int, end: int, props: List[Line]
) -> List[Line]:
    return props


def enclosing_uid(lines: List[Line], index: int) -> str:
    # Walk backwards to the innermost VEVENT/VTODO BEGIN still open at index.
    stack: List[Tuple[str, int]] = []
    for i, line in enumerate(lines):
        if i > index:
            break
        if line.name == "BEGIN":
            stack.append((line.value.strip().upper(), i))
        elif line.name == "END" and stack:
            stack.pop()
    for kind, start in reversed(stack):
        if kind in ("VEVENT", "VTODO"):
            # find matching end after start
            depth = 0
            end = len(lines)
            for j in range(start + 1, len(lines)):
                item = lines[j]
                if item.name == "BEGIN":
                    depth += 1
                elif item.name == "END":
                    if depth == 0:
                        end = j
                        break
                    depth -= 1
            props = _direct_props(lines, start, end)
            return uid_text(props)
    return "no-uid"


def check_value_param(line: Line, uid: str, findings: List[Tuple[int, str, str, str]]) -> None:
    raw = line.param("VALUE")
    if raw is None:
        return
    if not TOKEN_RE.match(raw):
        findings.append((line.line_no, "tzid-and-value", uid, "bad-value-param"))
        return
    if raw in REGISTERED_VALUES or XNAME_RE.match(raw):
        return
    findings.append((line.line_no, "value-unregistered", uid, "unregistered"))


def check_tzid_param(
    line: Line,
    uid: str,
    zones: set,
    findings: List[Tuple[int, str, str, str]],
) -> None:
    tzid = line.param("TZID")
    if tzid is None:
        return
    if tzid not in zones:
        findings.append((line.line_no, "tzid-and-value", uid, "missing-vtimezone"))


def check_until(
    props: List[Line], uid: str, findings: List[Tuple[int, str, str, str]]
) -> None:
    dtstart = first_named(props, "DTSTART")
    dt_type = value_type(dtstart) if dtstart is not None else None
    for prop in props:
        if prop.name != "RRULE":
            continue
        until = rrule_until(prop.value)
        if until is None:
            continue
        until_type = value_type(None, until)
        if until_type is None:
            findings.append((prop.line_no, "until-form", uid, "bad-until"))
            continue
        if dtstart is None or dt_type is None:
            continue
        if until_type != dt_type:
            findings.append((prop.line_no, "until-form", uid, "type-mismatch"))
            continue
        if dt_type != "DATE-TIME":
            continue
        start_form = datetime_form(dtstart)
        u_form = until_form(until)
        if start_form in ("UTC", "zoned") and u_form != "UTC":
            findings.append((prop.line_no, "until-form", uid, "until-not-utc"))
        elif start_form == "floating" and u_form == "UTC":
            findings.append((prop.line_no, "until-form", uid, "until-is-utc"))


def check_recurrence_id(
    props: List[Line], uid: str, findings: List[Tuple[int, str, str, str]]
) -> None:
    dtstart = first_named(props, "DTSTART")
    rid = first_named(props, "RECURRENCE-ID")
    if rid is None:
        return
    rid_type = value_type(rid)
    if rid_type is None:
        findings.append((rid.line_no, "recurrence-id-form", uid, "bad-recurrence-id"))
        return
    dt_type = value_type(dtstart) if dtstart is not None else None
    if dtstart is None or dt_type is None:
        return
    if rid_type != dt_type:
        findings.append((rid.line_no, "recurrence-id-form", uid, "type-mismatch"))
        return
    if dt_type != "DATE-TIME" or rid_type != "DATE-TIME":
        return
    start_floating = datetime_form(dtstart) == "floating"
    rid_floating = datetime_form(rid) == "floating"
    if start_floating != rid_floating:
        findings.append((rid.line_no, "recurrence-id-form", uid, "form-mismatch"))


def check_exdate(
    props: List[Line], uid: str, findings: List[Tuple[int, str, str, str]]
) -> None:
    dtstart = first_named(props, "DTSTART")
    dt_type = value_type(dtstart) if dtstart is not None else None
    if dtstart is None or dt_type is None:
        return
    for prop in props:
        if prop.name != "EXDATE":
            continue
        for item in split_exdate(prop.value):
            item_type = value_type(prop, item.strip())
            if item_type != dt_type:
                findings.append((prop.line_no, "exdate-form", uid, "type-mismatch"))


def check_end_form(
    kind: str, props: List[Line], uid: str, findings: List[Tuple[int, str, str, str]]
) -> None:
    if kind != "VEVENT":
        return
    dtend = first_named(props, "DTEND")
    duration = first_named(props, "DURATION")
    if dtend is not None and duration is not None:
        later = duration if duration.line_no >= dtend.line_no else dtend
        findings.append((later.line_no, "end-form", uid, "dtend-and-duration"))
    dtstart = first_named(props, "DTSTART")
    dt_type = value_type(dtstart) if dtstart is not None else None
    if dtend is not None and dtstart is not None and dt_type is not None:
        end_type = value_type(dtend)
        if end_type is None or end_type != dt_type:
            findings.append((dtend.line_no, "end-form", uid, "type-mismatch"))
        else:
            start_form = datetime_form(dtstart) if dt_type == "DATE-TIME" else None
            end_form = datetime_form(dtend) if dt_type == "DATE-TIME" else None
            comparable_pair = False
            if dt_type == "DATE":
                comparable_pair = True
            elif start_form == "UTC" and end_form == "UTC":
                comparable_pair = True
            elif (
                start_form == "zoned"
                and end_form == "zoned"
                and dtstart.param("TZID") == dtend.param("TZID")
            ):
                comparable_pair = True
            if comparable_pair:
                left = comparable(dtstart.value, dt_type)
                right = comparable(dtend.value, dt_type)
                if left is not None and right is not None and right <= left:
                    findings.append((dtend.line_no, "end-form", uid, "not-later"))
    if dt_type == "DATE" and duration is not None:
        if "T" in duration.value or "t" in duration.value:
            findings.append((duration.line_no, "end-form", uid, "all-day-duration"))


def check_calendar(lines: List[Line], findings: List[Tuple[int, str, str, str]]) -> None:
    zones = set()
    for kind, props, _start, _end in walk_components(lines, ("VTIMEZONE",)):
        tzid_prop = first_named(props, "TZID")
        if tzid_prop is not None:
            zones.add(tzid_prop.value)
    for index, line in enumerate(lines):
        uid = enclosing_uid(lines, index)
        check_tzid_param(line, uid, zones, findings)
        check_value_param(line, uid, findings)
    for kind, props, _start, _end in walk_components(lines, ("VEVENT", "VTODO")):
        uid = uid_text(props)
        check_until(props, uid, findings)
        check_recurrence_id(props, uid, findings)
        check_exdate(props, uid, findings)
        check_end_form(kind, props, uid, findings)


def sort_key(item: Tuple[int, str, str, str]) -> Tuple[int, int]:
    return (item[0], CHECK_ORDER.index(item[1]))


def format_summary(findings: List[Tuple[int, str, str, str]]) -> str:
    counts = {name: 0 for name in CHECK_ORDER}
    for _line_no, check_id, _uid, _msg in findings:
        counts[check_id] += 1
    return (
        "summary until-form=%d recurrence-id-form=%d exdate-form=%d "
        "end-form=%d tzid-and-value=%d value-unregistered=%d"
        % (
            counts["until-form"],
            counts["recurrence-id-form"],
            counts["exdate-form"],
            counts["end-form"],
            counts["tzid-and-value"],
            counts["value-unregistered"],
        )
    )


def check_text(text: str) -> Tuple[int, str]:
    physical = split_physical(text)
    content = unfold(physical)
    lines = [parse_content_line(line_no, raw) for line_no, raw in content]
    has_begin, calendars = find_calendars(lines)
    if not has_begin:
        return 2, ""
    findings: List[Tuple[int, str, str, str]] = []
    for calendar in calendars:
        check_calendar(calendar, findings)
    findings.sort(key=sort_key)
    out_lines = [
        "%s line %d %s: %s" % (check_id, line_no, uid, message)
        for line_no, check_id, uid, message in findings
    ]
    out_lines.append(format_summary(findings))
    body = "\n".join(out_lines) + "\n"
    if any(item[1] in FINDING_IDS for item in findings):
        return 1, body
    return 0, body


def main(argv: Optional[List[str]] = None) -> int:
    if argv is None:
        argv = sys.argv
    data, err = read_source(argv)
    if err is not None:
        return error(err)
    assert data is not None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return error("not UTF-8")
    code, body = check_text(text)
    if code == 2:
        return error("no BEGIN:VCALENDAR")
    sys.stdout.write(body)
    return code
