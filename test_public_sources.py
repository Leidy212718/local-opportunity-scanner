import unittest
from unittest.mock import patch
import public_sources as public
from scanner import build_market, render


class CollectionTest(unittest.TestCase):
    def tearDown(self):
        public.district_rows.cache_clear()

    @patch('public_sources.fetch')
    def test_realistic_duplicate_and_failed_map(self, fetch):
        row = '<tr><td>Well Co</td><td>Ocala</td><td>FL</td><td>555-0123</td></tr>'
        fetch.side_effect = ['<table><tr><th>Doing Business As Name</th><th>City</th><th>State</th><th>Phone</th></tr>' + row*2 + row.replace('Ocala','Tampa') + '</table>', TimeoutError('timeout')]
        m = build_market('Ocala FL', 'well drilling', {}, {}, False, '', True)
        text = render(m)
        self.assertIn('Well Co | 2 | listed', text)
        self.assertNotIn('555-0123', text)
        self.assertIn('unavailable', text)
        self.assertIn('0/5', text)
        self.assertFalse(public.wells('Miami'))

    @patch('public_sources.time.sleep')
    @patch('public_sources.fetch', return_value='{"elements":[{"type":"relation","id":1},{"type":"node","id":2,"tags":{"name":"Dental Office"}}]}')
    def test_map(self, fetch, sleep):
        records = public.collect('Austin, TX', 'dentists')[0]['records']
        self.assertEqual(records[0]['name'], 'Dental Office')
        self.assertFalse(records[0]['contact_listed'])

    @patch('public_sources.fetch')
    def test_offline(self, fetch):
        build_market('Ocala FL', 'well drilling', {}, {}, False, '')
        fetch.assert_not_called()
