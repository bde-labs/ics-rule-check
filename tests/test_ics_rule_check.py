import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
ZERO = (
    "summary until-form=0 recurrence-id-form=0 exdate-form=0 "
    "end-form=0 tzid-and-value=0 value-unregistered=0\n"
)


def run_cli(args, stdin=None):
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "ics_rule_check"] + args,
        cwd=ROOT,
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_sample(name):
    return run_cli([os.path.join("samples", name)])


class IcsRuleCheckTests(unittest.TestCase):
    def test_clean_exits_0(self):
        code, out, err = run_sample("clean.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 0)
        self.assertEqual(out.decode("utf-8"), ZERO)

    def test_until_allday(self):
        code, out, err = run_sample("until-allday.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "until-form line 7 until-allday-example: type-mismatch\n", text
        )
        self.assertIn("until-form=1", text)
        self.assertTrue(text.endswith(
            "summary until-form=1 recurrence-id-form=0 exdate-form=0 "
            "end-form=0 tzid-and-value=0 value-unregistered=0\n"
        ))

    def test_until_zoned_no_z(self):
        code, out, err = run_sample("until-zoned-no-z.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "until-form line 15 until-zoned-no-z-example: until-not-utc\n",
            text,
        )

    def test_recurrence_id_form(self):
        code, out, err = run_sample("recurrence-id-form.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "recurrence-id-form line 15 recurrence-id-form-example: type-mismatch\n",
            text,
        )

    def test_exdate_form_warning_exits_0(self):
        code, out, err = run_sample("exdate-form.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 0)
        text = out.decode("utf-8")
        self.assertIn(
            "exdate-form line 16 exdate-form-example: type-mismatch\n", text
        )
        self.assertIn("exdate-form=1", text)

    def test_dtend_and_duration(self):
        code, out, err = run_sample("dtend-and-duration.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "end-form line 8 dtend-and-duration-example: dtend-and-duration\n",
            text,
        )

    def test_allday_duration_t(self):
        code, out, err = run_sample("allday-duration-t.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "end-form line 7 allday-duration-t-example: all-day-duration\n",
            text,
        )

    def test_dtend_before(self):
        code, out, err = run_sample("dtend-before.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "end-form line 7 dtend-before-example: not-later\n", text
        )

    def test_tzid_missing(self):
        code, out, err = run_sample("tzid-missing.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "tzid-and-value line 6 tzid-missing-example: missing-vtimezone\n",
            text,
        )

    def test_quoted_value(self):
        code, out, err = run_sample("quoted-value.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "tzid-and-value line 7 quoted-value-example: bad-value-param\n",
            text,
        )

    def test_folded_until(self):
        code, out, err = run_sample("folded-until.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "until-form line 7 folded-until-example: type-mismatch\n", text
        )

    def test_non_utf8_stdin_exits_2(self):
        code, out, err = run_cli(["-"], stdin=b"BEGIN:VCALENDAR\n\xff\n")
        self.assertEqual(code, 2)
        self.assertEqual(out, b"")
        self.assertTrue(err.decode("utf-8").startswith("error:"))

    def test_no_vcalendar_exits_2(self):
        code, out, err = run_sample("no-vcalendar.ics")
        self.assertEqual(code, 2)
        self.assertEqual(out, b"")
        self.assertEqual(err, b"error: no BEGIN:VCALENDAR\n")

    def test_missing_args_exits_2(self):
        code, out, err = run_cli([])
        self.assertEqual(code, 2)
        self.assertEqual(out, b"")
        self.assertEqual(err, b"error: expected FILE\n")

    def test_value_unregistered_warning_exits_0(self):
        code, out, err = run_sample("value-unregistered.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 0)
        text = out.decode("utf-8")
        self.assertIn(
            "value-unregistered line 7 value-unregistered-example: unregistered\n",
            text,
        )

    def test_dtend_type_mismatch(self):
        code, out, err = run_sample("dtend-type.ics")
        self.assertEqual(err, b"")
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertIn(
            "end-form line 7 dtend-type-example: type-mismatch\n", text
        )


if __name__ == "__main__":
    unittest.main()
