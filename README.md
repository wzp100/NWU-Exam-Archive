# NWU Exam Archive

一个面向“多学院 / 多专业 / 多科目 / 多年份”的试卷存档仓库（Monorepo）。核心目标：

- 试卷内容与公共模板分离：所有试卷共用 `common/` 下的 LaTeX 模板与资源
- 目录结构可扩展：`学院 -> 专业/系 -> 科目 -> 年份_学期`
- CI 仅编译本次变动相关的试卷（当 `common/` 变动时自动全量编译）
## ⚠️注意事项⚠️
PDF试卷以及试卷答案均由AI生成，本项目不承担AI识别错误的一切后果。


## 目录结构

```text
NWU-Exam-Archive/
├── common/                 # 公共模板与资源（全仓共享）
├── exams/                  # 试卷存放区（按学院/专业/科目/学期组织）
├── scripts/                # 构建/CI 脚本
└── .github/workflows/      # GitHub Actions
```

## 添加一份新试卷（建议流程）

exams\基础物理学\第一层次\2021-2022年\第一学期\期末试卷\A卷

1. 在 `exams/` 下按层级创建目录，并放入 `main.tex`（可选拆分 `question.tex`、`figures/` 等）
2. 在 `main.tex` 中使用公共模板：`\documentclass{nwu_exam}`
3. 本地编译：
   - Windows PowerShell：`powershell -ExecutionPolicy Bypass -File scripts/latexmk_exam.ps1 -Path exams/.../main.tex`
   - macOS/Linux：`bash scripts/latexmk_exam.sh exams/.../main.tex`

## CI（GitHub Actions）

- 默认工作流：`.github/workflows/build_on_push.yml`
- 行为：
  - 只编译本次变动影响到的试卷（定位到包含 `main.tex` 的试卷目录）
  - 若改动包含 `common/`，则编译全部 `exams/**/main.tex`
