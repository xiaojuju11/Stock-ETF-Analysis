"""Run against a local server with a published snapshot. Requires Chrome and playwright."""

import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

url = sys.argv[1] if len(sys.argv) > 1 else "https://127.0.0.1:8765"
username = sys.argv[2] if len(sys.argv) > 2 else "owner"
password = sys.argv[3] if len(sys.argv) > 3 else "smoke-test-123"
out = Path("output/playwright")
out.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, ignore_https_errors=True)
    p = ctx.new_page()
    errors = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    p.set_default_timeout(18000)

    def shot(name):
        p.wait_for_timeout(320)
        p.screenshot(path=out / (name + ".png"))
        assert p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), (
            name
        )
        print("OK", name, flush=True)

    def click(name):
        p.get_by_role("button", name=name, exact=True).first.click()

    def go(name):
        p.get_by_role("navigation").get_by_text(name, exact=True).click()
        expect(p.locator("h1")).to_have_text(name, timeout=12000)

    p.goto(url)
    # Handle initial admin setup or login screen when unauthenticated
    if p.locator("#authForm").is_visible():
        p.fill("#authUsername", username)
        p.fill("#authPassword", password)
        if p.locator("#authConfirm").is_visible():
            p.fill("#authConfirm", password)
        p.click("#authSubmit")
    p.wait_for_selector("#mainPlot .main-svg")
    shot("overview")
    p.locator("#season").scroll_into_view_if_needed()
    shot("context")
    p.locator("header").scroll_into_view_if_needed()
    click("新能源")
    expect(p.locator(".heading p")).to_contain_text("新能源", timeout=12000)
    click("近3月")
    p.wait_for_selector('[data-range="3M"].on')
    click("波动率")
    p.wait_for_selector('[data-metric="vol"].on')
    click("收益")
    click("ETF 均线")
    p.wait_for_selector('[data-action="toggle-ma"].on')
    click("月")
    click("切换自选 516160")
    p.wait_for_selector("button.saved")
    go("行情明细")
    p.select_option("#filter", "002594")
    expect(p.locator("tbody tr").first).to_contain_text("比亚迪")
    p.wait_for_selector('a[href*="code=002594"]')
    click("下一页")
    shot("records")
    click("详情 →")
    expect(p.locator("dialog")).to_contain_text("采集时间")
    shot("detail")
    click("关闭")
    for name in ["导出 CSV", "导出 Excel", "导出分析报告"]:
        with p.expect_download() as wait:
            p.get_by_text(name, exact=True).click()
        file = wait.value
        assert not file.failure(), file.failure()
        assert file.path().stat().st_size > 1500
    go("波动预测")
    p.select_option("#model", index=0)
    p.select_option("#symbol", "300750")
    p.wait_for_selector("#forecast .main-svg")
    p.wait_for_selector("#importance .main-svg")
    shot("models")
    go("组合回测")
    p.wait_for_selector("button.saved")
    expect(p.locator("#content")).to_contain_text("回测风险收益对照")
    p.fill("#threshold", "24")
    click("更新预警")
    shot("portfolio")
    go("数据中心")
    expect(p.locator("#content")).to_contain_text("数据库备份与恢复")
    expect(p.locator("#content")).to_contain_text("数据字典与指标口径")
    click("立即备份")
    p.wait_for_selector("[data-restore]")
    shot("jobs")
    # Open historical snapshot via data-run button (regression for empty start/end)
    p.locator("[data-run]").last.click()
    p.wait_for_selector("#mainPlot .main-svg")
    expect(p.locator("h1")).to_have_text("行业对比")
    go("行业对比")
    p.fill("#start", "2030-01-01")
    click("应用")
    click("重置筛选")
    p.wait_for_selector("#mainPlot .main-svg")
    p.set_viewport_size({"width": 390, "height": 844})
    shot("mobile")
    for name in ["行情明细", "波动预测", "组合回测", "数据中心"]:
        go(name)
        shot("mobile-" + p.url.split("#")[-1])
    assert not errors, errors
    browser.close()
