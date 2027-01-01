"""由卷面元数据确定科目、考期和标签的位置。"""
import re


def course_parts(name):
    clean = name.replace(' ', '').replace('C++', 'CPP')
    base, _, detail = clean.partition('（')
    tags = [detail.removesuffix('）')] if detail else []
    numbered = re.fullmatch(r'(数学分析|抽象代数|数学软件与实验)([ⅠⅡⅢIV]+)', base)
    if numbered:
        base = numbered[1]
        tags.insert(0, numbered[2])
    return base, tags


def exam_kind(row):
    exam = row['exam'].partition('（')[0]
    return '期末' if exam.startswith('期末') else exam


def exam_path(row, kind):
    subject, tags = course_parts(row['course'])
    year = row['year']
    if year != '学年待核':
        if not re.fullmatch(r'[0-9]{4}–[0-9]{4}', year):
            raise ValueError(f"{row['id']} / 完整学年不明请用学年待核")
        year = year.replace('–', '-') + '学年'
    term = f"第{row['term']}学期" if row['term'] else '学期未列'
    exam = exam_kind(row)
    if exam == '期中':
        if row['variant'] != '未列卷别':
            raise ValueError(f"{row['id']} / 期中不分卷")
        leaf = '试卷' if kind == 'paper' else '参考答案'
    else:
        if not re.fullmatch('[A-Z]', row['variant']):
            raise ValueError(f"{row['id']} / 无卷别标记时按 A 卷整理")
        leaf = row['variant'] + ('卷' if kind == 'paper' else '卷参考答案')
    if row.get('tag'):
        tags.append(row['tag'])
    if exam in ('本科考试', '专科考试') or any(not re.fullmatch(r'[\w（）-]+', x)
                                              for x in [subject, exam, *tags]):
        raise ValueError(f"{row['id']} / 科目、考期或标签不规范")
    label = ['-'.join(tags)] if tags else []
    return '/'.join(['exams', subject, year, term, exam, *label, leaf])
