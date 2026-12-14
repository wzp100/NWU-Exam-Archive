"""从 catalog.json 生成试卷抬头、二维码和目录。所有路径均相对项目根目录。"""
import argparse
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

import segno

ROOT = Path(__file__).resolve().parents[1]
GH = 'https://github.com/wzp100/NWU-Exam-Archive'
GE = 'https://gitee.com/tiantian999/nwu-exam-archive'
START, END = '<!-- catalog:start -->', '<!-- catalog:end -->'


def records():
    rows = json.loads((ROOT / 'catalog.json').read_text(encoding='utf-8'))
    ids, paths = set(), set()
    for r in rows:
        if not re.fullmatch('[a-z][a-z0-9-]+', r['id']) or r['id'] in ids:
            raise ValueError(r['id'])
        ids.add(r['id'])
        for field in ('course', 'year', 'term', 'exam', 'variant', 'dept', 'author',
                      'date', 'topics', 'note', 'credit', 'paper'):
            if not r[field] or any(c in str(r[field]) for c in '\n|\\{}%#$&_~^<>'):
                raise ValueError(f"{r['id']} / {field}")
        for kind in ('paper', 'answer'):
            if not r.get(kind):
                continue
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


def heading(row):
    return f"{row['year']} 学年 第{row['term']}学期 {row['exam']} {row['variant']} 卷"


def title(row, kind, folder):
    label = '试卷' if kind == 'paper' else '参考答案'
    url = quote(direct(folder), safe=':/').replace('%', r'\%').replace('_', r'\_')
    line = f"{row['dept']}　出题人：{row['author']}　出题日期：{row['date']}"
    if row['id'] == 'dsp-23':
        line = '所附截图未显示出题院系、出题人和出题日期'
    if row['id'] == 'discrete-23' and kind == 'answer':
        line = line.replace('见卷末', '见试卷末页')
    if row['id'] == 'calculus-21' and kind == 'paper':
        line += '　考试日期：2022-01-06'
    credit = ''
    if kind == 'answer':
        credit = r'\\[2pt]{\footnotesize\color{archivegreen}非官方参考答案　' + (
            '据所附答案校订，补充解析与制图' if row['id'] == 'calculus-21' else '解析与制图'
        ) + '：' + row['credit'] + '}'
    return rf"""% 由 scripts/archive.py 生成。编辑 catalog.json 后重新生成。
\definecolor{{archiveink}}{{HTML}}{{183951}}
\definecolor{{archivegreen}}{{HTML}}{{006459}}
\noindent\begin{{minipage}}[c]{{\dimexpr\linewidth-33mm\relax}}
{{\small\color{{archivegreen}}西北大学\quad {heading(row)}}}\\[4pt]
{{\Large\heiti\color{{archiveink}}{row['course']}\quad {label}}}\\[4pt]
{{\footnotesize {line}}}{credit}
\end{{minipage}}\hfill
\begin{{minipage}}[c]{{30mm}}\centering
\href{{{url}}}{{\includegraphics[width=27mm]{{gitee-qr.png}}}}\\[-2pt]
{{\scriptsize\color{{archiveink}}Gitee · 本份 PDF}}
\end{{minipage}}\par\smallskip
"""


def qr(folder):
    buf = io.BytesIO()
    segno.make_qr(direct(folder), encoding='utf-8', eci=True, error='m').save(
        buf, kind='png', scale=8, border=4)
    return buf.getvalue()


