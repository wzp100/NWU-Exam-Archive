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

1. Fork 后从最新 `main` 建分支。一个 PR 聚焦一套试卷或一组相关修订，附关联 Issue。
2. 在 `exams/课程名/学年/第1学期/期末/A卷/` 建 `main.tex`，解析放在同级的 `A卷参考答案/`。有课程层次时在课程下再加一层。历史目录沿用原名。
3. 在 [catalog.json](catalog.json) 增加记录，复制相近学科的抬头结构。在正文开头调用 `\input{archive.tex}`，导言区加载 `graphicx,xcolor,hyperref`。答案暂缺时将 `answer` 设为 `null`。详细字段、排版及验算见 [AGENTS.md](AGENTS.md)。
4. 配置 Python 3.10+、TeX Live 和 Poppler，在仓库根目录执行以下命令。将示例 ID 替换为自己的记录 ID。

```sh
python -m pip install -r requirements.txt
python scripts/build_exams.py --id dsp-23
python scripts/archive.py --check --verify
git diff --check
```

5. 打开生成的 PDF，逐页与原件对照。提交源码、必要图件、生成的抬头与二维码、中文命名 PDF、目录及 README。不要提交本机的 `main.pdf`、日志或缓存。PR 中附核对记录与仍有疑问的题号。普通贡献者无需修改 Wiki，也无需任何发布密钥。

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

GitHub 主分支自动校验目录和二维码，编译受影响的卷，成功后发布 GitHub Wiki。新页面和预览从已提交的 PDF 生成。Gitee 主仓库和 Wiki 使用维护者本地已有的 Git 登录状态，通过 `python scripts/publish.py` 同步。Gitee Wiki 同样可以分页浏览，预览图由 GitHub Wiki 托管。无法访问预览时可直接下载 Gitee PDF。
