import asyncio
import re
import random
import time
import pandas as pd
from playwright.async_api import async_playwright

async def scrape_single_page(page, url):
    print(f"\n🚀 正在复印网页: {url}")
    
    # 我们现在只需要这两个字段！剩下的全交给 AI
    data = {"源链接": url, "全网页纯文本": "/"}
    
    try:
        await page.goto(url, timeout=60000)
        
        # 保安检测
        page_title = await page.title()
        if "Access" in page_title and "denied" in page_title.lower():
            print("\n⚠️ 警报！被 Wayfair 保安发现了！")
            print("👉 请立刻在弹出的浏览器中手动长按验证码过关！")
            await page.wait_for_timeout(30000) 
            
        print("⏳ 正在缓慢滚动页面，等待评论和详情加载...")
        # 疯狂滚动，逼出评论区
        for _ in range(8):
            await page.mouse.wheel(0, 1000)
            await page.wait_for_timeout(1000)
            
        print("🖱️ 正在点开所有【规格】和【详情】折叠面板...")
        # 暴力展开所有折叠面板
        try:
            await page.evaluate("""
                const buttons = Array.from(document.querySelectorAll('button, a, div[role="button"]'));
                buttons.forEach(btn => {
                    const text = btn.innerText.toLowerCase();
                    if (text.includes('see more') || text.includes('specifications') || text.includes('dimensions') || text.includes('weights')) {
                        btn.click();
                    }
                });
            """)
            await page.wait_for_timeout(2000)
        except:
            pass

        print("📦 正在打包全网页纯文本...")
        # 核心：直接剥离所有的 HTML 标签，只拿纯文字
        raw_text = await page.evaluate("document.body.innerText")
        clean_text = re.sub(r'\s+', ' ', raw_text) # 压缩多余空格
        
        # 👇 核心升级：同步了 test_single 的 4 万字超大容量！绝不漏掉承重和厚度！
        data["全网页纯文本"] = clean_text[:40000]
        
        print(f"✅ 网页复印成功！打包了 {len(data['全网页纯文本'])} 个字符。")
        return data

    except Exception as e:
        print(f"❌ 抓取出错: {url} -> {e}")
        return data

async def main():
    try:
        print("📂 正在打开 Excel 表格...")
        all_sheets = pd.read_excel("links.xlsx", sheet_name=None)
        
        urls = []
        for sheet_name, df in all_sheets.items():
            all_cells = df.values.flatten()
            for cell in all_cells:
                cell_str = str(cell).strip()
                if "wayfair.com" in cell_str.lower() and "/pdp/" in cell_str.lower():
                    if cell_str not in urls:
                        urls.append(cell_str)
        
        if len(urls) == 0:
            print("❌ 未扫描到有效链接！请确保你的表格叫 links.xlsx")
            return
            
    except Exception as e:
        print(f"❌ 读取表格失败！报错: {e}")
        return

    print(f"\n📊 准备全量挂机复印 {len(urls)} 个商品网页...")
    all_results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()
        await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        total_links = len(urls)
        for index, current_url in enumerate(urls, 1):
            print(f"\n--- 进度: {index} / {total_links} ---")
            result_data = await scrape_single_page(page, current_url)
            all_results.append(result_data)
            
            # 随机休息 3 到 7 秒，防止被 Wayfair 拉黑
            sleep_time = random.randint(3000, 7000)
            await page.wait_for_timeout(sleep_time)

        await browser.close()

    if all_results:
        print("\n💾 正在生成中间件表格...")
        df_output = pd.DataFrame(all_results)
        
        default_filename = "wayfair_batch_results.xlsx"
        try:
            df_output.to_excel(default_filename, index=False)
            print(f"🎉 批量复印任务结束！已生成【{default_filename}】")
        except PermissionError:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            backup_filename = f"wayfair_batch_results_{timestamp}.xlsx"
            df_output.to_excel(backup_filename, index=False)
            print(f"\n⚠️ 警告：检测到文件被占用，已安全备份至【{backup_filename}】！数据无损失！")

if __name__ == "__main__":
    asyncio.run(main())