"""隔离编译模板样张，使用已有档案的双码目标，避免改写正式卷。"""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

from archive import GE, ROOT, direct, qr, records, title, verify


def compile_one(root, sample, row, kind):
    folder = Path(row[kind])
    work = root / folder
    work.mkdir(parents=True)
    shutil.copyfile(sample / f'{kind}.tex', work / 'main.tex')
    (work / 'archive.tex').write_text(title(row, kind, folder), encoding='utf-8')
    (work / 'gitee-qr.png').write_bytes(qr(direct(folder)))
    for _ in range(2):
        result = subprocess.run(['xelatex', '-no-shell-escape', '-interaction=nonstopmode',
                                 '-halt-on-error', '-file-line-error', 'main.tex'],
                                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(result.stdout.decode('utf-8', 'replace')[-1800:])
    log = (work / 'main.log').read_text(encoding='utf-8', errors='replace')
    problems = [line for line in log.splitlines() if any(x in line for x in
                ('Overfull', 'Missing character:', 'undefined references',
                 'Token not allowed in a PDF string', 'multiply defined', 'headheight is too small'))]
    if problems:
        raise ValueError(f'{kind}\n' + '\n'.join(problems[:12]))
    verify(folder, work / 'main.pdf')
    return work / 'main.pdf'


def main():
    sample = ROOT / 'templates' / 'comms-18-a'
    row = next(r for r in records() if r['id'] == sample.name)
    row.update(layout='v2', examInfo=json.loads((sample / 'metadata.json').read_text(encoding='utf-8')))
    out = ROOT / 'incoming' / '模板样张'
    with tempfile.TemporaryDirectory(prefix='nwu-layout-') as tmp:
        root = Path(tmp)
        (root / 'common').mkdir()
        for name in ('exam-v2.tex', 'archive-han.ttf'):
            shutil.copyfile(ROOT / 'common' / name, root / 'common' / name)
        (root / 'common/gitee-project.png').write_bytes(qr(GE))
        pair = {k: compile_one(root, sample, row, k) for k in ('paper', 'answer')}
        out.mkdir(parents=True, exist_ok=True)
        for kind, src in pair.items():
            dest = out / ('通信原理-' + ('试卷' if kind == 'paper' else '参考答案') + '.pdf')
            shutil.copyfile(src, dest)
            print(dest)


if __name__ == '__main__':
    main()