def table(rows, wiki=False):
    count = sum(bool(r.get('answer')) for r in rows)
    lines = [f"共 **{len(set(r['course'] for r in rows))} 门课程**，**{len(rows)} 套试卷**，**{count} 份参考答案**。",
             '', '| 课程 | 学年 · 学期 | 考试 | 出题院系 | 出题人 | 出题日期 | 试卷 | 参考答案 |',
             '|---|---|---|---|---|---|---|---|']
    for r in rows:
        links = []
        for k in ('paper', 'answer'):
            if not r.get(k):
                links.append('待补充')
                continue
            d = Path(r[k])
            if wiki:
                links.append(f"[在线阅读]({wiki}/{r['id']}-{k})")
            else:
                links.append(f"[PDF]({pdf(d).as_posix()}) · [源文件]({r[k]}/main.tex)")
        lines.append(f"| {r['course']} | {r['year']} · 第{r['term']}学期 | {r['exam']} {r['variant']} 卷 | "
                     f"{r['dept']} | {r['author']} | {r['date']} | {' | '.join(links)} |")
    lines += ['', '### 各卷考点与原件说明', '']
    for r in rows:
        lines.append(f"- **{r['course']} {r['year']} {r['variant']} 卷**　{r['topics']}。{r['note']}")
    return '\n'.join(lines)


def render(rows, check=False):
    pending = []

    def sync(path, content):
        if isinstance(content, str):
            before = path.read_text(encoding='utf-8') if path.exists() else None
            data = content.encode()
        else:
            before = path.read_bytes() if path.exists() else None
            data = content
            if before and before != data:
                # 不同平台的 zlib 可以产生不同的 PNG 压缩流，只比较解压后的像素。
                from PIL import Image
                a, b = (Image.open(io.BytesIO(x)) for x in (before, data))
                if a.size == b.size and a.convert('RGB').tobytes() == b.convert('RGB').tobytes():
                    return
        if before != content:
            pending.append(path.relative_to(ROOT))
            if not check:
                path.write_bytes(data)

    for row, kind, folder in docs(rows):
        base = ROOT / folder
        if r'\input{archive.tex}' not in (base / 'main.tex').read_text(encoding='utf-8'):
            raise ValueError(f'{folder} 缺少 archive.tex 引用')
        sync(base / 'archive.tex', title(row, kind, folder))
        sync(base / 'gitee-qr.png', qr(folder))
        if check and not (ROOT / pdf(folder)).is_file():
            pending.append(pdf(folder))
    readme = ROOT / 'README.md'
    old = readme.read_text(encoding='utf-8')
    if old.count(START) != 1 or old.count(END) != 1:
        raise ValueError('README 缺少目录标记')
    sync(readme, old.split(START)[0] + START + '\n\n' + table(rows) + '\n\n' + END + old.split(END)[1])
    if check and pending:
        sys.exit('需要重新生成或补交：\n' + '\n'.join(map(str, pending)))
    print(f'{len(rows)} 套试卷，{len(pending)} 个文件需要更新。')


def verify(folder, file):
    from PIL import Image
    import zxingcpp
    data = subprocess.check_output(['pdftoppm', '-png', '-singlefile', '-f', '1',
                                    '-r', '300', '-x', '1750', '-y', '0',
                                    '-W', '730', '-H', '850', str(file)])
    found = zxingcpp.read_barcode(Image.open(io.BytesIO(data)))
    if not found or found.bytes.decode('utf-8') != direct(folder):
        raise ValueError(f'{file} 二维码与 Gitee 地址不符')
    urls = subprocess.check_output(['pdfinfo', '-url', str(file)]).decode('utf-8', 'replace')
    if direct(folder) not in [unquote(line.split()[-1]) for line in urls.splitlines() if line.strip()]:
        raise ValueError(f'{file} 缺少对应的可点击 PDF 链接')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--verify', action='store_true', help='从已提交 PDF 的第一页反读二维码')
    parser.add_argument('--ci', action='store_true', help='同时检查本次 CI 构建的 main.pdf')
    args = parser.parse_args()
    rows = records()
    render(rows, args.check or args.verify)
    if args.verify:
        for _, _, folder in docs(rows):
            verify(folder, ROOT / pdf(folder))
            local = ROOT / folder / 'main.pdf'
            if args.ci and local.is_file():
                verify(folder, local)
            print('QR OK', folder)
