"""Flask 路由集成自测（不依赖网络，使用临时 SQLite）。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import create_app  # noqa: E402


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db_path = os.path.join(self.tmp.name, 'test.db')
        self.app = create_app(db_path)
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def _create(self, left, right, title='测试卷'):
        r = self.client.post('/volumes', data={
            'title': title, 'left_text': left, 'right_text': right})
        self.assertEqual(r.status_code, 302)
        return int(r.headers['Location'].rstrip('/').split('/')[-1])

    def test_index_and_reader(self):
        vid = self._create('道可道', '道可道')
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        r = self.client.get(f'/volumes/{vid}')
        self.assertEqual(r.status_code, 200)
        # 录文以内嵌 JSON（tojson 转义）下发
        self.assertIn('left_text', r.get_data(as_text=True))
        data = self.client.get(
            f'/api/volumes/{vid}/analyze').get_json()
        self.assertEqual(data['left_text'], '道可道')

    def test_analyze_structure(self):
        vid = self._create('aaa', 'aa')
        r = self.client.get(f'/api/volumes/{vid}/analyze')
        data = r.get_json()
        self.assertEqual(data['stats']['total_pairs'], 2)
        self.assertEqual(data['stats']['certain_count'], 0)
        self.assertEqual(data['stats']['candidate_count'], 4)
        self.assertEqual(data['pins'], [])

    def test_pin_ok_and_persist(self):
        vid = self._create('甲乙甲', '甲甲乙')
        r = self.client.post(f'/api/volumes/{vid}/pins', json={
            'left_idx': 2, 'right_idx': 1})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.get_json()['ok'])
        # 钉定进入确定集并落库
        r2 = self.client.get(f'/api/volumes/{vid}/analyze').get_json()
        self.assertIn({'left_idx': 2, 'right_idx': 1}, r2['pins'])
        self.assertTrue(any(c['left_idx'] == 2 and c['right_idx'] == 1
                            and c['pinned'] for c in r2['certain']))

    def test_pin_shared_side_rejected_keeps_result(self):
        # 左 甲乙甲（甲在 0,2；乙在 1）  右 甲甲乙（甲在 0,1；乙在 2）
        vid = self._create('甲乙甲', '甲甲乙')
        self.client.post(f'/api/volumes/{vid}/pins',
                         json={'left_idx': 0, 'right_idx': 0})
        before = self.client.get(
            f'/api/volumes/{vid}/analyze').get_json()
        # 共左侧字：左 0 已占用，右 1 与左 0 同字
        r = self.client.post(f'/api/volumes/{vid}/pins',
                             json={'left_idx': 0, 'right_idx': 1})
        self.assertEqual(r.status_code, 409)
        body = r.get_json()
        self.assertFalse(body['ok'])
        self.assertIn('已', body['reason'])
        self.assertEqual(body['analysis']['pins'], before['pins'])
        # 共右侧字：右 0 已占用，左 2 与右 0 同字
        r2 = self.client.post(f'/api/volumes/{vid}/pins',
                              json={'left_idx': 2, 'right_idx': 0})
        self.assertEqual(r2.status_code, 409)
        self.assertIn('已', r2.get_json()['reason'])
        # 现有钉定未被改动
        self.assertEqual(
            self.client.get(f'/api/volumes/{vid}/analyze').get_json()['pins'],
            before['pins'])

    def test_pin_cross_rejected(self):
        vid = self._create('甲乙丙丁', '丁丙乙甲')
        self.client.post(f'/api/volumes/{vid}/pins',
                         json={'left_idx': 1, 'right_idx': 2})  # 乙-乙
        r = self.client.post(f'/api/volumes/{vid}/pins',
                             json={'left_idx': 2, 'right_idx': 1})  # 丙-丙 交叉
        self.assertEqual(r.status_code, 409)
        self.assertIn('交叉', r.get_json()['reason'])

    def test_pin_diff_char_rejected(self):
        vid = self._create('甲乙', '乙甲')
        r = self.client.post(f'/api/volumes/{vid}/pins',
                             json={'left_idx': 0, 'right_idx': 0})
        self.assertEqual(r.status_code, 409)
        self.assertIn('不同', r.get_json()['reason'])

    def test_unpin(self):
        vid = self._create('甲乙甲', '甲甲乙')
        self.client.post(f'/api/volumes/{vid}/pins',
                         json={'left_idx': 2, 'right_idx': 1})
        r = self.client.delete(
            f'/api/volumes/{vid}/pins/2/1')
        self.assertTrue(r.get_json()['ok'])
        self.assertEqual(r.get_json()['analysis']['pins'], [])

    def test_doubt_alternate_and_empty(self):
        # aaa/aa：左第 3 字可以落空
        vid = self._create('aaa', 'aa')
        r = self.client.get(
            f'/api/volumes/{vid}/doubt?side=L&index=2')
        data = r.get_json()
        self.assertTrue(data['ok'])
        self.assertEqual(len(data['options']), 2)
        notes = ' '.join(o['note'] for o in data['options'])
        self.assertIn('落空', notes)
        for opt in data['options']:
            self.assertEqual(len(opt['pairs']), 2)  # 都是长度 2 的最优解
        # 确定字不可查疑问
        vid2 = self._create('abc', 'abc')
        r2 = self.client.get(
            f'/api/volumes/{vid2}/doubt?side=L&index=0')
        self.assertEqual(r2.status_code, 404)

    def test_doubt_different_position(self):
        # ab/ba：左 a 可配右不同位置（实际只有一个 a；换成重字场景）
        vid = self._create('abab', 'baba')
        r = self.client.get(
            f'/api/volumes/{vid}/doubt?side=L&index=0')
        data = r.get_json()
        self.assertTrue(data['ok'], data)
        self.assertEqual(len(data['options']), 2)

    def test_length_limit(self):
        r = self.client.post('/volumes', data={
            'title': '超长', 'left_text': 'a' * 2001, 'right_text': 'a'})
        self.assertEqual(r.status_code, 400)
        r2 = self.client.post('/volumes', data={
            'title': '临界', 'left_text': 'a' * 2000,
            'right_text': ' a a '})  # 空白被剔除后为 2 字
        self.assertEqual(r2.status_code, 302)

    def test_whitespace_stripped(self):
        vid = self._create('道 可\n道', '道\t可道')
        data = self.client.get(
            f'/api/volumes/{vid}/analyze').get_json()
        self.assertEqual(data['stats']['left_len'], 3)
        self.assertEqual(data['stats']['right_len'], 3)

    def test_missing_volume_404(self):
        self.assertEqual(self.client.get('/volumes/999').status_code, 404)
        self.assertEqual(
            self.client.get('/api/volumes/999/analyze').status_code, 404)


if __name__ == '__main__':
    unittest.main(verbosity=2)
