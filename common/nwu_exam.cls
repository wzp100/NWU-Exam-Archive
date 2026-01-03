% common/nwu_exam.cls
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{nwu_exam}[2025/01/04 v1.0 NWU Exam Standard Template]

% 1. 继承基础类 (ctexart 支持中文)
\LoadClass[12pt, a4paper]{ctexart}

% 2. 加载常用宏包 (所有试卷都会用到的)
\RequirePackage{geometry}       % 页面设置
\RequirePackage{amsmath, amssymb, bm} % 数学公式
\RequirePackage{graphicx}       % 图片
\RequirePackage{enumitem}       % 列表定制
\RequirePackage{fancyhdr}       % 页眉页脚
\RequirePackage{tabularx}       % 宽表格
\RequirePackage{tikz}           % 绘图
\RequirePackage{lastpage}       % 计算总页数
\RequirePackage{anyfontsize}    % 任意字体大小
\RequirePackage{ifthen}         % 逻辑判断

% 3. 页面布局设置 (模拟试卷样式)
\geometry{left=2.5cm, right=2.5cm, top=3.0cm, bottom=2.5cm}

% 4. 定义试卷元数据变量
\newcommand{\@examyear}{202X-202X}
\newcommand{\@examterm}{1}
\newcommand{\@examsubject}{未知科目}
\newcommand{\@examtype}{A} % A卷或B卷

% 提供给用户设置的接口命令
\newcommand{\examsetup}[4]{
    \renewcommand{\@examyear}{#1}
    \renewcommand{\@examterm}{#2}
    \renewcommand{\@examsubject}{#3}
    \renewcommand{\@examtype}{#4}
}

% 5. 页眉页脚设置
\pagestyle{fancy}
\fancyhf{} % 清空默认
% 页眉中心内容：西北大学抬头
\fancyhead[C]{
    \makebox[0pt][c]{
        \begin{minipage}[b]{1.0\textwidth}
            \centering
            {\songti \zihao{3} \textbf{西北大学 \@examyear 学年第 \@examterm 学期本科期末考试}} \\[0.2cm]
            {\heiti \zihao{4} \textbf{考试科目：\underline{\@examsubject} \hspace{1cm} 试卷类型：\underline{\@examtype 卷}}}
        \end{minipage}
    }
}
% 页脚：页码
\fancyfoot[C]{\small 第 \thepage 页 \ / \ 共 \pageref{LastPage} 页}
\renewcommand{\headrulewidth}{0pt} % 去掉页眉横线

% 6. 定义题型格式工具

% 选择题选项排版 (自动判断一行放几个)
% 4个选项
\newcommand{\fourchoices}[4]{
    \par\nopagebreak
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l l l}
        A. #1 & B. #2 & C. #3 & D. #4
    \end{tabular*}
    \vspace{0.2em}
}
% 2个选项
\newcommand{\twochoices}[4]{
    \par\nopagebreak
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l}
        A. #1 & B. #2
    \end{tabular*}
    \vspace{0.1em}
    \begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l}
        C. #3 & D. #4
    \end{tabular*}
    \vspace{0.2em}
}

% 填空题的下划线 (自动撑开宽度)
\newcommand{\blank}[1][2cm]{\underline{\makebox[#1]{}}}

% 大题标题样式 (一、选择题...)
\newcommand{\sectiontitle}[2]{
    \section*{#1、#2}
}

% 7. 答案隐藏功能 (关键！用于生成学生版/教师版)
\newif\ifshowanswer
\showanswertrue % 默认显示答案，如果想生成学生版，在main.tex里设为false

\newcommand{\ans}[1]{
    \ifshowanswer
        \textbf{\textcolor{blue}{【答案：#1】}}
    \else
        \phantom{答案} % 占位但不显示
    \fi
}

\endinput