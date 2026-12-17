"""
save_token.py - 智能运营平台登录 Token 获取与保存工具

本模块用于通过浏览器手动登录后，自动获取并保存 cookies 到本地文件。
采用增量更新机制，不会覆盖已有的 token。

使用方式：直接运行本脚本
脚本会自动检测登录跳转完成（URL 离开登录页），登录成功后自动保存 token 并关闭浏览器。
"""

import json
import os
from playwright.sync_api import sync_playwright

# Token 持久化文件路径（自动定位，避免硬编码机器路径）
TOKEN_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "utils", "token.json")

# 浏览器持久化配置目录：保留 cookie / 设备指纹历史，避免每次都以"全新设备"
# 访问登录页，触发滑块验证风控的"操作过于频繁"软拦截
BROWSER_PROFILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".browser_profile")

# 智能运营平台配置
SITE_CONFIG = {
    "key": "smart_operation",
    "name": "智能运营后台",
    "login_url": "http://smart-operation-dev.cm253.com/login"
    # "login_url": "http://smart-operation-sit.cm253.com/login"
    # "login_url": "https://smart-operation.new253.com/login"
}


def load_existing_tokens():
    """加载已有的 token 文件（支持增量更新）

    Returns:
        dict: 已保存的 token 数据。若文件不存在或为旧格式则返回空字典。
    """
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # 兼容旧格式（直接是 cookies 列表的格式），视为无效数据
            if "cookies" in data and "smart_operation" not in data:
                return {}
            return data
    return {}


def save_site_token(site_key, site_name, login_url):
    """登录指定网站并获取 token

    启动浏览器并打开登录页面，等待用户手动登录后自动获取 cookies。

    Args:
        site_key: 站点标识（如 'smart_operation'）
        site_name: 站点显示名称
        login_url: 登录页面 URL

    Returns:
        dict: 包含 cookies 列表和登录 URL 的字典
    """
    with sync_playwright() as p:
        # 使用持久化上下文 + 本机 Chrome：
        # 1. 固定 user_data_dir，验证通过一次后设备 cookie 会保留，下次不再被风控当作全新设备
        # 2. channel="chrome" 用本机真实 Chrome，指纹比 Playwright 自带 Chromium 更接近普通用户
        # 3. --disable-blink-features=AutomationControlled 去掉 navigator.webdriver 自动化标记
        launch_kwargs = dict(
            user_data_dir=BROWSER_PROFILE_DIR,
            headless=False,
            no_viewport=True,
            args=[
                '--start-maximized',
                '--disable-blink-features=AutomationControlled',
            ],
        )
        try:
            context = p.chromium.launch_persistent_context(channel="chrome", **launch_kwargs)
        except Exception:
            # 本机未安装 Chrome 时回退到 Playwright 自带的 Chromium
            context = p.chromium.launch_persistent_context(**launch_kwargs)

        page = context.pages[0] if context.pages else context.new_page()

        # 访问登录页面
        print(f"\n访问 [{site_name}] 登录页面：{login_url}")
        page.goto(login_url)
        page.wait_for_timeout(2000)

        # 等待用户手动登录：通过监听 URL 跳转离开登录页判断登录成功
        print("请在浏览器中手动输入账号密码并登录...")
        print("脚本会自动检测登录成功，保存 token 后关闭浏览器（最长等待 5 分钟）")
        try:
            page.wait_for_url(
                lambda url: "login" not in url.lower(),
                timeout=300000
            )
            # 登录跳转完成后稍等页面加载，确保 cookie 已写入
            page.wait_for_timeout(3000)
            print("[OK] 检测到登录成功")
        except Exception as e:
            print(f"[WARN] 等待登录超时或失败：{e}")

        # 获取登录后的 cookies
        cookies = context.cookies()
        print(f"获取到 {len(cookies)} 个 cookies")

        # 关闭持久化上下文（浏览器会随之关闭，配置目录 .browser_profile 会保留）
        context.close()

    return {
        "cookies": cookies,
        "login_url": login_url
    }


def save_token():
    """保存智能运营平台 token（主入口函数）

    启动浏览器登录智能运营平台，获取并保存 token。
    采用增量更新机制，保留已有的其他站点 token。
    """
    print("=" * 50)
    print("登录智能运营平台获取 Token")
    print("=" * 50)

    # 加载已有 token（增量更新）
    token_data = load_existing_tokens()

    # 获取智能运营平台 token
    site = SITE_CONFIG
    site_token = save_site_token(site["key"], site["name"], site["login_url"])
    token_data[site["key"]] = site_token
    print(f"[OK] [{site['name']}] token 已获取")

    # 持久化到文件
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(token_data, f, ensure_ascii=False, indent=2)

    # 打印保存结果摘要
    print(f"\n[OK] Token 已保存到 {TOKEN_FILE}")
    for key in token_data:
        cookie_count = len(token_data[key].get("cookies", []))
        print(f"  - {key}: {cookie_count} 个 cookies")


if __name__ == "__main__":
    save_token()
