"""一键运行所有测试并生成合并报告"""
import os
import sys
import subprocess
import re
from datetime import datetime


# 项目根目录（utils 的父目录）
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_test_suite(suite_name, suite_dir, script_name='run_all_tests.py'):
    """运行单个测试套件

    Args:
        suite_name: 测试套件名称（如 '深度接口' 或 '统一接口'）
        suite_dir: 测试套件目录名（如 'test_deep' 或 'test_v2_new'）
        script_name: 运行脚本名称

    Returns:
        tuple: (exit_code, report_path)
    """
    run_script = os.path.join(PROJECT_ROOT, suite_dir, script_name)
    if not os.path.exists(run_script):
        print(f"[ERROR] 未找到运行脚本: {run_script}")
        return 1, None

    print(f"\n{'='*60}")
    print(f"  开始运行 {suite_name} 测试 ({suite_dir})")
    print(f"{'='*60}\n")

    result = subprocess.run(
        [sys.executable, run_script],
        cwd=PROJECT_ROOT,
    )
    return result.returncode


def parse_html_report(report_path):
    """解析 HTML 报告，提取统计数据"""
    if not os.path.exists(report_path):
        return None

    with open(report_path, 'r', encoding='utf-8') as f:
        html = f.read()

    # 提取总数、通过数、失败数
    total_match = re.search(r'<div class="card total"><div class="num">(\d+)</div>', html)
    pass_match = re.search(r'<div class="card pass"><div class="num">(\d+)</div>', html)
    fail_match = re.search(r'<div class="card fail"><div class="num">(\d+)</div>', html)

    total = int(total_match.group(1)) if total_match else 0
    passed = int(pass_match.group(1)) if pass_match else 0
    failed = int(fail_match.group(1)) if fail_match else 0

    # 提取表格行
    tbody_match = re.search(r'<tbody>(.*?)</tbody>', html, re.DOTALL)
    rows_html = tbody_match.group(1) if tbody_match else ''

    return {
        'total': total,
        'passed': passed,
        'failed': failed,
        'rows_html': rows_html,
    }


