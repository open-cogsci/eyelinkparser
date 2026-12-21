"""Regression tests for safe .tar.xz extraction."""

import io
import os
import tarfile
import tempfile
import unittest

from eyelinkparser._eyelinkparser import EyeLinkParser


class ConvertFileTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        # convert_file() only needs the temp-file registry, so avoid
        # running the full parser initialisation.
        self.parser = object.__new__(EyeLinkParser)
        self.parser._temp_files = []

    def _convert(self, members):
        archive = os.path.join(self._tmp.name, 'recording.tar.xz')
        with tarfile.open(archive, 'w:xz') as tf:
            for member in members:
                tf.addfile(*member)
        return list(self.parser.convert_file(archive))

    @staticmethod
    def _file(name, data=b'recording'):
        info = tarfile.TarInfo(name)
        info.size = len(data)
        return info, io.BytesIO(data)

    @staticmethod
    def _link(name, target, link_type):
        info = tarfile.TarInfo(name)
        info.type = link_type
        info.linkname = target
        return info, None

    def test_nested_regular_file_is_extracted(self):
        paths = self._convert([self._file('nested/recording.asc')])
        self.assertEqual(len(paths), 1)
        self.assertTrue(paths[0].endswith(
            os.path.join('nested', 'recording.asc')))
        with open(paths[0], 'rb') as f:
            self.assertEqual(f.read(), b'recording')

    def test_traversal_and_absolute_members_are_skipped(self):
        outside = os.path.join(self._tmp.name, 'outside.asc')
        paths = self._convert([
            self._file('../evil.asc', b'evil'),
            self._file('nested/../../evil.asc', b'evil'),
            self._file(outside, b'evil'),
            self._file('..\\..\\evil.asc', b'evil'),
            self._file('recording.asc'),
        ])
        self.assertEqual(len(paths), 1)
        self.assertTrue(paths[0].endswith('recording.asc'))
        self.assertFalse(os.path.exists(outside))

    def test_link_and_directory_members_are_skipped(self):
        directory = tarfile.TarInfo('nested/')
        directory.type = tarfile.DIRTYPE
        paths = self._convert([
            (directory, None),
            self._link('link.asc', '/etc/passwd', tarfile.SYMTYPE),
            self._link('hard.asc', 'recording.asc', tarfile.LNKTYPE),
            self._file('nested/recording.asc'),
        ])
        self.assertEqual(len(paths), 1)
        self.assertFalse(os.path.islink(paths[0]))
        self.assertTrue(os.path.isfile(paths[0]))


if __name__ == '__main__':
    unittest.main()
