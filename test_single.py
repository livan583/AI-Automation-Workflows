import asyncio
import re
import json
from playwright.async_api import async_playwright
from openai import OpenAI

# ================= 配置你的 API =================
API_KEY = "sk-9ba23af325ac4a86bb6261a1d031c40d"  # 👉 请换成你的真实 DeepSeek Key
BASE_URL = "https://api.deepseek.com"    
client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
# ================================================

async def scrape_single_page(page, url):
    print(f"\n🚀 开始狙击单页面并复印全文: {url}")
    
    try:
        await page.goto(url, timeout=60000)
        
        page_title = await page.title()
        if "Access" in page_title and "denied" in page_title.lower():
            print("\n⚠️ 警报！被 Wayfair 保安发现了！")
            print("👉 请立刻在弹出的浏览器中手动长按验证码过关！")
            await page.wait_for_timeout(30000) 
            
        print("⏳ 正在缓慢滚动页面，等待评论和详情加载...")
        for _ in range(8):
            await page.mouse.wheel(0, 1000)
            await page.wait_for_timeout(1000)
            
        print("🖱️ 正在点开所有【规格】和【详情】折叠面板...")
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
        raw_text = await page.evaluate("document.body.innerText")
        clean_text = re.sub(r'\s+', ' ', raw_text)
        
        # 👇 核心修改：解除 8000 字封印！直接开放到 40000 字，把网页老底都抄走！
        final_text = clean_text[:40000] 
        
        print(f"✅ 网页复印成功！打包了 {len(final_text)} 个字符。")
        
        # 打印出来让你看一眼，确认是不是抓到了真东西
        print("\n🧐 【网页文本前 500 字预览】（看看是不是全是导航栏广告）：")
        print(final_text[:500] + " ...\n")
        
        return final_text

    except Exception as e:
        print(f"❌ 抓取出错: {url} -> {e}")
        return ""

async def main():
    test_url = "https://www.wayfair.com/furniture/pdp/mercer41-alexis-coffee-table-with-storage-w007366319.html"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()
        await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        text_content = await scrape_single_page(page, test_url)
        await browser.close()
        
    if not text_content:
        print("❌ 文本获取失败，无法进行 AI 分析。")
        return
        
    print("\n🤖 正在呼叫 DeepSeek 进行【中英双语定制化】提取... (这次字数很多，可能需要等几秒钟)")
    
    prompt = f"""
    你是一个资深家具选品专家。以下是我从 Wayfair 商品详情页直接复制的全部网页文本。
    里面混合了标题、价格、评分、尺寸、规格和评价。

    【全网页纯文本】：
    {text_content}

    请从这堆杂乱的文本中提取信息，严格遵守以下语言规范：
    1. 只能输出 JSON 格式（找不到的字段填 "/"）。
    2. 严格遵循各个字段标注的【保留英文】或【强制中文】或【仅数字】要求。

    {{
        "产品名称": "【保留英文】提取家具的完整英文名称",
        "售价": "【仅数字与符号】如 $236.99",
        "评价分": "【仅数字】如 4.5",
        "总评论数": "【仅数字】如 120",
        "安装方式": "【强制中文】判断是否需要组装，输出：需要组装 / 无需组装",
        "结构工艺": "【强制中文】寻找 Dovetail, Mortise 等词并翻译，如：燕尾榫, 榫卯, 销钉",
        "真实桌面材质": "【强制中文】寻找英文材质并准确翻译，如：人造木, 钢化玻璃, 大理石, 纯实木",
        "真实底座材质": "【强制中文】寻找底座材质并翻译，如：金属, 铁, 实木",
        "桌面形状": "【强制中文】寻找形状并翻译，如：长方形, 圆形, 椭圆形, 不规则",
        "底座形状": "【强制中文】寻找底座形状并翻译，如：四腿, 雪橇腿, 交叉腿, 单柱底座",
        "桌面厚度": "【数字+中文单位】寻找 Tabletop Thickness 或 Top Thickness，如：0.59英寸",
        "长宽高尺寸": "【保留英文】提取整体长宽高尺寸，如：48'' L x 24'' W x 18'' H",
        "产品重量": "【数字+中文单位】寻找 Overall Product Weight，如：50磅",
        "承重": "【数字+中文单位】寻找 Weight Capacity，如：300磅。警告：绝对不是产品自重",
        "风格": "【保留英文】从描述判断该产品风格并输出英文原词，如：Mid-Century Modern, Industrial, Farmhouse",
        "储存功能": "【强制中文】如：带抽屉, 双层搁板, 升降桌面, 无额外储物",
        "核心好评": "【强制中文】总结 3-5 条最大优点，必须用分号(;)隔开。如：外观时尚;安装简单;结实耐用",
        "核心痛点": "【强制中文】总结 3-5 条最大缺点，必须用分号(;)隔开。如：桌面易划伤;气味大;螺丝孔位不准"
    }}
    """
    
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个严格遵循中英文输出指令的家具数据提炼引擎。"},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.0
        )
        print("\n🎉 AI 洗出来的最终数据（请验货）：")
        print(json.dumps(json.loads(response.choices[0].message.content), indent=4, ensure_ascii=False))
    except Exception as e:
        print(f"AI 调用失败: {e}")

if __name__ == "__main__":
    asyncio.run(main())