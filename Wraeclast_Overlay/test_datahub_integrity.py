import tempfile
import unittest
from urllib.error import HTTPError
from unittest.mock import patch
import datahub

TREE = {'nodes': {'1': {'name': 'Test'}}}

class CacheIntegrityTests(unittest.TestCase):
    def test_cached_data_is_revalidated_for_requested_kind(self):
        with tempfile.TemporaryDirectory() as folder:
            url = 'https://example.test/data'
            cache = datahub.Cache(folder, lambda u, h: (TREE, {}))
            cache.get(url, 'tree', 60)
            cache.fetch = lambda u, h: (_ for _ in ()).throw(OSError('offline'))
            value, status = cache.get(url, 'leagues', 60)
            self.assertIsNone(value)
            self.assertIn('sem cache', status)

    def test_new_cache_has_schema_version_and_kind(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = datahub.Cache(folder, lambda u, h: (TREE, {}))
            value, _ = cache.get('https://example.test/tree', 'tree', 60)
            self.assertEqual(value['schema_version'], 1)
            self.assertEqual(value['kind'], 'tree')

    def test_corrupt_metadata_is_a_cache_miss(self):
        with tempfile.TemporaryDirectory() as folder:
            url='https://example.test/tree'; cache=datahub.Cache(folder,lambda u,h:(TREE,{}))
            for key,value in [('maxage','bad'),('checked',True),('fetched',-1),('etag','a\nb')]:
                valid={'url':url,'kind':'tree','checked':1,'fetched':1,'data':TREE};valid[key]=value
                cache.write(url,valid);self.assertIsNone(cache.read(url))
                result,status=cache.get(url,'tree',60);self.assertEqual(result['data'],TREE);self.assertEqual(status,'atualizado')

    def test_http_error_response_is_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            error = HTTPError('https://example.test/tree', 429, 'rate', {}, None)
            with patch.object(error, 'close', wraps=error.close) as close:
                cache = datahub.Cache(folder, lambda u, h: (_ for _ in ()).throw(error))
                cache.get('https://example.test/tree', 'tree', 60)
                close.assert_called_once()

if __name__ == '__main__':
    unittest.main()
