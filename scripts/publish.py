"""维护者发布入口。使用现有 Git 身份，无需跨平台保存密钥。"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from archive import GE, GH, ROOT
from wiki import generate


def git(*args, cwd=ROOT, github=False):
    helper = ['-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential']
    return subprocess.run(['git', *(helper if github else []), *args], cwd=cwd, check=True,
                          stdout=subprocess.PIPE, encoding='utf-8').stdout.strip()


def publish_wiki(platform):
    github = platform == 'github'
    url = (GH if github else GE) + '.wiki.git'
    with tempfile.TemporaryDirectory(prefix='nwu-wiki-') as tmp:
        path = Path(tmp) / 'wiki'
        git('clone', '--depth', '1', url, str(path), github=github)
        generate(path, platform)
        git('add', '-A', '--', '.', cwd=path)
        if not git('diff', '--cached', '--name-only', cwd=path):
            print(platform, 'Wiki 已同步。')
            return
        git('commit', '-m', '同步项目介绍、阅读入口和投稿指南', cwd=path)
        git('push', 'origin', 'HEAD:master', cwd=path, github=github)


def release():
    if git('branch', '--show-current') != 'main' or git('status', '--porcelain', '-uno'):
        sys.exit('请先在 main 提交所有拟发布的改动。')
    if git('ls-files', '--others', '--exclude-standard', '--', 'exams', 'common', 'catalog.json'):
        sys.exit('试卷或公共目录存在未跟踪文件，请核对后再发布。')
    subprocess.run([sys.executable, 'scripts/archive.py', '--check', '--verify'], cwd=ROOT, check=True)
    for remote, url in [('github', GH), ('NWU-Exam-Archive', GE)]:
        if git('remote', 'get-url', '--push', remote).removesuffix('.git') != url:
            sys.exit(f'请检查 {remote} 的推送地址')
    git('push', 'NWU-Exam-Archive', 'main')
    git('push', 'github', 'main', github=True)
    publish_wiki('gitee')
    print('两站主分支已推送，GitHub Pages 和 GitHub Wiki 由 Actions 构建成功后更新。')


if __name__ == '__main__':
    os.environ['GIT_TERMINAL_PROMPT'] = '0'
    if sys.argv[1:] in (['--wiki', 'github'], ['--wiki', 'gitee']):
        publish_wiki(sys.argv[2])
    elif not sys.argv[1:]:
        release()
    else:
        sys.exit('用法：python scripts/publish.py [--wiki github|gitee]')