def merge_reports():
    """合并两个测试套件的报告"""
    deep_report = os.path.join(PROJECT_ROOT, 'test_deep', 'reports', 'report_deep.html')
    v2_report = os.path.join(PROJECT_ROOT, 'test_v2_new', 'reports', 'report.html')

    deep_data = parse_html_report(deep_report)
    v2_data = parse_html_report(v2_report)

    if not deep_data and not v2_data:
        print("[ERROR] 未找到任何测试报告")
        return

    # 合并统计
    total = (deep_data['total'] if deep_data else 0) + (v2_data['total'] if v2_data else 0)
    passed = (deep_data['passed'] if deep_data else 0) + (v2_data['passed'] if v2_data else 0)
    failed = (deep_data['failed'] if deep_data else 0) + (v2_data['failed'] if v2_data else 0)

    # 合并表格行，重新编号
    all_rows = ''
    suite_index = 0

    for data, suite_name in [(deep_data, '深度接口'), (v2_data, '统一接口')]:
        if not data:
            continue

        # 每个套件重新从1开始编号
        row_num = 1

        # 如果不是第一个套件，添加分割线
        if suite_index > 0:
            all_rows += f'''
        <tr class="suite-divider">
            <td colspan="8" style="background: #e8e6ff; padding: 12px 14px; font-size: 14px; font-weight: 700; color: #6c5ce7; text-align: center; border-bottom: 2px solid #d4d0ff;">
                ─────────── {suite_name} ───────────
            </td>
        </tr>'''

        rows = data['rows_html']
        # 替换序号
        def replace_row_num(match):
            nonlocal row_num
            old_num = match.group(1)
            result = match.group(0).replace(f'<td>{old_num}</td>', f'<td>{row_num}</td>')
            row_num += 1
            return result
        rows = re.sub(r'<td>(\d+)</td>', replace_row_num, rows, count=1)
        # 简单处理：直接用正则替换每行开头的序号
        row_pattern = re.compile(r'<tr class="result-row">\s*<td>\d+</td>')
        def replacer(m):
            nonlocal row_num
            result = m.group(0).replace(re.search(r'<td>\d+</td>', m.group(0)).group(), f'<td>{row_num}</td>')
            row_num += 1
            return result
        rows = row_pattern.sub(replacer, rows)
        all_rows += rows
        suite_index += 1

    # 生成合并报告
    report_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>接口自动化测试报告</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
               background: #f4f6f9; color: #333; padding: 24px; }}
        .header {{ background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff;
                   padding: 28px 32px; border-radius: 10px; margin-bottom: 24px; }}
        .header h1 {{ font-size: 22px; margin-bottom: 8px; }}
        .header .meta {{ font-size: 13px; opacity: 0.85; }}
        .summary {{ display: flex; gap: 16px; margin-bottom: 24px; }}
        .summary .card {{ background: #fff; border-radius: 8px; padding: 18px 24px;
                          flex: 1; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
                          text-align: center; }}
        .card .num {{ font-size: 32px; font-weight: 700; }}
        .card .label {{ font-size: 13px; color: #666; margin-top: 4px; }}
        .card.total .num {{ color: #6c5ce7; }}
        .card.pass .num {{ color: #28a745; }}
        .card.fail .num {{ color: #dc3545; }}
        table {{ width: 100%; border-collapse: collapse; background: #fff;
                 border-radius: 8px; overflow: hidden;
                 box-shadow: 0 1px 4px rgba(0,0,0,0.08); }}
        th {{ background: #f0f3f7; padding: 12px 14px; text-align: left;
              font-size: 13px; color: #555; border-bottom: 2px solid #e0e4ea; }}
        td {{ padding: 12px 14px; border-bottom: 1px solid #eee; font-size: 13px;
              vertical-align: top; }}
        .result-row:hover {{ background: #f8fafd; }}
        .url {{ word-break: break-all; font-size: 12px; color: #6c5ce7; }}
        .status-badge {{ display: inline-block; padding: 3px 10px; border-radius: 12px;
                         color: #fff; font-size: 12px; font-weight: 600; }}
        .toggle {{ cursor: pointer; color: #6c5ce7; font-size: 12px; font-weight: 600;
                   user-select: none; }}
        .toggle:hover {{ text-decoration: underline; }}
        .json-block {{ background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 6px;
                       padding: 10px; font-size: 11px; line-height: 1.5;
                       max-height: 300px; overflow: auto; white-space: pre-wrap;
                       word-break: break-all; margin-top: 6px; display: none; }}
        details[open] .json-block {{ display: block; }}
        .type-badge {{ display: inline-block; padding: 2px 8px; border-radius: 10px;
                       color: #fff; font-size: 10px; font-weight: 600; margin-left: 6px; }}
        .screenshots {{ margin-top: 8px; }}
        .screenshots details {{ margin-bottom: 6px; }}
        .suite-divider {{ background: #e8e6ff; padding: 10px 14px; font-size: 14px;
                          font-weight: 700; color: #6c5ce7; border-bottom: 2px solid #d4d0ff; }}
        .footer {{ text-align: center; color: #999; font-size: 12px; margin-top: 24px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>接口自动化测试报告</h1>
        <div class="meta">报告生成时间：{report_time} &nbsp;|&nbsp; 测试套件：深度接口 + 统一接口</div>
    </div>

    <div class="summary">
        <div class="card total"><div class="num">{total}</div><div class="label">总计用例</div></div>
        <div class="card pass"><div class="num">{passed}</div><div class="label">通过</div></div>
        <div class="card fail"><div class="num">{failed}</div><div class="label">失败</div></div>
    </div>

    <table>
        <thead>
            <tr>
                <th style="width:36px">#</th>
                <th>接口名称</th>
                <th>结果</th>
                <th>执行时间</th>
                <th>请求 URL</th>
                <th>Headers</th>
                <th>Body</th>
                <th>响应内容</th>
            </tr>
        </thead>
        <tbody>
            {all_rows}
        </tbody>
    </table>

    <div class="footer">接口自动化测试报告 &copy; {datetime.now().year}</div>
</body>
</html>'''

    # 保存合并报告
    reports_dir = os.path.join(PROJECT_ROOT, 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    report_file = os.path.join(reports_dir, 'report_all.html')
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'\n{"="*60}')
    print(f' 合并测试报告已生成: {report_file}')
    print(f' 总计: {total} | 通过: {passed} | 失败: {failed}')
    print(f'{"="*60}')


if __name__ == '__main__':
    # 将项目根目录添加到 Python 路径
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)

    # 运行两个测试套件
    exit_code = 0

    code1 = run_test_suite('深度接口', 'test_deep', 'run_tests_deep.py')
    if code1 != 0:
        exit_code = 1

    code2 = run_test_suite('统一接口', 'test_v2_new', 'run_tests_v2.py')
    if code2 != 0:
        exit_code = 1

    # 合并报告
    merge_reports()

    sys.exit(exit_code)
