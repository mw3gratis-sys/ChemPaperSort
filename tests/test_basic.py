import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
import chempapersort as app


class Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / 'out'
        self.a = self.root / 'a.pdf'
        self.a.write_bytes(b'example')

    def rows(self):
        with (self.out / 'index.csv').open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))

    @patch('chempapersort.PdfReader')
    def test_second_page(self, reader):
        reader.return_value.pages = [Mock(), Mock()]
        reader.return_value.pages[1].extract_text.return_value = 'doi: 10.1234/abc.'
        reader.return_value.pages[0].extract_text.return_value = ''
        self.assertEqual(app.doi_of(self.a), '10.1234/abc')

    @patch('chempapersort.doi_of', return_value='')
    def test_duplicates(self, extract):
        (self.root / 'b.PDF').write_bytes(self.a.read_bytes())
        app.organize(self.root, self.out)
        self.assertEqual([r['duplicate'] for r in self.rows()], ['no', 'yes'])
        self.assertEqual(len(list(self.out.glob('*.pdf'))), 1)
        self.assertEqual(self.a.read_bytes(), b'example')

    def test_existing_output(self):
        with self.assertRaises(FileExistsError):
            app.organize(self.root, self.root)

    @patch('chempapersort.doi_of', return_value='10.1234/test')
    @patch('chempapersort.requests.get', side_effect=app.requests.Timeout)
    def test_timeout(self, get, extract):
        app.organize(self.root, self.out)
        self.assertEqual(self.rows()[0]['status'], 'lookup failed')

    @patch('chempapersort.doi_of', return_value='10.1234/test')
    @patch('chempapersort.requests.get')
    def test_offline(self, get, extract):
        app.organize(self.root, self.out, True)
        get.assert_not_called()

    @patch('chempapersort.doi_of', return_value='10.1234/test')
    @patch('chempapersort.requests.get')
    def test_collisions(self, get, extract):
        get.return_value.json.return_value = {'message': {
            'author': [{'family': 'Doe'}], 'published': {'date-parts': [[2026]]},
            'title': ['Test / paper']}}
        (self.root / 'b.pdf').write_bytes(b'different')
        app.organize(self.root, self.out)
        self.assertEqual(self.rows()[1]['output'], 'Doe_2026_Test_paper_2.pdf')
