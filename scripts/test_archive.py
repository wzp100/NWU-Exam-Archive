"""核对卷别标记在生成卷头、目录和缺省说明中的呈现。"""
import unittest
from pathlib import Path

from archive import anchor, catalog_page, heading, readme_table, table, title, variant_label


class VariantTest(unittest.TestCase):
    def test_letters_and_descriptions(self):
        self.assertEqual(variant_label('A'), 'A 卷')
        self.assertEqual(variant_label('B'), 'B 卷')
        for text in ('卷别未显示', '原图模糊'):
            self.assertEqual(variant_label(text), f'（{text}）')

    def test_missing_variant_in_catalog_and_header(self):
        row = dict(id='example', course='示例', year='2024–2025', term=2, exam='期中',
                   variant='卷别未显示', dept='出题院系未显示', author='原图未显示',
                   date='原图未显示', topics='概率', note='卷头未注明卷别。',
                   paper='exams/示例/卷别未显示', answer=None, layout='v2')
        self.assertEqual(heading(row), '2024–2025 学年 第2学期 期中 （卷别未显示）')
        header = title(row, 'paper', Path(row['paper']))
        self.assertIn('{2024–2025 学年　第 2 学期}{期中考试}', header)
        self.assertIn('卷别未显示', header)
        catalog = table([row])
        self.assertEqual(catalog.count('（卷别未显示）'), 2)
        self.assertNotIn('卷别未显示 卷', catalog)

        row['variant'] = '未列卷别'
        self.assertEqual(heading(row), '2024–2025 学年 第2学期 期中考试')
        header = title(row, 'paper', Path(row['paper']))
        self.assertIn('{期中考试}', header)
        self.assertNotIn('未列卷别', header)
        self.assertEqual(table([row]).count('期中考试'), 2)
        self.assertNotIn('（未列卷别）', table([row]))
        row['variant'] = 'B'
        self.assertTrue(heading(row).endswith('期中 B 卷'))

    def test_readme_three_per_row_and_catalog_page(self):
        base = dict(term=1, exam='期末', variant='A', dept='数学学院', author='教师组',
                    date='2024-12-01', topics='极限', note='闭卷。', answer=None)
        rows = [
            dict(base, id='c1', course='微积分（第一层次）', year='2024–2025', paper='exams/a/1'),
            dict(base, id='c2', course='微积分（第一层次）', year='2023–2024', paper='exams/a/2'),
            dict(base, id='c3', course='数字信号处理', year='2025–2026', paper='exams/b/1'),
            dict(base, id='c4', course='线性代数', year='2020–2021', paper='exams/c/1'),
            dict(base, id='c5', course='数据库系统', year='2022–2023', paper='exams/d/1'),
        ]
        summary = readme_table(rows)
        self.assertIn('| 课程 | 学年 | 课程 | 学年 | 课程 | 学年 |', summary)
        self.assertIn(f'[微积分（第一层次）](CATALOG.md#{anchor("微积分（第一层次）")})', summary)
        self.assertIn('2024–2025、2023–2024', summary)
        table_rows = [line for line in summary.splitlines() if line.startswith('| ')]
        # Header + 2 data rows (4 courses -> 3 + 1 padded)
        self.assertEqual(len(table_rows), 3)
        self.assertEqual(table_rows[-1].count('|'), 7)
        page = catalog_page(rows)
        self.assertIn('# 西北大学试卷完整目录', page)
        self.assertIn('## 微积分（第一层次）', page)


if __name__ == '__main__':
    unittest.main()
