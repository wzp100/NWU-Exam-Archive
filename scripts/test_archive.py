"""核对卷别标记在生成卷头、目录和缺省说明中的呈现。"""
import unittest
from pathlib import Path

from archive import heading, table, title, variant_label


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
                   paper='exams/示例/卷别未显示', answer=None)
        self.assertEqual(heading(row), '2024–2025 学年 第2学期 期中 （卷别未显示）')
        self.assertIn(heading(row), title(row, 'paper', Path(row['paper'])))
        catalog = table([row])
        self.assertEqual(catalog.count('（卷别未显示）'), 2)
        self.assertNotIn('卷别未显示 卷', catalog)


if __name__ == '__main__':
    unittest.main()
