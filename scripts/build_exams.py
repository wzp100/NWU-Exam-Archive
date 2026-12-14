"""重建命名 PDF，支持指定一套或全部试卷。"""
import argparse
import concurrent.futures
import shutil
import subprocess
import tempfile
from pathlib import Path
from archive import ROOT, docs, pdf, records, render, verify


def build(folder):
    with tempfile.TemporaryDirectory(prefix='nwu-') as work:
        cmd = ['xelatex', '-interaction=nonstopmode', '-halt-on-error', '-file-line-error',
               '-no-shell-escape', '-output-directory=' + work, 'main.tex']
        for _ in range(2):
            run = subprocess.run(cmd, cwd=ROOT / folder, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT)
            if run.returncode:
                raise RuntimeError(f"{folder}\n{run.stdout.decode('utf-8', 'replace')[-1400:]}")
        log = (Path(work) / 'main.log').read_text(encoding='utf-8', errors='replace')
        errors = [line for line in log.splitlines() if any(
            k in line for k in ('Overfull', 'Missing character:', 'undefined references'))]
        if errors:
            raise ValueError(f"{folder}\n" + '\n'.join(errors[:6]))
        target = Path(work) / 'main.pdf'
        verify(folder, target)
        shutil.copyfile(target, ROOT / pdf(folder))
        print('OK', folder, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', action='append', help='catalog.json 中的 id，可重复')
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    rows = records()
    if set(args.id or []) - {r['id'] for r in rows}:
        parser.error('未知试卷 id')
    render(rows)
    todo = [d for r, _, d in docs(rows) if not args.id or r['id'] in args.id]
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for task in concurrent.futures.as_completed([pool.submit(build, d) for d in todo]):
            if task.exception():
                errors.append(str(task.exception()))
    if errors:
        raise SystemExit('\n'.join(errors))
