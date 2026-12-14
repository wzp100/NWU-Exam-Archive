 # NWU-Exam-Archive (西北大学试卷存档计划)

本项目旨在将西北大学（NWU）各学院、各专业的期末试卷进行**数字化归档**。通过使用 LaTeX 和 TikZ 绘图，我们将模糊的扫描图片转化为清晰、可搜索、可无损缩放的 PDF 文档。

---

## 试卷与参考答案

| 课程 | 学年及学期 | 期末试卷 | 非官方参考答案 |
| --- | --- | --- | --- |
| 数字信号处理 | 2023–2024 学年第一学期 | [A 卷 PDF](exams/数字信号处理/2023-2024学年/第1学期/期末/A卷/数字信号处理-2023-2024学年-第1学期-期末-A卷.pdf) · [LaTeX](exams/数字信号处理/2023-2024学年/第1学期/期末/A卷/main.tex) | [逐题详解 PDF](exams/数字信号处理/2023-2024学年/第1学期/期末/A卷参考答案/数字信号处理-2023-2024学年-第1学期-期末-A卷参考答案.pdf) · [LaTeX](exams/数字信号处理/2023-2024学年/第1学期/期末/A卷参考答案/main.tex) |
| 数字信号处理 | 2024–2025 学年第一学期 | [A 卷 PDF](exams/数字信号处理/2024-2025学年/第1学期/期末/A卷/数字信号处理-2024-2025学年-第1学期-期末-A卷.pdf) · [LaTeX](exams/数字信号处理/2024-2025学年/第1学期/期末/A卷/main.tex) | [逐题详解 PDF](exams/数字信号处理/2024-2025学年/第1学期/期末/A卷参考答案/数字信号处理-2024-2025学年-第1学期-期末-A卷参考答案.pdf) · [LaTeX](exams/数字信号处理/2024-2025学年/第1学期/期末/A卷参考答案/main.tex) |
| 数字信号处理 | 2025–2026 学年第一学期 | [A 卷 PDF](exams/数字信号处理/2025-2026学年/第1学期/期末/A卷/数字信号处理-2025-2026学年-第1学期-期末-A卷.pdf) · [LaTeX](exams/数字信号处理/2025-2026学年/第1学期/期末/A卷/main.tex) | [逐题详解 PDF](exams/数字信号处理/2025-2026学年/第1学期/期末/A卷参考答案/数字信号处理-2025-2026学年-第1学期-期末-A卷参考答案.pdf) · [LaTeX](exams/数字信号处理/2025-2026学年/第1学期/期末/A卷参考答案/main.tex) |

## 📚 目录

