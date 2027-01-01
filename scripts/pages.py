"""把已核验的正式 PDF 和同源 PDF.js 组装为 GitHub Pages 站点。"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

from archive import ROOT, docs, pdf, records
from exam_layout import MISSING, school_name
from exam_paths import course_parts, exam_kind

WORK = ROOT / 'tmp' / 'pages'
SITE = WORK / 'site'
VERSION = '6.5.438'
DIST = f'pdfjs-{VERSION}-legacy-dist.zip'
SHA256 = '55138aa33b5f1f6f68809895338b947f395f344eb6381d424b2420d6daa6a844'


def viewer():
    dist = WORK / DIST
    if not dist.exists():
        subprocess.run(['curl', '-fsSL', '--retry', '3', '-o', str(dist),
                        f'https://github.com/mozilla/pdf.js/releases/download/v{VERSION}/{DIST}'],
                       check=True)
    if hashlib.sha256(dist.read_bytes()).hexdigest() != SHA256:
        raise ValueError(f'PDF.js 校验失败，请核实 {dist} 后再构建')
    with ZipFile(dist) as z:
        z.extractall(SITE / 'pdfjs', [f for f in z.namelist() if not f.endswith(('.pdf', '.map'))])
    web = SITE / 'pdfjs/web'
    # 保留上游许可证并标明修改。试卷阅读无需编辑器或 PDF 内嵌脚本。
    js = (web / 'viewer.mjs').read_text(encoding='utf-8')
    for old, new in [
        ('lang: navigator.language || "en-US"', 'lang: "zh-CN"'),
        ('["enableScripting", {\n  value: true', '["enableScripting", {\n  value: false'),
        ('["annotationEditorMode", {\n  value: 0', '["annotationEditorMode", {\n  value: -1'),
        ('["sidebarViewOnLoad", {\n  value: -1', '["sidebarViewOnLoad", {\n  value: 0'),
        ('"compressed.tracemonkey-pldi-09.pdf"', '""'),
    ]:
        if js.count(old) != 1:
            raise ValueError('请复核 PDF.js 版本与选项 ' + old)
        js = js.replace(old, new)
    (web / 'viewer.mjs').write_text(
        '// Modified for NWU Exam Archive: zh-CN, no PDF scripts, editing or demo.\n' + js,
        encoding='utf-8')
    with (web / 'viewer.css').open('a', encoding='utf-8') as css:
        css.write('\n/* Modified for NWU Exam Archive */\n'
                  '#editorModeButtons {display:none!important}\n'
                  ':root {--body-bg-color:#e7ebe8;--toolbar-bg-color:#fafbf9;'
                  '--main-color:#243f38;--button-hover-color:#e1ece6;color-scheme:light}\n')


def facets(row):
    info = row.get('examInfo', {})
    school = school_name(info)
    if school in ('原卷未列', '原图未显示', '汇编未列'):
        school = '校属待核'
    kind = exam_kind(row)
    if kind in ('考试类型未列', '题页节录'):
        kind = '类型待核'
    _, levels = course_parts(row['course'])
    tag = row.get('tag', '')
    source = row['exam'] + tag
    tags = []
    if row.get('partial'):
        tags.append('残卷')
    if '回忆' in source or '记忆复写' in source:
        tags.append('回忆版')
    if '整理稿' in source:
        tags.append('整理稿')
    if '汇编' in source:
        tags.append('汇编')
    if info.get('mode') in ('开卷', '闭卷'):
        tags.append(info['mode'])
    if tag:
        tags.append(tag)
    return dict(school=school, examType=kind, tags=list(dict.fromkeys(tags + levels)),
                missingByline=row['dept'] in MISSING and row['author'] in MISSING)


def build():
    rows = records()
    if SITE.exists():
        if SITE.is_symlink() or SITE.resolve() != ROOT / 'tmp/pages/site' or not (SITE / '.nwu').is_file():
            raise ValueError('拒绝覆盖非本站构建目录')
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    (SITE / '.nwu').touch()
    for name in ('index.html', 'app.js', 'style.css', 'books.svg', 'logo.svg'):
        shutil.copyfile(ROOT / 'web' / name, SITE / name)
    viewer()
    (SITE / 'files').mkdir()
    for row in rows:
        row.update(facets(row))
    for row, kind, folder in list(docs(rows)):
        path = ROOT / pdf(folder)
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(ROOT / 'exams'):
            raise ValueError(path)
        key = row['id'] + '-' + kind
        target = SITE / 'files' / (key + '.pdf')
        shutil.copyfile(path, target)
        row[kind] = target.relative_to(SITE).as_posix()
        row[kind + 'Path'] = pdf(folder).as_posix()
    (SITE / 'catalog.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    print(f'{len(rows)} 套试卷，{len(list((SITE / "files").glob("*.pdf")))} 份 PDF 已生成于 {SITE}')


if __name__ == '__main__':
    build()
