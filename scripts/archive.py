"""从 catalog.json 生成试卷抬头和目录，核验成品中的二维码。所有路径均相对项目根目录。"""
import argparse
import concurrent.futures
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

if __package__:
    from .exam_paths import exam_path
    from .exam_layout import catalog_year, masthead, term_label, year_label
else:
    from exam_paths import exam_path
    from exam_layout import catalog_year, masthead, term_label, year_label

ROOT = Path(__file__).resolve().parents[1]
GH = 'https://github.com/wzp100/NWU-Exam-Archive'
SITE = 'https://wzp100.github.io/NWU-Exam-Archive/'
GE = 'https://gitee.com/tiantian999/nwu-exam-archive'
START, END = '<!-- catalog:start -->', '<!-- catalog:end -->'


def require_v2(row):
    if row.get('layout') != 'v2':
        raise ValueError(f"{row['id']} / layout 必须显式设为 v2")


def check_template(folder, source):
    source = re.sub(r'(?<!\\)%[^\n]*', '', source).lstrip('\ufeff \r\n\t')
    preamble, _, body = source.partition(r'\begin{document}')
    if not body.lstrip().startswith(r'\input{archive.tex}'):
        raise ValueError(f'{folder}/main.tex 正文首项必须是 \\input{{archive.tex}}')

    style = 'common/exam-v2.tex'
    path = '../' * len(folder.parts) + style
    direct = rf'\input{{{path}}}'
    # 起稿模板用同一份源码适配普通课程和含层次的课程。
    base = '../' * 6 + style
    automatic = (rf'\IfFileExists{{{base}}}'
                 rf'{{\input{{{base}}}}}{{\input{{../{base}}}}}')
    allowed = (direct, automatic) if len(folder.parts) in (6, 7) else (direct,)
    document = re.match(r'\\documentclass\s*(?:\[[^]]*\])?\s*\{ctexart\}', preamble)
    if not document or not re.sub(r'\s+(?=[{\\])', '', preamble[document.end():]).startswith(allowed):
        raise ValueError(f'{folder}/main.tex 应在 ctexart 声明后加载 {direct}')
    if re.search(r'\\(?:input|include)\s*\{(?:[^{}]*/)?exam-layout(?:\.tex)?\}', source):
        raise ValueError(f'{folder}/main.tex 不能混用 v2 和旧版 exam-layout.tex')


def records():
    rows = json.loads((ROOT / 'catalog.json').read_text(encoding='utf-8'))
    ids, paths = set(), set()
    for r in rows:
        if not re.fullmatch('[a-z][a-z0-9-]+', r['id']) or r['id'] in ids:
            raise ValueError(r['id'])
        ids.add(r['id'])
        require_v2(r)
        if 'partial' in r and type(r['partial']) is not bool:
            raise ValueError(f"{r['id']} / partial 应为布尔值")
        if r['term'] is not None and (type(r['term']) is not int or r['term'] not in (1, 2)):
            raise ValueError(f"{r['id']} / term")
        if 'yearCandidates' in r:
            years = r['yearCandidates']
            if (r['year'] != '学年待核' or not isinstance(years, list) or len(years) < 2
                    or not all(isinstance(y, str) and re.fullmatch('[0-9]{4}–[0-9]{4}', y) for y in years)
                    or len(set(years)) != len(years)):
                raise ValueError(f"{r['id']} / yearCandidates")
        for field in ('course', 'year', 'exam', 'variant', 'dept', 'author',
                      'date', 'topics', 'note', 'credit', 'paper'):
            if not r[field] or any(c in str(r[field]) for c in '\n|\\{}%#$&_~^<>'):
                raise ValueError(f"{r['id']} / {field}")
        for kind in ('paper', 'answer'):
            if not r.get(kind):
                continue
            expected = exam_path(r, kind)
            if r[kind] != expected:
                raise ValueError(f"{r['id']} / {kind} 应为 {expected}")
            path = Path(r[kind])
            if (path.is_absolute() or '..' in path.parts or path.parts[0] != 'exams'
                    or not (ROOT / path).resolve().is_relative_to(ROOT / 'exams')
                    or not re.fullmatch(r'exams/[\w./（）-]+', r[kind]) or path in paths):
                raise ValueError(path)
            paths.add(path)
    actual = {p.parent.relative_to(ROOT) for p in (ROOT / 'exams').rglob('main.tex')}
    actual.discard(Path('exams/示例'))
    if actual != paths:
        raise ValueError(f"目录与 main.tex 不一致：{paths ^ actual}")
    for _, _, folder in docs(rows):
        check_template(folder, (ROOT / folder / 'main.tex').read_text(encoding='utf-8'))
    return rows


