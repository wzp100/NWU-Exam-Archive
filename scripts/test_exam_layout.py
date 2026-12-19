"""检查新版卷首、空缺状态、链接与新旧模板隔离。"""
import unittest
from pathlib import Path

from archive import records, title


class TemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = records()

    def header(self, kind='paper', **changes):
        row = dict(self.rows[0], layout='v2')
        row.update(changes)
        return title(row, kind, Path(row[kind]))

    def test_does_not_change_legacy_title(self):
        original = next(r for r in self.rows if r['id'] == 'dsp-23')
        row = {k: v for k, v in original.items() if k != 'layout'}
        self.assertNotIn(r'\NWSetup', title(row, 'paper', Path(row['paper'])))

    def test_no_variant_and_no_school_on_original(self):
        h = self.header(exam='期中', variant='未列卷别', examInfo={'school': '原卷未列'})
        self.assertIn('{期中考试}', h)
        self.assertNotIn('未列卷别', h)
        self.assertIn('出题院系、出题人、出题日期', h)
        self.assertIn('西北大学试卷存档计划', h)
        self.assertIn('原卷未列校名', h)

    def test_missing_and_blank_are_different(self):
        h = self.header(variant='卷别未勾选', dept='原卷留空', author='原图未显示',
                        date='原件模糊', exam='本科考试')
        self.assertIn('{本科考试}', h)
        self.assertIn('卷别未勾选', h)
        self.assertIn('出题院系栏留空', h)
        self.assertIn('原图未显示出题人', h)
        self.assertIn('出题日期字迹模糊', h)

    def test_roles_and_dates(self):
        info = dict(mode='闭卷', minutes=120, points=100, copies='原卷留空', examDate='2024-01-02')
        h = self.header(variant='B', date='2023-12-01', examInfo=info)
        for t in ['期末考试（B 卷）', '120 分钟', '满分 100 分', r'{印数}{\NWPrintBlank}',
                  r'{出题日期}{\mbox{2023-12-01}}', r'\mbox{考试日期 2024-01-02}']:
            self.assertIn(t, h)
        self.assertNotIn('非官方', h)
        self.assertNotIn('OpenAI', h)
        self.assertIn('原稿署名甲，校订乙', self.header('answer', credit='原稿署名甲，校订乙'))
        self.assertIn('OpenAI GPT-6（Codex）', self.header('answer', credit='OpenAI Codex（GPT-6）'))

    def test_two_aligned_rows_and_separate_credit(self):
        for kind in ('paper', 'answer'):
            header = self.header(kind, dept='通信工程系', author='甲、乙', date='2024-01-01',
                                 examInfo={'copies': '230 份'})
            self.assertIn(r'\NWMetaRow{出题院系}{通信工程系}{出题日期}{\mbox{2024-01-01}}', header)
            self.assertIn(r'\NWMetaRow{出题人}{\mbox{甲}、\allowbreak \mbox{乙}}{印数}{230 份}', header)
            self.assertEqual(r'\NWMetaFull{解析校订}' in header, kind == 'answer')

    def test_two_dates_have_their_own_line(self):
        header = self.header(dept='物理系', author='教师组',
                             date='2016-12-22（第 1 页）、2016-12-20（第 2 页）')
        self.assertIn(r'\NWMetaFull{出题日期}{\mbox{2016-12-22（第 1 页）}', header)
        self.assertIn(r'\mbox{2016-12-20（第 2 页）}', header)
        self.assertNotIn('印数', header)

    def test_reject_bad_info(self):
        for bad in [{'minutes': -1}, {'points': True}, {'mode': r'\input{bad}'},
                    {'copies': '5%'}, {'mode': '开卷\n'}, {'school': '待核'},
                    {'examDate': '2024-02-31'}, {'duration': 120}]:
            with self.subTest(info=bad), self.assertRaises(ValueError):
                self.header(examInfo=bad)

    def test_all_existing_records_can_supply_metadata(self):
        for row in self.rows:
            for kind in ('paper', 'answer'):
                if not row.get(kind):
                    continue
                folder = Path(row[kind])
                text = title(dict(row, layout='v2'), kind, folder)
                self.assertIn(r'\NWSetup{' + kind + '}', text)
                self.assertIn('../' * len(folder.parts) + 'common/gitee-project.png', text)
                self.assertIn(row['course'], text)
                self.assertEqual('非官方' in text, kind == 'answer')


if __name__ == '__main__':
    unittest.main()
