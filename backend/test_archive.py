import unittest
import archive

class ArchiveTests(unittest.TestCase):
    def test_filter_and_minimize(self):
        item = dict(home='A', away='B', league='L', kick='2026-12-30T16:00:00+03:00',
                    score='0-0', forecast=None)
        self.assertEqual(archive.payload([dict(item, extra='private'),
                                         dict(item, conflict=True),
                                         dict(item, kick=None)]), [item])
