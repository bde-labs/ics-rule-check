# ics-rule-check

Check iCalendar recurrence rules for common syntax errors.

[![Checks](https://github.com/bde-labs/ics-rule-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/ics-rule-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

From a checkout containing the sample:

```sh
uvx --from git+https://github.com/bde-labs/ics-rule-check ics-rule-check samples/clean.ics
pipx install git+https://github.com/bde-labs/ics-rule-check
ics-rule-check samples/clean.ics
python3 -B -m ics_rule_check samples/clean.ics
```

Example output:

```text
summary until-form=0 recurrence-id-form=0 exdate-form=0 end-form=0 tzid-and-value=0 value-unregistered=0
```

Offline checker for one iCalendar (`.ics`) file. It lists rule breaks in how values are written that can make repeating events show up at the wrong time, on the wrong day, or not at all after a sync: `UNTIL` and `RECURRENCE-ID` forms, `DTEND` with `DURATION`, a `TZID` with no `VTIMEZONE`, and a bad `VALUE` parameter.

This checks how values are written, not how a recurrence expands. It does not find DST arithmetic bugs inside a calendar app. A clean result does not mean every app shows the series the same way. It only reads a file; it never connects to a calendar.

## Usage

```bash
python3 -B -m ics_rule_check calendar.ics
```

Pass `-` to read stdin. Exit 0 means no blocking findings (warnings may still be printed). Exit 1 means at least one `until-form`, `recurrence-id-form`, `end-form`, or `tzid-and-value` finding. Exit 2 means the input could not be read, was not UTF-8, or had no `BEGIN:VCALENDAR`.

## Samples

Synthetic events, synthetic UIDs, and the made-up zone `Example/Zone` only. See `samples/`.

## Check

`bash check` runs the tests and a short CLI smoke test. Run it from this directory as the repository root.

## Contributing

Report issues at https://github.com/bde-labs/ics-rule-check/issues and discuss changes at https://github.com/bde-labs/ics-rule-check/discussions. Run `bash check` before submitting changes.
