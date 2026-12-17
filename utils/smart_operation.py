"""
smart_operation.py - 智能运营平台操作辅助模块

提供资质审核、签名审核等操作的浏览器自动化功能。
使用 Playwright 加载保存的 token 实现免登录操作。
"""

import json
import os
from datetime import datetime
from playwright.sync_api import sync_playwright, Page, BrowserContext
from test_deep.config_deep import SIGNATURE_COMPANY_NAME


# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Token 文件路径
TOKEN_FILE = os.path.join(PROJECT_ROOT, "utils", "token.json")
# 浏览器持久化配置目录：保留 cookie / 设备指纹历史，避免每次都以"全新设备"访问
BROWSER_PROFILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".browser_profile")
# 智能运营平台资质审核页面 URL
SMART_AUDIT_QUALIFICATION_URL = "http://smart-operation-dev.cm253.com/child-risk/review/end-r-contractAudit-change"
# 智能运营平台签名审核页面 URL
SMART_AUDIT_SIGNATURE_URL = "http://smart-operation-dev.cm253.com/child-risk/review/sign-apply"
# 截图保存目录
SCREENSHOT_DIR = os.path.join(PROJECT_ROOT, "test_deep", "screenshots")


def load_token():
    """从文件加载智能运营平台 token

    Returns:
        list: cookies 列表，若文件不存在则返回空列表
    """
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "smart_operation" in data:
                return data["smart_operation"].get("cookies", [])
    return []