1. [环境搭建 (Installation)](https://www.google.com/search?q=%231-%E7%8E%AF%E5%A2%83%E6%90%AD%E5%BB%BA-installation)
2. [VS Code 配置 (Configuration)](https://www.google.com/search?q=%232-vs-code-%E9%85%8D%E7%BD%AE-configuration)
3. [项目结构 (Project Structure)](https://www.google.com/search?q=%233-%E9%A1%B9%E7%9B%AE%E7%BB%93%E6%9E%84-project-structure)
4. [如何添加新试卷 (How to Add)](https://www.google.com/search?q=%234-%E5%A6%82%E4%BD%95%E6%B7%BB%E5%8A%A0%E6%96%B0%E8%AF%95%E5%8D%B7-how-to-add)
5. [编译指南 (Compilation)](https://www.google.com/search?q=%235-%E7%BC%96%E8%AF%91%E6%8C%87%E5%8D%97-compilation)
6. [Git 管理规范](https://www.google.com/search?q=%236-git-%E7%AE%A1%E7%90%86%E8%A7%84%E8%8C%83)

---

## 1. 环境搭建 (Installation)

在开始之前，你需要在本地计算机上安装 LaTeX 编译环境和编辑器。

### 第一步：安装 TeX Live (编译器)

TeX Live 是最完整的 LaTeX 发行版。为了下载速度，请务必使用国内镜像。

1. 访问 [清华大学开源软件镜像站 (TUNA)](https://mirrors.tuna.tsinghua.edu.cn/CTAN/systems/texlive/Images/)。
2. 下载最新的 `.iso` 文件（例如 `texlive2024.iso`），大小约 5GB。
3. **Windows 用户**：
* 双击加载 ISO 镜像。
* 右键 `install-tl-windows.bat`，选择 **“以管理员身份运行”**。
* 点击“安装”，等待约 20-40 分钟（直至出现“欢迎进入 TeX Live 的世界”）。


4. **验证安装**：打开终端（CMD/PowerShell），输入 `xelatex -v`，若显示版本号则安装成功。

### 第二步：安装 VS Code (编辑器)

1. 前往 [VS Code 官网](https://code.visualstudio.com/) 下载并安装。
2. 打开 VS Code，点击左侧扩展图标（Extensions）。
3. 搜索并安装插件：**LaTeX Workshop** (作者: James Yu)。

---

## 2. VS Code 配置 (Configuration)

为了完美支持中文（`ctex`）和自动化编译，我们需要配置 VS Code 强制使用 `xelatex` 引擎。

1. 在项目根目录下，创建一个文件夹叫 `.vscode`。
2. 在里面新建一个文件 `settings.json`。
3. 将以下代码完全复制进去：

```json
{
    // === LaTeX Workshop 核心配置 ===

    // 1. 定义编译工具链
    "latex-workshop.latex.tools": [
        {
            // 专用于中文编译的 xelatex 工具
            "name": "xelatex",
            "command": "xelatex",
            "args": [
                "-synctex=1",
                "-interaction=nonstopmode",
                "-file-line-error",
                "%DOCFILE%" // 代表当前打开的文件
            ]
        },
        {
            // 辅助工具：清理中间文件
            "name": "latexmk",
            "command": "latexmk",
            "args": [
                "-synctex=1",
                "-interaction=nonstopmode",
                "-file-line-error",
                "-pdf",
                "-outdir=%OUTDIR%",
                "-pdflatex=xelatex %O %S", // 强制指定后端为 xelatex
                "%DOCFILE%"
            ]
        }
    ],

    // 2. 定义编译配方 (Recipe)
    "latex-workshop.latex.recipes": [
        {
            // 默认配方：只运行一次 xelatex (速度快，适合调试)
            "name": "XeLaTeX (Simple)",
            "tools": [
                "xelatex"
            ]
        },
        {
            // 完整配方：自动处理参考文献和交叉引用 (编译慢，发布用)
            "name": "XeLaTeX -> BibTeX -> XeLaTeX*2",
            "tools": [
                "xelatex",
                "bibtex",
                "xelatex",
                "xelatex"
            ]
        }
    ],

    // 3. 设置默认配方
    "latex-workshop.latex.recipe.default": "XeLaTeX (Simple)",

    // 4. 保存文件时自动编译 (可选：onFileChange 或 never)
    "latex-workshop.latex.autoBuild.run": "onFileChange",

    // 5. 编译出错时是否弹出提示
    "latex-workshop.message.error.show": false,
    "latex-workshop.message.warning.show": false
}

```

---

## 3. 项目结构 (Project Structure)

为了保证长期维护不混乱，请严格遵守以下目录结构。我们**不使用**共用模版文件夹，每份试卷独立成一个文件夹，互不干扰。

```text
NWU-Exam-Archive/
├── .vscode/               # 编辑器配置
│   └── settings.json
├── .gitignore             # Git 忽略文件
├── README.md              # 项目说明书
└── exams/                 # 试卷总目录
    ├── Information_School/     # 1. 学院 (英文命名)
    │   └── Computer_Science/   # 2. 专业/系
    │       └── Data_Structure/ # 3. 科目
    │           └── 2023_Fall/  # 4. 学年_学期
    │               ├── main.tex      # 试卷主文件 (直接编译它)
    │               └── figures/      # 存放该试卷的图片
    │                   └── q1_graph.png
    └── Physics_School/
        └── Basic_Physics/
            └── 2021_Fall/
                ├── main.tex
                └── figures/

```

---

## 4. 如何添加新试卷 (How to Add)

### 第一步：创建目录

按照上述结构创建文件夹。例如：`exams/Physics_School/Basic_Physics/2021_Fall/`。

### 第二步：创建 `main.tex`

在新建的目录下创建 `main.tex`。

### 第三步：复制标准代码

为了不需要外部模板文件，请将以下**“全功能独立版代码”**复制到 `main.tex` 中。你需要修改的地方已用注释标出。

```latex
% !TeX program = xelatex
\documentclass[12pt, a4paper]{ctexart} % 使用 ctexart 支持中文

% === 宏包引入区 ===
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[left=2.5cm, right=2.5cm, top=2.5cm, bottom=2.5cm]{geometry} % 页边距
\usepackage{amsmath, amssymb, bm} % 数学公式
\usepackage{enumitem}             % 列表定制
\usepackage{tikz}                 % 绘图神器
\usetikzlibrary{patterns, arrows.meta, calc}
\usepackage{fancyhdr}             % 页眉页脚
\usepackage{tabularx}             % 表格
\usepackage{lastpage}             % 计算总页数

% === 试卷样式设置 ===
\pagestyle{fancy}
\fancyhf{}
\cfoot{第 \thepage 页 / 共 \pageref{LastPage} 页} % 页脚
\renewcommand{\headrulewidth}{0pt}

% === 自定义命令 ===
% 选择题选项格式化 (自动对齐)
\newcommand{\fourchoices}[4]{
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l l l}
        A. #1 & B. #2 & C. #3 & D. #4
    \end{tabular*}
}
\newcommand{\twochoices}[4]{
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l}
        A. #1 & B. #2
    \end{tabular*}
    \vspace{0.1cm}
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l}
        C. #3 & D. #4
    \end{tabular*}
}

\begin{document}

% ==========================================
%            在此处修改试卷信息
% ==========================================
\begin{center}
    {\Large \textbf{西北大学 202X --- 202X 学年第 X 学期本科期末考试}} \\[0.8cm]
    \textbf{考试科目： \underline{在此处填写科目名称}}
\end{center}
\vspace{0.5cm}

% ==========================================
%              在此处开始答题
% ==========================================

\section*{一、选择题}

\begin{enumerate}[label=\arabic*., leftmargin=*]
    \item 这是一个选择题的示例。（ \hspace{1cm} ）
    \\[0.2cm]
    \fourchoices{选项A}{选项B}{选项C}{选项D}
    
    \item 这是一个带图的题目示例。
    \begin{center}
        \begin{tikzpicture}
            \draw[thick] (0,0) circle (1cm);
            \node at (0,0) {TikZ};
        \end{tikzpicture}
    \end{center}
\end{enumerate}

\section*{二、计算题}

\begin{enumerate}[label=\arabic*., leftmargin=*]
    \item 请证明 $E=mc^2$。
\end{enumerate}

\end{document}

```

---

## 5. 编译指南 (Compilation)

### 在 VS Code 中编译

1. 打开任意一份试卷的 `main.tex`。
2. **方法 A (快捷键)**：按下 `Ctrl + Alt + B`。
3. **方法 B (侧边栏)**：点击左侧 "TeX" 图标 -> 点击 "Build LaTeX project"。
4. **查看结果**：编译成功后，点击右上角的放大镜图标 (View PDF)，或者按 `Ctrl + Alt + V`。

### 常见问题

* **报错 `File not found**`：通常是因为图片路径不对。建议图片和 `main.tex` 放在一起，或者放在 `figures/` 子目录并使用 `\includegraphics{figures/xxx.jpg}`。
* **中文乱码**：确保文件右下角显示编码为 `UTF-8`，并且开头有 `% !TeX program = xelatex`。

---

## 6. Git 管理规范

由于 LaTeX 编译会生成大量临时文件（如 `.aux`, `.log`, `.fls`），这些**绝对不应该**提交到 GitHub。

请在项目根目录创建 `.gitignore` 文件，并填入以下内容：

```gitignore
# LaTeX 临时文件
*.aux
*.log
*.out
*.synctex.gz
*.toc
*.fls
*.fdb_latexmk
*.xdv
*.bbl
*.blg

# PDF 文件 (可选：如果你只想保存源码，不存生成的PDF，就加上这行)
# *.pdf

# VS Code 配置 (建议保留，方便团队同步)
# .vscode/

```

### 提交步骤

```bash
git add .
git commit -m "Add: 2021 Fall Physics Exam"
git push

```
