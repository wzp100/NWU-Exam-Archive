"""验证导出范围、命名、完整性及既有文件保护。"""
import io
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import BadZipFile, ZipFile, ZipInfo

if __package__:
    from . import export_exams as export
else:
    import export_exams as export


ROW = dict(id='demo', course='课程', year='2023–2024', term=2, exam='期末', variant='A',
           paper='exams/课程/A卷', answer='exams/课程/A卷参考答案')
PDF = b'%PDF-1.5\nexample\n%%EOF\n'


class ExportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / '源.pdf'
        self.source.write_bytes(PDF)
        self.files = {'试卷.pdf': self.source}
        self.dest = self.root / '中文 试卷.1'
        self.package = self.root / '中文 试卷.1.zip'

    def test_uncertain_school_year(self):
        row = dict(ROW, year='学年待核', term=None, yearCandidates=['2012–2013', '2022–2023'])
        names = export.mapping([row])
        self.assertIn('课程 学年待核（2012-2013、2022-2023） 学期未列 期末 A卷 试卷.pdf', names)

    def test_mapping(self):
        missing = dict(ROW, variant='卷别未显示', year='2023-2024')
        files = export.mapping([ROW, missing, dict(ROW, answer=None)])
        self.assertEqual(len(files), 4)
        self.assertEqual(files['课程 2023-2024学年 第2学期 期末 A卷 试卷.pdf'],
                         export.archive.ROOT / 'exams/课程/A卷/课程-A卷.pdf')
        self.assertIn('课程 2023-2024学年 第2学期 期末 卷别未显示 参考答案.pdf', files)
        for bad in (ROW, dict(ROW, paper='incoming/资料'), dict(ROW, answer='exams/../资料'),
                    dict(ROW, course='课程:无效')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                export.mapping([ROW, bad])

    def test_tags_distinguish_drafts_and_midterms_omit_variant(self):
        drafts = [dict(ROW, exam='考试类型未列', tag=tag) for tag in ('整理稿一', '整理稿二')]
        midterm = dict(ROW, exam='期中', tag='2022级', variant='未列卷别')
        recall = dict(ROW, exam='期末（2024 年回忆提纲）', tag='2024年回忆提纲')
        names = export.mapping([*drafts, midterm, recall])
        for label in ('考试类型未列 整理稿一 A卷', '考试类型未列 整理稿二 A卷',
                      '期中 2022级', '期末（2024 年回忆提纲） A卷'):
            for kind in ('试卷', '参考答案'):
                self.assertIn(f'课程 2023-2024学年 第2学期 {label} {kind}.pdf', names)
        with self.assertRaisesRegex(ValueError, '重名'):
            export.mapping([*drafts, drafts[0]])

    def test_cli_selects_only_requested_pairs(self):
        rows = [ROW, dict(ROW, id='other', course='另一门'), dict(ROW, id='partial', answer=None)]
        with (patch.object(export.archive, 'records', return_value=rows),
              patch.object(export, 'export_pdfs', return_value=(self.dest, self.package)) as save,
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            args = ['--output', str(self.dest)]
            export.main(args)
            save.assert_called_with(export.mapping(rows[:2]), self.dest)
            export.main([*args, '--id', 'demo', '--id', 'demo'])
            save.assert_called_with(export.mapping([ROW]), self.dest)
            for bad in ([], [*args, '--id', 'partial'], [*args, '--id', 'demo', '--id', 'unknown']):
                with self.assertRaises(SystemExit):
                    export.main(bad)
            self.assertEqual(save.call_count, 2)

    def test_catalog_export_round_trip(self):
        """用真实目录验证卷别、文件名和全部成套 PDF，产物仅存于测试临时目录。"""
        rows = [row for row in export.archive.records() if row.get('answer')]
        files = export.mapping(rows)
        self.assertTrue(rows)
        self.assertEqual(len(files), 2 * len(rows))
        courses = tuple(row['course'] + ' ' for row in rows)
        papers = {n.removesuffix(' 试卷.pdf') for n in files if n.endswith(' 试卷.pdf')}
        answers = {n.removesuffix(' 参考答案.pdf') for n in files if n.endswith(' 参考答案.pdf')}
        self.assertEqual(len(papers), len(rows))
        self.assertEqual(papers, answers)
        folder, package = export.export_pdfs(files, self.dest)
        with ZipFile(package) as z:
            self.assertEqual(len(z.infolist()), len(files))
            for name, source in files.items():
                self.assertTrue(name.startswith(courses), name)
                self.assertEqual(z.read(f'{folder.name}/{name}'), source.read_bytes())

    def test_only_named_files_and_verified_reuse(self):
        (self.root / '旁边的素材.pdf').write_bytes(PDF)
        files = {**self.files, '同内容另一个名字.pdf': self.source}
        folder, package = export.export_pdfs(files, self.dest)
        self.assertEqual((folder, package), (self.dest, self.package))
        self.assertEqual({p.name for p in folder.iterdir()}, files.keys())
        with ZipFile(package) as z:
            self.assertEqual(set(z.namelist()), {f'{folder.name}/{name}' for name in files})
            for entry in z.namelist():
                self.assertEqual(z.read(entry), PDF)
        with (patch.object(export.shutil, 'copyfileobj', side_effect=AssertionError),
              patch.object(ZipFile, 'write', side_effect=AssertionError)):
            export.export_pdfs(files, folder)

    def test_invalid_or_conflicting_names(self):
        for name in ('../坏.pdf', 'a/b.pdf', r'a\b.pdf', 'x:y.pdf', 'AUX.pdf', '空.pdf ',
                     '异常\n.pdf', '非文档.jpg', 'NUL.旧.pdf', 'CONIN$.pdf', 'a*.pdf'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                export.export_pdfs({name: self.source}, self.dest)
        for names in ((), ('A.pdf', 'a.PDF'), ('é.pdf', 'e\u0301.pdf')):
            with self.assertRaises(ValueError):
                export.export_pdfs(dict.fromkeys(names, self.source), self.dest)
        self.assertFalse(self.dest.exists())

    def test_missing_or_invalid_sources_fail_before_writing(self):
        for bad in (None, b'not a pdf', b'%PDF-1.5\nunfinished'):
            path = self.root / '坏.pdf'
            if bad is not None:
                path.write_bytes(bad)
            with self.assertRaises(ValueError):
                export.export_pdfs({**self.files, '另一个.pdf': path}, self.dest)
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.package.exists())

    def test_preserve_renamed_changed_or_extra_files(self):
        self.dest.mkdir()
        for name, content in (('改名.pdf', PDF), ('试卷.pdf', PDF.replace(b'example', b'changed'))):
            file = self.dest / name
            file.write_bytes(content)
            with self.assertRaises(ValueError):
                export.export_pdfs(self.files, self.dest)
            self.assertEqual(file.read_bytes(), content)
            file.unlink()
        (self.dest / '试卷.pdf').write_bytes(PDF)
        (self.dest / '多余.txt').touch()
        with self.assertRaises(ValueError):
            export.export_pdfs(self.files, self.dest)
        self.assertFalse(self.package.exists())

    def test_reject_wrong_or_unsafe_existing_zip(self):
        name = f'{self.dest.name}/试卷.pdf'
        link = ZipInfo(name)
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.package.write_bytes(b'invalid')
        with self.assertRaises(BadZipFile):
            export.export_pdfs(self.files, self.dest)
        for entries in ([], [(name, b'wrong')], [(name, PDF.replace(b'example', b'changed'))],
                        [(link, PDF)], [(name, PDF), ('extra.txt', b'')], [('../escape.pdf', PDF)]):
            with ZipFile(self.package, 'w') as z:
                for item, content in entries:
                    z.writestr(item, content)
            before = self.package.read_bytes()
            with self.assertRaises(ValueError):
                export.export_pdfs(self.files, self.dest)
            self.assertEqual(self.package.read_bytes(), before)
            self.assertFalse(self.dest.exists())

    def test_symlinks(self):
        link = self.root / '链接.pdf'
        try:
            link.symlink_to(self.source)
        except OSError as exc:
            self.skipTest(f'系统不允许创建符号链接：{exc}')
        with self.assertRaises(ValueError):
            export.export_pdfs({'文件.pdf': link}, self.dest)
        alias = self.root / '目录链接'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            export.export_pdfs(self.files, alias / '导出')
        self.package.symlink_to(self.root / '不存在')
        with self.assertRaises(ValueError):
            export.export_pdfs(self.files, self.dest)
        self.assertFalse(self.dest.exists())

    def test_failure_rolls_back_only_new_files(self):
        with patch.object(ZipFile, 'write', side_effect=OSError('模拟中断')):
            with self.assertRaises(OSError):
                export.export_pdfs(self.files, self.dest)
            self.assertFalse(self.dest.exists())
            self.assertFalse(self.package.exists())
            self.dest.mkdir()
            (self.dest / '试卷.pdf').write_bytes(PDF)
            with self.assertRaises(OSError):
                export.export_pdfs(self.files, self.dest)
            self.assertEqual((self.dest / '试卷.pdf').read_bytes(), PDF)
            self.assertFalse(self.package.exists())


if __name__ == '__main__':
    unittest.main()
