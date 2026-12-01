"""Shared test harness: run the engine CLI in-process with a temp campaign."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ENGINE = Path(__file__).resolve().parents[1] / "bugboss.py"

sys.path.insert(0, str(ENGINE.parent))

import bugboss  # noqa: E402


class Result:
    def __init__(self, code, out, err):
        self.code = code
        self.out = out
        self.err = err

    @property
    def ok(self):
        return self.code == 0


def run(*args, campaign=None, env=None, stdin=None):
    """Run bugboss.main(argv) in-process and capture everything."""
    argv = list(args)
    if campaign is not None:
        argv = ["--campaign", str(campaign)] + argv
    variables = {"BUGBOSS_NOW": "2026-12-01T10:00:00+00:00"}
    if env:
        variables.update(env)
    out, err = io.StringIO(), io.StringIO()
    try:
        with mock.patch.dict(os.environ, variables):
            if stdin is not None:
                with mock.patch("sys.stdin", io.StringIO(stdin)):
                    with contextlib.redirect_stdout(out), \
                            contextlib.redirect_stderr(err):
                        code = bugboss.main(argv)
            else:
                with contextlib.redirect_stdout(out), \
                        contextlib.redirect_stderr(err):
                    code = bugboss.main(argv)
    except SystemExit as exc:  # argparse --version etc.
        code = exc.code if isinstance(exc.code, int) else 0
    return Result(code, out.getvalue(), err.getvalue())


class CampaignCase(unittest.TestCase):
    """A test case with its own empty campaign directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bugboss-test-")
        self.campaign = Path(self._tmp.name) / "campaign"
        self.addCleanup(self._tmp.cleanup)

    def read_json(self, relpath):
        return json.loads((self.campaign / relpath).read_text(encoding="utf-8"))

    def read_text(self, relpath):
        return (self.campaign / relpath).read_text(encoding="utf-8")

