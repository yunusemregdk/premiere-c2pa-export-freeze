#!/usr/bin/env python3
"""Tests for scripts/prproj_relink.py on a tiny made-up project.

Run: python3 tests/test_prproj_relink.py
Works in a new temporary folder, which it leaves for the system to clean up.
"""
import contextlib
import gzip
import html
import io
import os
import struct
import sys
import tempfile
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import prproj_relink  # noqa: E402


def box(kind, payload):
    return struct.pack(">I", 8 + len(payload)) + kind + payload


CLEAN = box(b"ftyp", b"isom\0\0\0\0isom") + box(b"mdat", b"c2pa" * 9)
SIGNED = CLEAN + box(b"uuid", bytes.fromhex("d8fec3d61b0e483c92975828877ec481") + b"m" * 9)
AMP, ACCENT = "Tom & Jerry's.mp4", "\u015e\u00f6len \u0130.mp4"


def media(uid, path):
    path = html.escape(path, quote=False)
    return ('\t<Media ObjectUID="%s" ClassID="x" Version="31">\n'
            "\t\t<RelativePath>./old</RelativePath>\n"
            "\t\t<ContentCredentialsInfo>4108</ContentCredentialsInfo>\n"
            "\t\t<CCManifestLocation>1</CCManifestLocation>\n"
            "\t\t<CCFileModTime>1000000</CCFileModTime>\n"
            "\t\t<ActualMediaFilePath>%s</ActualMediaFilePath>\n"
            "\t\t<FilePath>%s</FilePath>\n\t</Media>\n" % (uid, path, path))


class Relink(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="prproj_relink_test_")
        for folder, data in (("media", SIGNED), ("clean", CLEAN), ("signed", SIGNED)):
            os.makedirs(self.p(folder, "a"))
            for name in (AMP, ACCENT):
                with open(self.p(folder, "a", name), "wb") as fh:
                    fh.write(data)
        # Two items share one file; one path is NFD; one has no copy.
        nfd = unicodedata.normalize("NFD", self.p("media", "a", ACCENT))
        self.xml = ('<?xml version="1.0" encoding="UTF-8" ?>\n<PremiereData Version="3">\n'
                    '\t<Clip><Media ObjectURef="1"/></Clip>\n'
                    + media(1, self.p("media", "a", AMP)) + media(2, nfd)
                    + media(3, self.p("media", "a", "missing.mp4"))
                    + media(4, self.p("media", "a", AMP))
                    + '\t<VideoClipTrackItem ObjectID="9"/>\n</PremiereData>\n')
        with open(self.p("Film.prproj"), "wb") as fh:
            fh.write(gzip.compress(self.xml.encode("utf-8")))
        self.out = self.p("Film_noC2PA.prproj")

    def p(self, *names):
        return os.path.join(self.dir, *names)

    def run_it(self, dst, *extra):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                code = prproj_relink.main(
                    [self.p("Film.prproj"), self.p("media"), self.p(dst), *extra])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def test_relinks_every_item_and_nothing_else(self):
        code, out = self.run_it("clean")
        self.assertEqual(code, 0)
        self.assertIn("RELINK\t2\ta/" + AMP, out)
        self.assertIn("NOCOPY\t1\ta/missing.mp4", out)
        with open(self.out, "rb") as fh:
            new = gzip.decompress(fh.read()).decode("utf-8")
        self.assertEqual(new.count("<ContentCredentialsInfo>"), 1)  # the missing one
        self.assertEqual(new.count("<RelativePath>./clean/a/"), 3)
        self.assertIn("Tom &amp; Jerry's", new)
        stamp = int(os.stat(self.p("clean", "a", AMP)).st_mtime) * 1000000
        self.assertIn("<CCFileModTime>%d</CCFileModTime>" % stamp, new)
        self.assertEqual(prproj_relink.fingerprint(new), prproj_relink.fingerprint(self.xml))

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_it("clean", "--dry-run")[0], 0)
        self.assertFalse(os.path.exists(self.out))

    def test_refuses_copies_that_still_carry_c2pa(self):
        code, out = self.run_it("signed")
        self.assertEqual(code, 1)
        self.assertIn("FAIL\tcopy-is-C2PA", out)
        self.assertFalse(os.path.exists(self.out))

    def test_never_overwrites(self):
        with open(self.out, "wb") as fh:
            fh.write(b"precious")
        self.assertEqual(self.run_it("clean")[0], 2)
        with open(self.out, "rb") as fh:
            self.assertEqual(fh.read(), b"precious")


if __name__ == "__main__":
    unittest.main()
