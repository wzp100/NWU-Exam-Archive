"""按卷启用的第二版卷首。所有传入数据均为纯文本，链接由 archive.py 提供。"""
import re
from datetime import date

MISSING = {
    '原图未显示': '原图未显示', '未显示': '原件未显示', '原件未显示': '原件未显示',
    '出题院系未显示': '原件未显示', '未列出': '原卷未列', '原卷未列': '原卷未列',
    '原卷留空': '原卷留空', '原卷栏空白': '原卷留空', '出题院系栏留空': '原卷留空',
    '原件模糊': '原件模糊', '汇编未列': '汇编未列',
}
FIELDS = {'mode', 'minutes', 'points', 'parts', 'copies', 'examDate', 'school', 'shortCourse'}


def term_label(row, space=''):
    if row['term'] is None:
        return '学期未列'
    return f"第{space}{row['term']}{space}学期"


def year_label(row, space=' '):
    return '学年待核' if row['year'] == '学年待核' else row['year'] + space + '学年'


def catalog_year(row):
    years = row.get('yearCandidates')
    return row['year'] + ('（' + '、'.join(years) + '）' if years else '')


def school_name(info):
    return info.get('school', '西北大学')


def check_info(row):
    info = row.get('examInfo', {})
    if not isinstance(info, dict) or set(info) - FIELDS:
        raise ValueError(f"{row['id']} 的 examInfo 包含未知字段或格式错误")
    for key, value in info.items():
        if key in ('minutes', 'points', 'parts'):
            if type(value) is not int or value <= 0:
                raise ValueError(f'{key} 应为正整数')
        elif (not isinstance(value, str) or not value.strip() or len(value) > 40
              or re.search(r'[\x00-\x1f|\\{}%#$&_~^<>]', value)):
            raise ValueError(f'{key} 需要纯文本')
    if 'examDate' in info:
        if date.fromisoformat(info['examDate']).isoformat() != info['examDate']:
            raise ValueError('考试日期请使用 YYYY-MM-DD')
    if school_name(info) not in ('西北大学', '原卷未列', '原图未显示', '汇编未列'):
        raise ValueError('校属尚未确认的卷不能直接归档')
    return info


def fields(row, info, kind):
    """按资料类型固定列位。缺项归并为说明，不挤占真实值的位置。"""
    left, right, notes = [], [], []
    missing = {}
    for key, label in [('dept', '出题院系'), ('author', '出题人'), ('date', '出题日期')]:
        value = row[key]
        if value in MISSING:
            missing.setdefault(MISSING[value], []).append(label)
            continue
        if kind == 'answer':
            value = value.replace('见卷末', '见试卷末页')
        if key == 'dept':
            left.append((label, value))
        else:
            # 日期、姓名整体换行。若多页各印一个日期，改为独占一行。
            units = [rf'\mbox{{{part}}}' for part in value.split('、')]
            cell = (label, r'、\allowbreak '.join(units))
            (right if key == 'date' and len(value) <= 10 else left).append(cell)

    if 'copies' in info:
        copies = info['copies']
        right.append(('印数', r'\NWPrintBlank' if copies == '原卷留空' else copies))
    for reason, labels in missing.items():
        names = '、'.join(labels)
        if reason == '原卷留空':
            notes.append(names + '栏留空')
        elif reason == '原件模糊':
            notes.append(names + '字迹模糊')
        else:
            notes.append(reason + names)
    if row['variant'] != '未列卷别' and not re.fullmatch('[A-Z]', row['variant']):
        notes.append(row['variant'])
    if school_name(info) != '西北大学':
        notes.append(info['school'] + '校名')
    if row.get('yearCandidates'):
        notes.append('汇编所标学年有' + '、'.join(row['yearCandidates']) + '，归属待核')

    # 只剩一个字段时靠左。只有长日期时也不强行分栏。
    if not left:
        left, right = right, []
    lines = []
    for i, (label, value) in enumerate(left):
        if i < len(right):
            label2, value2 = right[i]
            lines.append(rf'\NWMetaRow{{{label}}}{{{value}}}{{{label2}}}{{{value2}}}')
        else:
            lines.append(rf'\NWMetaFull{{{label}}}{{{value}}}')
    for label, value in right[len(left):]:
        lines.append(rf'\NWMetaFull{{{label}}}{{{value}}}')
    if notes:
        lines.append(r'\NWMetaNote{' + '。'.join(notes) + '。' + '}')
    return '%\n   '.join(lines)


def masthead(row, kind, label, url, project_url):
    info = check_info(row)
    exam = {'期中': '期中考试', '期末': '期末考试'}.get(row['exam'], row['exam'])
    if re.fullmatch('[A-Z]', row['variant']):
        exam += f"（{row['variant']} 卷）"
    period = year_label(row) + '　' + term_label(row, ' ')
    school = '西北大学' if school_name(info) == '西北大学' else '西北大学试卷存档计划'
    conditions = [exam]
    for field, form in [('mode', '{}'), ('minutes', '{} 分钟'), ('points', '满分 {} 分'),
                        ('parts', '共 {} 部分'), ('examDate', '考试日期 {}')]:
        if field in info:
            conditions.append(form.format(info[field]))
    credit = ''
    if kind == 'answer':
        name = row['credit']
        if name in ('OpenAI Codex（GPT-6）', 'OpenAI GPT-6（Codex）'):
            name = 'OpenAI GPT-6（Codex）'
        role = '答案来源' if name.startswith('原') else '解析校订'
        credit = rf'\NWMetaFull{{{role}}}{{{name}\quad\mbox{{\color{{tealnote}}非官方}}}}'
    details = fields(row, info, kind)
    line = r'\quad '.join(r'\mbox{' + c + '}' for c in conditions)
    short = info.get('shortCourse', row['course'])
    return rf"""% 由 scripts/archive.py 生成，修改 catalog.json 后重新生成。
\NWSetup{{{kind}}}{{{row['course']}}}{{{school}}}{{{period}}}{{{exam}}}{{{label}}}{{{short}}}
\NWTitle{{{url}}}{{{project_url}}}%
  {{{line}}}%
  {{{details}}}%
  {{{credit}}}
"""
