import unittest
from copy import deepcopy
from crawler import parse_candidate

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.node = {'post_id':'123','group_id':'456','actors':[{'id':'789'}], 'creation_time':1760000000,'message':{'text':'小雪'},'attachments':[{'media':{'__typename':'Photo','image':{'uri':'https://scontent.fbcdn.net/a.jpg','width':800}}}]}
    def parse(self):
        return parse_candidate(self.node,'456','789')
    def test_valid(self):
        r,e=self.parse(); self.assertIsNone(e); self.assertEqual(r['status'],'pending'); self.assertEqual(r['image_urls'],['https://scontent.fbcdn.net/a.jpg']); self.assertEqual(r['images'],[])
    def test_prefers_largest_variant_of_same_photo(self):
        media = self.node["attachments"][0]["media"]
        media["viewer_image"] = {"uri": "https://scontent.fbcdn.net/a.jpg?size=large", "width": 1200}
        record, rejection = self.parse()
        self.assertIsNone(rejection)
        self.assertEqual(record["image_urls"], ["https://scontent.fbcdn.net/a.jpg?size=large"])

    def test_wrong_group(self):
        self.node['group_id']='999'; self.assertIsNone(self.parse()[0])
    def test_wrong_author(self):
        self.node['actors'][0]['id']='999'; self.assertIsNone(self.parse()[0])
    def test_missing_id(self):
        del self.node['post_id']; self.assertIsNone(self.parse()[0])
    def test_conflict(self):
        self.node['id']='124'; self.assertIsNone(self.parse()[0])
    def test_no_image(self):
        self.node['attachments']=[]; self.assertEqual(self.parse()[0]['status'],'no_image')
    def test_profile(self):
        self.node['attachments'][0]['media']['__typename']='User'; self.assertEqual(self.parse()[0]['image_urls'],[])
    def test_video(self):
        self.node['attachments'][0]['media']['__typename']='Video'; self.assertEqual(self.parse()[0]['image_urls'],[])
    def test_missing_date(self):
        del self.node['creation_time']; self.assertEqual(self.parse()[0]['status'],'missing_date')
    def test_no_han(self):
        self.node['message']['text']='hello'; self.assertEqual(self.parse()[0]['status'],'skipped')
    def test_author_conflict(self):
        self.node['author']={'id':'999'}; self.assertIsNone(self.parse()[0])
