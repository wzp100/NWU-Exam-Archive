"""按正式目录导出成套试卷和参考答案，生成平铺目录及同名 ZIP。"""
import argparse
import hashlib
import re
import shutil
import stat
import unicodedata
from contextlib import ExitStack
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

if __package__:
    from . import archive
else:
    import archive


def _check_name(name):
    """只接受 Windows 和常见解压工具都能使用的单个文件名。"""
    device = name.split('.')[0].rstrip().upper()
    if (not name or name != name.strip() or name.endswith('.')
            or re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', name)
            or re.fullmatch(r'CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]', device)
            or len(name.encode('utf-8')) > 255):
        raise ValueError(f'非法文件名：{name!r}')


def _check_names(files):
    seen = set()
    for name in files:
        _check_name(name)
        key = unicodedata.normalize('NFC', name.casefold())
        if Path(name).suffix.lower() != '.pdf' or key in seen:
            raise ValueError(f'非 PDF 文件名或重名：{name}')
        seen.add(key)


def mapping(rows) -> dict[str, Path]:
    """仅为题卷和答案齐全的目录记录生成“导出名 → 正式 PDF 路径”清单。"""
    files = {}
    for row in rows:
        if not (row.get('paper') and row.get('answer')):
            continue
        year = archive.catalog_year(row) if row.get('yearCandidates') else archive.year_label(row, '')
        year = re.sub('[–—]', '-', year)
        variant = row['variant']
        if re.fullmatch('[A-Z]', variant):
            variant += '卷'
        exam, tag = row['exam'], row.get('tag')
        parts = [row['course'], year, archive.term_label(row), exam]
        if tag and tag not in ''.join(exam.split()):
            parts.append(tag)
        if variant != '未列卷别':
            parts.append(variant)
        prefix = ' '.join(parts)
        for kind, label in (('paper', '试卷'), ('answer', '参考答案')):
            folder = Path(row[kind])
            if folder.parts[:1] != ('exams',) or '..' in folder.parts:
                raise ValueError(f'非正式试卷目录：{folder}')
            name = f'{prefix} {label}.pdf'
            if name in files:
                raise ValueError(f'导出文件重名：{name}')
            files[name] = archive.ROOT / archive.pdf(folder)
    _check_names(files)
    return files


def _no_links(path):
    """逐层检查，拒绝链接、失效链接及 Windows 联接点。"""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f'路径中含有链接：{part}')


def _digest(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
    return digest.digest()


def _pdf_info(path):
    _no_links(path)
    if path.suffix.lower() != '.pdf' or not path.is_file():
        raise ValueError(f'缺少普通 PDF 文件：{path}')
    size = path.stat().st_size
    with path.open('rb') as stream:
        header = stream.read(9)
        stream.seek(max(0, size - 1024))
        if not re.match(rb'%PDF-\d\.\d\s', header) or not stream.read().rstrip().endswith(b'%%EOF'):
            raise ValueError(f'PDF 文件头或结束标记异常：{path}')
        stream.seek(0)
        return size, _digest(stream)


def _verify_folder(folder, expected):
    if not folder.is_dir() or {p.name for p in folder.iterdir()} != expected.keys():
        raise ValueError(f'目标目录的文件清单不符：{folder}')
    for name, info in expected.items():
        if _pdf_info(folder / name) != info:
            raise ValueError(f'文件内容不符：{folder / name}')


def _verify_zip(path, root, expected):
    if not path.is_file():
        raise ValueError(f'目标 ZIP 路径不是普通文件：{path}')
    remaining = {f'{root}/{name}': info for name, info in expected.items()}
    with ZipFile(path) as package:
        for item in package.infolist():
            if (item.orig_filename != item.filename or item.filename not in remaining
                    or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                    or item.flag_bits & 1):
                raise ValueError(f'ZIP 中存在异常或重复条目：{item.filename!r}')
            size, digest = remaining.pop(item.filename)
            with package.open(item) as stream:
                if item.file_size != size or _digest(stream) != digest:
                    raise ValueError(f'ZIP 内容不符：{item.filename}')
    if remaining:
        raise ValueError(f'ZIP 缺少 {len(remaining)} 个 PDF：{path}')


def export_pdfs(files: dict[str, Path], destination: Path) -> tuple[Path, Path]:
    """导出明确列出的 PDF，原样复用已验证的目录或包，返回二者的绝对路径。"""
    if not files:
        raise ValueError('未选中成套试卷')
    _check_names(files)
    _check_name(destination.name)
    _check_name(destination.name + '.zip')
    folder = destination.absolute()
    package = folder.with_name(folder.name + '.zip')
    _no_links(folder)
    _no_links(package)
    expected = {name: _pdf_info(source) for name, source in files.items()}
    have_folder, have_zip = folder.exists(), package.exists()
    if have_folder:
        _verify_folder(folder, expected)
    if have_zip:
        _verify_zip(package, folder.name, expected)

    # 先验证已有产物，再以独占模式新建。出错时只清理本次创建的文件。
    with ExitStack() as rollback:
        if not have_folder:
            folder.mkdir(parents=True)
            rollback.callback(folder.rmdir)
            for name, source in files.items():
                target = folder / name
                with source.open('rb') as src, target.open('xb') as dst:
                    rollback.callback(target.unlink)
                    shutil.copyfileobj(src, dst)
            _verify_folder(folder, expected)
        if not have_zip:
            with ZipFile(package, 'x', compression=ZIP_DEFLATED) as zipped:
                rollback.callback(package.unlink)
                for name in sorted(files):
                    zipped.write(folder / name, f'{folder.name}/{name}')
            _verify_zip(package, folder.name, expected)
        rollback.pop_all()
    return folder, package


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', action='append', help='试卷 ID，可重复指定，默认导出全部成套试卷')
    parser.add_argument('--output', type=Path, required=True, help='新文件夹路径，ZIP 生成在旁边')
    args = parser.parse_args(argv)
    try:
        rows = archive.records()
        if args.id:
            selected = set(args.id)
            rows = [r for r in rows if r['id'] in selected and r.get('paper') and r.get('answer')]
            unknown = selected - {r['id'] for r in rows}
            if unknown:
                raise ValueError('ID 不存在或试卷未成套：' + '、'.join(sorted(unknown)))
        files = mapping(rows)
        folder, package = export_pdfs(files, args.output)
    except (OSError, ValueError, BadZipFile, NotImplementedError) as exc:
        parser.error(str(exc))
    print(f'已核验 {len(files) // 2} 套试卷，{len(files)} 个 PDF。\n{folder}\n{package}')


if __name__ == '__main__':
    main()
