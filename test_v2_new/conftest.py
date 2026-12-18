import json
import os
import pytest
import glob
from datetime import datetime

from config import EXPECTED_CODE
from utils.smart_operation import SmartOperationHelper


# 会话开始时间（全局变量）
_session_start_time = None


def pytest_sessionstart(session):
    """测试会话开始时记录开始时间"""
    global _session_start_time
    _session_start_time = datetime.now()


def run_case(results, client, name, api, body):
    """执行单个接口用例并记录结果。

    无论成功、业务失败还是请求异常，都会向 results 追加一条记录，
    保证测试报告覆盖所有接口。返回响应 JSON。
    """
    start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    record = {
        'name': name,
        'time': start_time,
        'end_time': '',
        'url': f'{client.base_url}{api}',
        'headers': {},
        'body': body,
        'response': {},
        'passed': False,
        'type': 'api',
        'screenshots': [],
    }
    try:
        response, url, headers, req_body = client.post(api, body)
        record['end_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        record['url'] = url
        record['headers'] = headers
        record['body'] = req_body
        record['response'] = response
        record['passed'] = response.get('code') == EXPECTED_CODE
        results.append(record)
        return response
    except Exception as e:
        record['end_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        record['response'] = {'error': f'{type(e).__name__}: {e}'}
        results.append(record)
        raise


def run_smart_case(results, name, passed, screenshots=None, url='', response=None):
    """执行智能运营平台操作用例并记录结果。

    Args:
        results: 测试结果列表
        name: 用例名称
        passed: 是否通过
        screenshots: 截图文件路径列表
        url: 操作页面 URL
        response: 操作响应信息
    """
    start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    record = {
        'name': name,
        'time': start_time,
        'end_time': start_time,
        'url': url,
        'headers': {},
        'body': {},
        'response': response or {'message': '智能运营平台操作'},
        'passed': passed,
        'type': 'smart_operation',
        'screenshots': screenshots or [],
    }
    results.append(record)
    return passed


@pytest.fixture(scope="session")
def smart_helper():
    """智能运营平台辅助工具（session 级别，所有测试模块共享同一个浏览器）"""
    helper = SmartOperationHelper(headless=False)
    helper.start()
    yield helper
    helper.stop()


def pytest_sessionfinish(session, exitstatus):
    """测试结束后生成 HTML 报告"""
    global _session_start_time
    session_end_time = datetime.now()

    # 收集所有测试模块的结果
    all_results = []
    seen_classes = set()
    for item in session.items:
        cls = getattr(item, 'cls', None)
        if cls and hasattr(cls, 'test_results') and cls not in seen_classes:
            seen_classes.add(cls)
            all_results.extend(cls.test_results)

    if not all_results:
        return

    report_time = session_end_time.strftime('%Y-%m-%d %H:%M:%S')
    total = len(all_results)
    passed = sum(1 for r in all_results if r['passed'])
    failed = total - passed

    # 计算总耗时
    duration_str = ""
    if _session_start_time:
        duration_seconds = (session_end_time - _session_start_time).total_seconds()
        if duration_seconds < 60:
            duration_str = f"{duration_seconds:.1f} 秒"
        elif duration_seconds < 3600:
            minutes = int(duration_seconds // 60)
            seconds = int(duration_seconds % 60)
            duration_str = f"{minutes} 分 {seconds} 秒"
        else:
            hours = int(duration_seconds // 3600)
            minutes = int((duration_seconds % 3600) // 60)
            duration_str = f"{hours} 小时 {minutes} 分"

    start_time_str = _session_start_time.strftime('%Y-%m-%d %H:%M:%S') if _session_start_time else "N/A"
    end_time_str = session_end_time.strftime('%Y-%m-%d %H:%M:%S')

    rows_html = ''
    for i, r in enumerate(all_results, 1):
        status = 'PASS' if r['passed'] else 'FAIL'
        status_color = '#28a745' if r['passed'] else '#dc3545'
        status_icon = '&#10004;' if r['passed'] else '&#10008;'

        req_headers = _format_json(r['headers'])
        req_body = _format_json(r['body'])
        resp_body = _format_json(r['response'])

        # 生成截图 HTML
        screenshots_html = ''
        if r.get('screenshots'):
            screenshots_html = '<div class="screenshots">'
            for screenshot in r['screenshots']:
                screenshot_name = os.path.basename(screenshot)
                # 将绝对路径转换为相对路径（报告在 test_v2_new/reports 目录，截图在 test_deep/screenshots 目录）
                screenshot_rel_path = f'../../test_deep/screenshots/{screenshot_name}'
                screenshots_html += f'''
                <details>
                    <summary class="toggle">📷 {screenshot_name}</summary>
                    <img src="{screenshot_rel_path}" alt="{screenshot_name}" style="max-width:100%;border:1px solid #ddd;border-radius:4px;margin-top:6px;" />
                </details>'''
            screenshots_html += '</div>'

        # 根据类型显示不同的标签
        case_type = r.get('type', 'api')
        type_label = '智能运营' if case_type == 'smart_operation' else '接口'
        type_color = '#6c5ce7' if case_type == 'smart_operation' else '#00b894'

        rows_html += f'''
        <tr class="result-row">
            <td>{i}</td>
            <td>
                <strong>{r['name']}</strong>
                <span class="type-badge" style="background:{type_color}">{type_label}</span>
            </td>
            <td><span class="status-badge" style="background:{status_color}">{status_icon} {status}</span></td>
            <td><code>{r['time']}</code><br><code>{r['end_time']}</code></td>
            <td><code class="url">{r['url']}</code></td>
            <td>
                <details>
                    <summary class="toggle">Headers</summary>
                    <pre class="json-block">{req_headers}</pre>
                </details>
            </td>
            <td>
                <details>
                    <summary class="toggle">Body</summary>
                    <pre class="json-block">{req_body}</pre>
                </details>
            </td>
            <td>
                <details>
                    <summary class="toggle">Response</summary>
                    <pre class="json-block">{resp_body}</pre>
                </details>
                {screenshots_html}
            </td>
        </tr>'''

    env_url = all_results[0]['url'].split('/sms')[0] if all_results else 'N/A'
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>接口自动化测试报告</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
               background: #f4f6f9; color: #333; padding: 24px; }}
        .header {{ background: linear-gradient(135deg, #1a73e8, #4285f4); color: #fff;
                   padding: 28px 32px; border-radius: 10px; margin-bottom: 24px; }}
        .header h1 {{ font-size: 22px; margin-bottom: 8px; }}
        .header .meta {{ font-size: 13px; opacity: 0.85; }}
        .summary {{ display: flex; gap: 16px; margin-bottom: 24px; }}
        .summary .card {{ background: #fff; border-radius: 8px; padding: 18px 24px;
                          flex: 1; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
                          text-align: center; }}
        .card .num {{ font-size: 32px; font-weight: 700; }}
        .card .label {{ font-size: 13px; color: #666; margin-top: 4px; }}
        .card.total .num {{ color: #1a73e8; }}
        .card.pass .num {{ color: #28a745; }}
        .card.fail .num {{ color: #dc3545; }}
        .time-info {{ background: #fff; border-radius: 8px; padding: 16px 24px;
                      box-shadow: 0 1px 4px rgba(0,0,0,0.08); margin-bottom: 24px; }}
        .time-info .row {{ display: flex; justify-content: space-between; padding: 8px 0;
                          border-bottom: 1px solid #eee; }}
        .time-info .row:last-child {{ border-bottom: none; }}
        .time-info .label {{ color: #666; font-size: 14px; }}
        .time-info .value {{ color: #333; font-size: 14px; font-weight: 600; }}
        table {{ width: 100%; border-collapse: collapse; background: #fff;
                 border-radius: 8px; overflow: hidden;
                 box-shadow: 0 1px 4px rgba(0,0,0,0.08); }}
        th {{ background: #f0f3f7; padding: 12px 14px; text-align: left;
              font-size: 13px; color: #555; border-bottom: 2px solid #e0e4ea; }}
        td {{ padding: 12px 14px; border-bottom: 1px solid #eee; font-size: 13px;
              vertical-align: top; }}
        .result-row:hover {{ background: #f8fafd; }}
        .url {{ word-break: break-all; font-size: 12px; color: #1a73e8; }}
        .status-badge {{ display: inline-block; padding: 3px 10px; border-radius: 12px;
                         color: #fff; font-size: 12px; font-weight: 600; }}
        .toggle {{ cursor: pointer; color: #1a73e8; font-size: 12px; font-weight: 600;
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
        .footer {{ text-align: center; color: #999; font-size: 12px; margin-top: 24px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>SMS V2 接口自动化测试报告</h1>
        <div class="meta">报告生成时间：{report_time} &nbsp;|&nbsp; 测试环境：{env_url}</div>
    </div>

    <div class="time-info">
        <div class="row">
            <span class="label">开始时间</span>
            <span class="value">{start_time_str}</span>
        </div>
        <div class="row">
            <span class="label">结束时间</span>
            <span class="value">{end_time_str}</span>
        </div>
        <div class="row">
            <span class="label">总耗时</span>
            <span class="value">{duration_str}</span>
        </div>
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
            {rows_html}
        </tbody>
    </table>

    <div class="footer">接口自动化测试报告 &copy; {datetime.now().year}</div>
</body>
</html>'''

    report_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reports')
    os.makedirs(report_dir, exist_ok=True)

    # 生成带时间戳的报告文件名
    timestamp = session_end_time.strftime('%Y%m%d_%H%M%S')
    report_file = os.path.join(report_dir, f'report_{timestamp}.html')

    # 同时保存一份最新的报告（不带时间戳，方便快速访问）
    latest_report = os.path.join(report_dir, 'report.html')

    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(html)
    with open(latest_report, 'w', encoding='utf-8') as f:
        f.write(html)

    # 保留最新的5份报告，删除旧的
    report_pattern = os.path.join(report_dir, 'report_*.html')
    all_reports = sorted(glob.glob(report_pattern), reverse=True)

    if len(all_reports) > 5:
        for old_report in all_reports[5:]:
            try:
                os.remove(old_report)
                print(f'  已删除旧报告: {os.path.basename(old_report)}')
            except Exception as e:
                print(f'  删除报告失败: {old_report}, 错误: {e}')

    print(f'\n{"="*60}')
    print(f' 测试报告已生成: {report_file}')
    print(f' 最新报告: {latest_report}')
    if duration_str:
        print(f' 总耗时: {duration_str}')
    print(f'{"="*60}')


def _json_safe(obj):
    """将对象安全转为可 JSON 序列化的格式，base64 图片数据截断"""
    if isinstance(obj, dict):
        result = {}
        for k, v in obj.items():
            if isinstance(v, str) and len(v) > 200 and v.startswith('data:image'):
                result[k] = v[:50] + '...[base64已截断]'
            else:
                result[k] = _json_safe(v)
        return result
    elif isinstance(obj, list):
        return [_json_safe(item) for item in obj]
    return obj


def _format_json(obj):
    """格式化 JSON，截断 base64 数据"""
    return json.dumps(_json_safe(obj), ensure_ascii=False, indent=4)
