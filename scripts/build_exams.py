import os
import subprocess
import platform

# 配置根目录名称，用于在生成文件名时去掉这一层（可选）
ROOT_DIR_NAME = "exams"

def build_pdf_from_path(root, file):
    # 1. 获取当前文件的完整目录路径
    dir_path = os.path.abspath(root)
    
    # 2. 将路径分割为列表
    # Windows 和 Mac/Linux 路径分隔符不同，os.path.sep 自动处理
    parts = dir_path.split(os.path.sep)
    
    # 3. 找到 'exams' 在路径中的位置，截取之后的部分作为文件名
    try:
        start_index = parts.index(ROOT_DIR_NAME)
        # 获取 exams 之后的所有文件夹名 (比如: 基础物理学, 第一层次, 2021-2022...)
        filename_parts = parts[start_index + 1:] 
    except ValueError:
        # 如果路径里没找到 exams，就用最后两层文件夹做名字
        filename_parts = parts[-3:]

    # 4. 用 "-" 拼接这些名字
    output_filename = "-".join(filename_parts)
    
    print(f"正在编译: {output_filename} ...")

    # 5. 调用 xelatex 命令
    # -jobname 参数是关键，它决定了输出 PDF 的名字
    # -outdir 参数决定输出文件放在哪（这里放在和 tex 同级目录）
    cmd = [
        "xelatex",
        "-interaction=nonstopmode",
        f"-jobname={output_filename}", 
        file
    ]

    # 执行命令
    subprocess.run(cmd, cwd=dir_path, check=True)

def main():
    # 遍历 exams 文件夹
    target_dir = os.path.join(os.getcwd(), "exams")
    
    for root, dirs, files in os.walk(target_dir):
        for file in files:
            if file == "main.tex":
                try:
                    build_pdf_from_path(root, file)
                    print(f"✅ 成功生成: {root}")
                except subprocess.CalledProcessError:
                    print(f"❌ 编译失败: {root}")

if __name__ == "__main__":
    main()