def docs(rows):
    for row in rows:
        for kind in ('paper', 'answer'):
            if row.get(kind):
                yield row, kind, Path(row[kind])


def pdf(folder):
    return folder / ('-'.join(folder.parts[1:]) + '.pdf')


def direct(folder):
    return GE + '/raw/main/' + pdf(folder).as_posix()


def variant_label(variant):
    """字母卷别补单位，缺失说明按原文显示。"""
    return f'{variant} 卷' if re.fullmatch('[A-Z]', variant) else f'（{variant}）'


def assessment(row):
    """期中原卷没有卷别栏时省略占位，保留卷别未拍到等来源说明。"""
    if row['exam'] == '期中' and row['variant'] == '未列卷别':
        return '期中考试'
    return f"{row['exam']} {variant_label(row['variant'])}"


def heading(row):
    return f"{year_label(row)} {term_label(row)} {assessment(row)}"


def title(row, kind, folder):
    require_v2(row)
    label = '试卷' if kind == 'paper' else '参考答案'
    url = quote(direct(folder), safe=':/').replace('%', r'\%').replace('_', r'\_')
    return masthead(row, kind, label, url, GE)


def anchor(text):
    """生成与 GitHub / Gitee 兼容的标题锚点。"""
    cleaned = re.sub(r'[^\w\s-]', '', text.lower(), flags=re.UNICODE)
    return re.sub(r'\s+', '-', cleaned.strip())


def course_groups(rows):
    """按课程分组；课程按套数降序、课名升序排列，组内按学年学期降序排列。"""
    grouped = {}
    for r in rows:
        grouped.setdefault(r['course'], []).append(r)
    result = []
    for course, items in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        ordered = sorted(
            items,
            key=lambda r: (r['year'] != '学年待核', r['year'], r['term'] or 0, r['exam'], r['variant']),
            reverse=True,
        )
        result.append((course, ordered))
    return result


def readme_table(rows):
    """生成 README 中的 3 课一行（6 列：课程｜完整学年）精简概览表。"""
    groups = course_groups(rows)
    count = sum(bool(r.get('answer')) for r in rows)
    lines = [
        f"共 **{len(groups)} 门课程**，**{len(rows)} 套试卷**，**{count} 份参考答案**。"
        f"完整明细（出题信息、考点说明、PDF 与源码链接）见 **[完整试卷目录](CATALOG.md)**，"
        f"也可在 **[在线试卷库]({SITE})** 检索与对照阅读。",
        '',
        '| 课程 | 学年 | 课程 | 学年 | 课程 | 学年 |',
        '|---|---|---|---|---|---|',
    ]
    cells = []
    for course, items in groups:
        years = '、'.join(sorted({r['year'] for r in items}, reverse=True))
        cells.append((f'[{course}](CATALOG.md#{anchor(course)})', years))
    for i in range(0, len(cells), 3):
        chunk = cells[i:i + 3]
        while len(chunk) < 3:
            chunk.append(('', ''))
        row_parts = []
        for course_link, years in chunk:
            row_parts.extend([course_link, years])
        lines.append('| ' + ' | '.join(row_parts) + ' |')
    return '\n'.join(lines)


def table(rows):
    """生成按课程分组的完整试卷明细与各卷考点说明。"""
    groups = course_groups(rows)
    count = sum(bool(r.get('answer')) for r in rows)
    lines = [f"共 **{len(groups)} 门课程**，**{len(rows)} 套试卷**，**{count} 份参考答案**。"]
    for course, items in groups:
        lines += [
            '',
            f'## {course}',
            '',
            '| 学年 · 学期 | 考试 | 出题院系 | 出题人 | 出题日期 | 试卷 | 参考答案 |',
            '|---|---|---|---|---|---|---|',
        ]
        for r in items:
            links = []
            for k in ('paper', 'answer'):
                if not r.get(k):
                    links.append('待补充')
                    continue
                d = Path(r[k])
                links.append(f"[阅读]({SITE}#{r['id']}/{k}) · [PDF]({pdf(d).as_posix()}) · [源码]({r[k]}/main.tex)")
            lines.append(
                f"| {catalog_year(r)} · {term_label(r)} | {assessment(r)} | "
                f"{r['dept']} | {r['author']} | {r['date']} | {' | '.join(links)} |"
            )
        lines.append('')
        for r in items:
            lines.append(
                f"- **{catalog_year(r)} {term_label(r)} {assessment(r)}**"
                f"　{r['topics']}。{r['note']}"
            )
    return '\n'.join(lines)


