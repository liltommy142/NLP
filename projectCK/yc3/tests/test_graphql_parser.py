import base64
import unittest

from crawler import canonical_post_id, facebook_post_id, group_post_url_parts, nested_object


class GraphQLIdTests(unittest.TestCase):
    def test_nested(self):
        self.assertEqual(nested_object({'a': {'b': 1}}, 'a'), {'b': 1})
        self.assertEqual(nested_object({'a': None}, 'a', 'b'), {})

    def test_numeric(self):
        self.assertEqual(facebook_post_id(123), '123')
        self.assertEqual(facebook_post_id('123'), '123')
        self.assertIsNone(facebook_post_id(True))

    def test_encoded(self):
        for raw in ('Post:123', 'S:456:VK:123'):
            self.assertEqual(facebook_post_id(base64.b64encode(raw.encode()).decode().rstrip('=')), '123')
        self.assertIsNone(facebook_post_id('invalid!'))

    def test_url(self):
        self.assertEqual(group_post_url_parts('https://www.facebook.com/groups/456/posts/123/?x=1'), ('456', '123'))
        self.assertIsNone(group_post_url_parts('https://example.com/groups/456/posts/123/'))

    def test_canonical(self):
        self.assertEqual(canonical_post_id({'post_id': '123', 'group_id': '456'}, '456', scoped=False), '123')

    def test_conflict(self):
        self.assertIsNone(canonical_post_id({'post_id': '123', 'url': 'https://www.facebook.com/groups/456/posts/124/'}, '456', scoped=True))

    def test_wrong_group(self):
        self.assertIsNone(canonical_post_id({'post_id': '123', 'group_id': '789'}, '456', scoped=True))

    def test_scope(self):
        self.assertIsNone(canonical_post_id({'post_id': '123'}, '456', scoped=False))
        self.assertEqual(canonical_post_id({'post_id': '123'}, '456', scoped=True), '123')

    def test_story(self):
        node = {'comet_sections': {'content': {'story': {'post_id': '123', 'group_id': '456'}}}}
        self.assertEqual(canonical_post_id(node, '456', scoped=False), '123')


if __name__ == '__main__':
    unittest.main()
