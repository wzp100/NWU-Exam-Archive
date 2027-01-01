# 如何投稿、纠错和贡献解析

有原卷照片就可以投稿。先在[试卷索引](README.md)按课程、学年、学期和卷别查重。相同试卷已有记录时，可补充清晰原件、勘误或另一份解法。

## 选择投稿方式

| 手里有什么 | 入口 | 标题示例 |
| --- | --- | --- |
| 照片、扫描件或 PDF | [试卷投稿](https://github.com/wzp100/NWU-Exam-Archive/issues/new?template=exam.yml) | [投稿] 数字信号处理 2024–2025 第1学期 期末 A卷 |
| 找到了错误 | [纠错](https://github.com/wzp100/NWU-Exam-Archive/issues/new?template=correction.yml) | [纠错] 数字信号处理 2023–2024 A卷 综合题2 |
| 解题过程或另一种解法 | [答案投稿](https://github.com/wzp100/NWU-Exam-Archive/issues/new?template=solution.yml) | [答案] 离散数学 2023–2024 A卷 第9题 |
| 已排版的源码和 PDF | [提交 PR](https://github.com/wzp100/NWU-Exam-Archive/compare) | [投稿] 微积分 第一层次 2021–2022 第1学期 期末 A卷 |

也可使用 [Gitee Issue](https://gitee.com/tiantian999/nwu-exam-archive/issues/new) 或 [Gitee PR](https://gitee.com/tiantian999/nwu-exam-archive/pulls)。用相同标题前缀和[投稿字段](.gitee/ISSUE_TEMPLATE.md)，两站任选其一。没有标签权限也可以正常投稿。

## 上传前检查

1. 只提供考试已结束、可以公开分享的材料。先遮盖学生姓名、学号、成绩、个人联系方式与无关签名。请勿上传未公开的备用卷、群聊天记录、私有网盘凭据或带访问令牌的链接。
2. 保留题号、公式上下标、图的全部边界与可公开的印刷出题信息。按页排序，说明缺页、模糊处和手写批注。考试日期、出题日期和拍摄时间分开记录。未知项请填“原图未显示”。
3. 纠错时写明哪一版、哪一页、哪一题、当前内容、建议改法和依据。图形问题请标出箭头、节点或对应边。参考答案请附推导与验算，标明来源、作者或实际使用的模型。

## 提交 LaTeX 的流程

正式目录中的试卷和参考答案统一采用[试卷与参考答案排版规范](templates/README.md)。新卷可从两份起稿模板开始，运行 `python scripts/preview_template.py` 在本地预览完整实例。

1. Fork 后从最新 `main` 建分支。一个 PR 聚焦一套试卷或一组相关修订，附关联 Issue。
2. 按科目、学年、学期、考试类型、可选标签、卷别建目录，例如 `exams/微积分/2021-2022学年/第1学期/期末/第一层次/A卷/main.tex`。解析放在同级 `A卷参考答案/`。期中使用 `试卷/` 和 `参考答案/`。校区、层次、双语等标签都放在考试类型之后。
3. 在 [catalog.json](catalog.json) 增加记录，复制相近学科的抬头结构。在正文开头调用 `\input{archive.tex}`，导言区加载 `graphicx,xcolor,hyperref`。答案暂缺时将 `answer` 设为 `null`。详细字段、排版及验算见 [AGENTS.md](AGENTS.md)。
4. 配置 Python 3.10+、含 `qrcode` 的 TeX Live 和 Poppler，在仓库根目录执行以下命令。将示例 ID 替换为自己的记录 ID。

```sh
python -m pip install -r requirements.txt
python scripts/build_exams.py --id dsp-23
python scripts/archive.py --check --verify
git diff --check
```

5. 打开生成的 PDF，逐页与原件对照。提交源码、必要图件、生成的抬头、中文命名 PDF、目录及 README。不要提交本机的 `main.pdf`、日志或缓存。PR 中附核对记录与仍有疑问的题号。普通贡献者无需修改 Wiki，也无需任何发布密钥。

## 导出试卷和参考答案

在仓库根目录运行以下命令，生成一个只含 PDF 的文件夹和同名 ZIP。每套试卷和参考答案分开保存，文件名以课程名开头。

```sh
python scripts/export_exams.py --output "incoming/分享/试卷与参考答案" --id circuit-21 --id probability-23
```

可以重复指定 `--id`。省略全部 `--id` 时，导出正式目录中已有参考答案的所有试卷。脚本仅在本地运行，逐份核对原文件、导出文件和 ZIP 内的内容。再次运行会复用一致的结果。目标内容有变化时，脚本会停止，请换一个输出目录以保留旧版。

## 标签和归档进度

| 标签 | 用途 |
| --- | --- |
| `submission` | 试卷或原始材料投稿 |
| `solution` | 参考答案、推导与图解 |
| `correction` | 试题、答案、图示或信息勘误 |
| `needs-review` | 等待核对原件与推导 |
| `needs-source` | 需要补充清晰原件或题页 |
| `archived` | 已编译并归档到主分支 |

GitHub 表单会附上类型和 `needs-review`。PR 标题以 `[投稿]`、`[答案]` 或 `[纠错]` 开头，便于自动分类。维护者核对后可添加 `needs-source` 请求补件。合并并确认两站可读后，移除待核对标签，加上 `archived` 并关闭关联 Issue。

## 发布与同步

GitHub 主分支会检查目录、两种二维码、变更涉及的卷和网站阅读功能。通过后自动部署 [GitHub Pages](https://wzp100.github.io/NWU-Exam-Archive/)，再更新 GitHub Wiki 的项目介绍与投稿说明。维护者使用 `python scripts/publish.py` 同步两站主仓库和 Gitee Wiki，不向 GitHub 传递 Gitee 凭据。

## 本地预览网站

在仓库根目录安装前述 Python 依赖，准备 curl，再运行以下命令。首次构建会下载并校验固定版本的 PDF.js。

```sh
python scripts/pages.py
python -m http.server 8000 --bind 127.0.0.1 --directory tmp/pages/site
```

打开 http://127.0.0.1:8000/ 。网站直接使用已提交的命名 PDF，无需再次生成图片。修改 `web/` 或目录后重新运行构建。完整的阅读链接以 `#试卷ID/paper`、`#试卷ID/answer` 或 `#试卷ID/both` 结尾。

改动网站或发布脚本时可在另一个终端运行以下检查。已有 Chrome 也可通过环境变量 `BROWSER_CHANNEL=chrome` 指定，无需另装 Chromium。

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/test_pages.py
```

构建目录 `tmp/pages/` 仅供本地和 CI 使用。禁止提交下载包、站点副本和测试截图。