def catalog_page(rows):
    """生成独立的 CATALOG.md 完整目录文档。"""
    return (
        '<!-- 由 scripts/archive.py 生成。编辑 catalog.json 后重新运行脚本。 -->\n'
        '# 西北大学试卷完整目录\n\n'
        f'[返回项目主页](README.md) · [在线试卷库]({SITE}) · '
        f'[提交试卷或纠错]({GH}/issues/new/choose) · [贡献指南](CONTRIBUTING.md)\n\n'
        + table(rows)
        + '\n'
    )


def render(rows, check=False):
    pending = []

    def sync(path, content):
        before = path.read_text(encoding='utf-8') if path.exists() else None
        if before != content:
            pending.append(path.relative_to(ROOT))
            if not check:
                path.write_text(content, encoding='utf-8', newline='\n')

    for row, kind, folder in docs(rows):
        base = ROOT / folder
        sync(base / 'archive.tex', title(row, kind, folder))
        if check and not (ROOT / pdf(folder)).is_file():
            pending.append(pdf(folder))
    readme = ROOT / 'README.md'
    old = readme.read_text(encoding='utf-8')
    if old.count(START) != 1 or old.count(END) != 1:
        raise ValueError('README 缺少目录标记')
    sync(readme, old.split(START)[0] + START + '\n\n' + readme_table(rows) + '\n\n' + END + old.split(END)[1])
    sync(ROOT / 'CATALOG.md', catalog_page(rows))
    if check and pending:
        sys.exit('需要重新生成或补交：\n' + '\n'.join(map(str, pending)))
    print(f'{len(rows)} 套试卷，{len(pending)} 个文件需要更新。')


def verify(folder, file):
    from PIL import Image
    import zxingcpp
    data = subprocess.check_output(['pdftoppm', '-png', '-singlefile', '-f', '1',
                                    '-r', '300', '-x', '1400', '-y', '0',
                                    '-W', '1080', '-H', '850', str(file)])
    found = zxingcpp.read_barcodes(Image.open(io.BytesIO(data)), formats=zxingcpp.BarcodeFormat.QRCode)
    ordered = sorted(found, key=lambda item: item.position.top_left.x)
    if [item.bytes.decode('utf-8') for item in ordered] != [direct(folder), GE]:
        raise ValueError(f'{file} 二维码与 Gitee 地址不符')
    urls = subprocess.check_output(['pdfinfo', '-url', str(file)]).decode('utf-8', 'replace')
    links = [unquote(line.split()[-1]) for line in urls.splitlines() if line.split()[:1] == ['1']]
    if direct(folder) not in links or GE not in links:
        raise ValueError(f'{file} 缺少可点击的 PDF 或 Gitee 项目链接')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--verify', action='store_true', help='从已提交 PDF 的第一页反读二维码')
    parser.add_argument('--ci', action='store_true', help='同时检查本次 CI 构建的 main.pdf')
    parser.add_argument('--jobs', type=int, default=max(1, min(8, os.cpu_count() or 4)),
                        help='并行反读二维码的工作线程数')
    args = parser.parse_args()
    rows = records()
    render(rows, args.check or args.verify)
    if args.verify:
        def check_folder(folder):
            verify(folder, ROOT / pdf(folder))
            local = ROOT / folder / 'main.pdf'
            if args.ci and local.is_file():
                verify(folder, local)
            return folder

        folders = [folder for _, _, folder in docs(rows)]
        errors = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            futures = {pool.submit(check_folder, folder): folder for folder in folders}
            for fut in concurrent.futures.as_completed(futures):
                folder = futures[fut]
                exc = fut.exception()
                if exc:
                    errors.append(f'{folder}: {exc}')
                else:
                    print('QR OK', folder, flush=True)
        if errors:
            raise SystemExit('\n'.join(errors))