class SmartOperationHelper:
    """智能运营平台操作辅助类"""

    def __init__(self, headless: bool = False):
        """初始化辅助类

        Args:
            headless: 是否无头模式运行浏览器，默认 False（有头模式便于调试）
        """
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def start(self):
        """启动浏览器并注入 token

        使用持久化上下文 + 本机 Chrome，保留 cookie / 设备指纹历史，
        避免每次都以"全新设备"访问登录页触发风控。
        """
        self.playwright = sync_playwright().start()

        launch_kwargs = dict(
            user_data_dir=BROWSER_PROFILE_DIR,
            headless=self.headless,
            slow_mo=500,
            no_viewport=True,
            args=[
                '--start-maximized',
                '--disable-blink-features=AutomationControlled',
            ],
        )
        try:
            self.context = self.playwright.chromium.launch_persistent_context(channel="chrome", **launch_kwargs)
        except Exception:
            # 本机未安装 Chrome 时回退到 Playwright 自带的 Chromium
            self.context = self.playwright.chromium.launch_persistent_context(**launch_kwargs)

        # 同时加载保存的 token cookies（如果有的话）
        cookies = load_token()
        if cookies:
            self.context.add_cookies(cookies)
            print("[OK] 已加载智能运营平台 token")
        else:
            print("[WARN] 未找到 token 文件，依赖浏览器持久化登录状态")

        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        return self.page

    def stop(self):
        """关闭浏览器（持久化上下文关闭后浏览器 profile 保留）"""
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()

    def _take_screenshot(self, name: str) -> str:
        """截取当前页面截图并保存

        Args:
            name: 截图文件名（不含扩展名）

        Returns:
            str: 截图文件的绝对路径
        """
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        self.page.screenshot(path=filepath)
        print(f"[SCREENSHOT] {filepath}")
        return filepath

    def approve_qualification(self, company_name: str, timeout: int = 30000, max_retries: int = 3):
        """审核通过资质

        在智能运营平台搜索指定公司并审核通过其资质申请。
        如果未找到待审核记录，会自动重试。

        Args:
            company_name: 终端企业名称
            timeout: 操作超时时间（毫秒）
            max_retries: 最大重试次数

        Returns:
            tuple: (success: bool, screenshots: list) 操作是否成功和截图路径列表
        """
        page = self.page
        screenshots = []
        if not page:
            raise RuntimeError("浏览器未启动，请先调用 start()")

        for attempt in range(1, max_retries + 1):
            try:
                print(f"\n[INFO] 开始审核资质（第{attempt}次），公司名称: {company_name}")

                # 刷新页面确保获取最新数据
                page.reload(wait_until="networkidle")
                page.wait_for_timeout(2000)

                # 访问资质审核页面
                page.goto(SMART_AUDIT_QUALIFICATION_URL, wait_until="networkidle")
                page.wait_for_timeout(3000)
                screenshots.append(self._take_screenshot("资质审核_页面加载"))

                # 检查是否需要登录（URL 包含 login）
                if "login" in page.url.lower():
                    print("[WARN] Token 已失效，请重新运行 utils/save_token.py 登录")
                    return False, screenshots

                # 等待搜索框出现
                search_input = page.get_by_role("textbox", name="请输入终端企业名称")
                search_input.wait_for(state="visible", timeout=timeout)

                # 清空搜索框并输入公司名称
                search_input.click()
                search_input.fill("")
                page.wait_for_timeout(500)
                search_input.fill(company_name)
                page.wait_for_timeout(3000)
                page.get_by_role("button", name="搜 索").click()
                page.wait_for_timeout(3000)
                screenshots.append(self._take_screenshot("资质审核_搜索结果"))

                # 检查是否有"通过"按钮
                approve_button = page.get_by_text("通过", exact=True).first
                if not approve_button.is_visible(timeout=5000):
                    print(f"[WARN] 未找到待审核的资质记录，{5}秒后重试...")
                    page.wait_for_timeout(5000)
                    continue

                # 点击"通过"按钮
                approve_button.click()
                page.wait_for_timeout(1000)
                screenshots.append(self._take_screenshot("资质审核_点击通过"))

                # 确认弹窗
                confirm_button = page.get_by_role("button", name="确 定")
                confirm_button.click()
                page.wait_for_timeout(1000)
                screenshots.append(self._take_screenshot("资质审核_确认弹窗"))

                # 关闭成功提示
                ok_button = page.get_by_role("button", name="知道了")
                if ok_button.is_visible():
                    ok_button.click()
                    page.wait_for_timeout(1000)
                    screenshots.append(self._take_screenshot("资质审核_完成"))

                print(f"[OK] 资质审核通过成功: {company_name}")
                return True, screenshots

            except Exception as e:
                print(f"[ERROR] 资质审核失败（第{attempt}次）: {type(e).__name__}: {e}")
                if attempt < max_retries:
                    print(f"[INFO] {5}秒后重试...")
                    page.wait_for_timeout(5000)

        print(f"[ERROR] 资质审核失败，已重试{max_retries}次")
        return False, screenshots

    def approve_signature(self, company_name: str, timeout: int = 30000, max_retries: int = 2):
        """审核通过签名

        在智能运营平台搜索指定公司并审核通过其签名变更申请。
        如果未找到待审核记录，会自动重试。

        Args:
            company_name: 终端企业名称
            timeout: 操作超时时间（毫秒）
            max_retries: 最大重试次数

        Returns:
            tuple: (success: bool, screenshots: list) 操作是否成功和截图路径列表
        """
        page = self.page
        screenshots = []
        if not page:
            raise RuntimeError("浏览器未启动，请先调用 start()")

        for attempt in range(1, max_retries + 1):
            try:
                print(f"\n[INFO] 开始审核签名（第{attempt}次），公司名称: {company_name}")

                # 智能运营审核驳回签名
                page.goto(SMART_AUDIT_SIGNATURE_URL)
                screenshots.append(self._take_screenshot("签名审核_页面加载"))
                page.get_by_role("textbox", name="请输入签名搜索").click()
                page.get_by_role("textbox", name="请输入签名搜索").fill(SIGNATURE_COMPANY_NAME)
                page.get_by_role("button", name="搜 索").click()
                page.wait_for_timeout(2000)
                screenshots.append(self._take_screenshot("签名审核_搜索结果"))
                page.get_by_text("驳回", exact=True).first.click()
                page.wait_for_timeout(2000)
                screenshots.append(self._take_screenshot("签名审核_点击驳回"))
                page.locator("label").filter(has_text="测试").first.click()
                page.get_by_role("button", name="确 认").click()
                page.get_by_role("button", name="确 认").click()
                screenshots.append(self._take_screenshot("签名审核_完成"))

                print(f"[OK] 签名驳回成功")
                return True, screenshots

            except Exception as e:
                print(f"[ERROR] 签名驳回失败（第{attempt}次）: {type(e).__name__}: {e}")
                if attempt < max_retries:
                    print(f"[INFO] {5}秒后重试...")
                    page.wait_for_timeout(5000)

        print(f"[ERROR] 签名驳回失败，已重试{max_retries}次")
        return False, screenshots

    def reject_signature_change(self, signature_name: str, customer_name: str, timeout: int = 30000, max_retries: int = 2):
        """驳回签名变更申请

        在智能运营平台签名申请页面，点击变更申请，搜索签名和客户名称，然后驳回。

        Args:
            signature_name: 签名名称（如"创蓝云智"）
            customer_name: 客户名称（如"北京星际光年科技有限公司"）
            timeout: 操作超时时间（毫秒）
            max_retries: 最大重试次数

        Returns:
            tuple: (success: bool, screenshots: list) 操作是否成功和截图路径列表
        """
        page = self.page
        screenshots = []
        if not page:
            raise RuntimeError("浏览器未启动，请先调用 start()")

        for attempt in range(1, max_retries + 1):
            try:
                print(f"\n[INFO] 开始驳回签名变更申请（第{attempt}次），签名: {signature_name}, 客户: {customer_name}")

                # 访问签名申请页面
                page.goto(SMART_AUDIT_SIGNATURE_URL, wait_until="networkidle")
                page.wait_for_timeout(3000)
                screenshots.append(self._take_screenshot("签名变更驳回_页面加载"))

                # 检查是否需要登录
                if "login" in page.url.lower():
                    print("[WARN] Token 已失效，请重新运行 utils/save_token.py 登录")
                    return False, screenshots

                page.get_by_role("tab", name="变更申请").click()
                page.wait_for_timeout(2000)
                screenshots.append(self._take_screenshot("签名变更驳回_点击变更申请标签"))

                # 使用传入的参数进行搜索
                signature_search = page.get_by_role("textbox", name="请输入签名搜索")
                signature_search.click()
                signature_search.fill(signature_name)

                customer_search = page.get_by_role("textbox", name="请输入", exact=True)
                customer_search.click()
                customer_search.fill(customer_name)

                page.get_by_role("button", name="搜 索").click()
                page.wait_for_timeout(3000)
                screenshots.append(self._take_screenshot("签名变更驳回_搜索结果"))

                # 检查是否有搜索结果
                # 等待表格加载完成
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(2000)

                # 尝试多种方式定位驳回按钮
                reject_btn = None

                # 方式1：直接查找"驳回"文本
                reject_buttons = page.get_by_text("驳回", exact=True)
                count = reject_buttons.count()
                print(f"[INFO] 找到 {count} 个驳回按钮")

                if count == 0:
                    print("[ERROR] 未找到驳回按钮，可能搜索没有结果")
                    return False, screenshots

                # 查找可见的驳回按钮
                for i in range(count):
                    btn = reject_buttons.nth(i)
                    if btn.is_visible():
                        reject_btn = btn
                        print(f"[INFO] 使用第 {i+1} 个可见的驳回按钮")
                        break

                if reject_btn is None:
                    print("[WARN] 未找到可见的驳回按钮，尝试使用 JavaScript 点击第一个")
                    # 使用 JavaScript 直接点击第一个驳回按钮
                    page.evaluate("""
                        () => {
                            const buttons = Array.from(document.querySelectorAll('a')).filter(a => a.textContent.trim() === '驳回');
                            if (buttons.length > 0) {
                                buttons[0].click();
                            }
                        }
                    """)

                    page.wait_for_timeout(2000)
                else:
                    # 点击驳回按钮
                    reject_btn.click()
                    page.wait_for_timeout(2000)
                screenshots.append(self._take_screenshot("签名变更驳回_点击驳回"))
                page.locator("label").filter(has_text="测试").first.click()
                page.get_by_role("button", name="确 认").click()
                page.get_by_role("button", name="确 认").click()
                screenshots.append(self._take_screenshot("签名变更驳回_完成"))

                print(f"[OK] 签名变更申请驳回成功")
                return True, screenshots

            except Exception as e:
                print(f"[ERROR] 签名变更申请驳回失败（第{attempt}次）: {type(e).__name__}: {e}")
                if attempt < max_retries:
                    print(f"[INFO] {5}秒后重试...")
                    page.wait_for_timeout(5000)

        print(f"[ERROR] 签名变更申请驳回失败，已重试{max_retries}次")
        return False, screenshots

    def reject_qualification(self, company_name: str, reason: str = "自动化测试驳回", timeout: int = 30000):
        """驳回资质

        在智能运营平台搜索指定公司并驳回其资质申请。

        Args:
            company_name: 终端企业名称
            reason: 驳回原因
            timeout: 操作超时时间（毫秒）

        Returns:
            bool: 操作是否成功
        """
        page = self.page
        if not page:
            raise RuntimeError("浏览器未启动，请先调用 start()")

        try:
            print(f"\n[INFO] 开始驳回资质，公司名称: {company_name}")

            # 访问资质审核页面
            page.goto(SMART_AUDIT_QUALIFICATION_URL, wait_until="networkidle")
            page.wait_for_timeout(3000)

            # 检查是否需要登录
            if "login" in page.url.lower():
                print("[WARN] Token 已失效，请重新运行 utils/save_token.py 登录")
                return False

            # 等待搜索框出现
            search_input = page.get_by_role("textbox", name="请输入终端企业名称")
            search_input.wait_for(state="visible", timeout=timeout)

            # 输入公司名称并搜索
            search_input.click()
            search_input.fill(company_name)
            page.wait_for_timeout(3000)
            page.get_by_role("button", name="搜 索").click()
            page.wait_for_timeout(3000)

            # 点击"驳回"按钮
            reject_button = page.get_by_text("驳回", exact=True).first
            reject_button.click()
            page.wait_for_timeout(1000)

            # 填写驳回原因
            reason_input = page.get_by_role("textbox", name="* 审核意见")
            reason_input.click()
            reason_input.fill(reason)
            page.wait_for_timeout(500)

            # 确认弹窗
            confirm_button = page.get_by_role("button", name="确 认")
            confirm_button.click()
            page.wait_for_timeout(1000)

            # 关闭成功提示
            ok_button = page.get_by_role("button", name="知道了")
            if ok_button.is_visible():
                ok_button.click()

            print(f"[OK] 资质驳回成功: {company_name}")
            return True

        except Exception as e:
            print(f"[ERROR] 资质驳回失败: {type(e).__name__}: {e}")
            return False


# 全局实例（便于在测试中复用）
_smart_helper = None


def get_smart_helper(headless: bool = False) -> SmartOperationHelper:
    """获取全局智能运营辅助实例

    Args:
        headless: 是否无头模式

    Returns:
        SmartOperationHelper: 辅助类实例
    """
    global _smart_helper
    if _smart_helper is None:
        _smart_helper = SmartOperationHelper(headless=headless)
    return _smart_helper


def close_smart_helper():
    """关闭全局智能运营辅助实例"""
    global _smart_helper
    if _smart_helper:
        _smart_helper.stop()
        _smart_helper = None
