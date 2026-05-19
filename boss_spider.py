from DrissionPage import ChromiumPage
import pandas as pd
import time
import os

print("【系统启动】正在接管浏览器...")
try:
    page = ChromiumPage()
    page.get('https://www.zhipin.com/')
    
    print("\n==================================================")
    print("⚠️ 【人肉掩护】")
    print("1. 扫码登录。")
    print("2. 搜你要找的岗位（如：AI智能体），并筛选好薪资。")
    print("3. 确保第一页岗位列表已经刷出来。")
    print("==================================================")
    
    input("👉 准备就绪后，在这里按【回车键】开始增量收割...")

    job_data = []
    
    for current_page in range(1, 4): # 默认抓3页
        print(f"\n【正在扫荡第 {current_page} 页】...")
        for _ in range(5):
            page.scroll.down(500)
            time.sleep(1)
        page.scroll.to_bottom()
        time.sleep(2)
        
        cards = page.eles('.job-card-wrapper')
        if not cards: cards = page.eles('tag:li')
            
        for card in cards:
            try:
                name_ele = card.ele('.job-name', timeout=0)
                job_name = name_ele.text if name_ele else "未知岗位"
                if job_name == "未知岗位": continue
                
                comp_ele = card.ele('xpath:.//a[contains(@href, "/gongsi/")]', timeout=0)
                company = comp_ele.text if comp_ele else "未知公司"
                
                job_ele = card.ele('xpath:.//a[contains(@href, "/job_detail/")]', timeout=0)
                link = "无链接"
                if job_ele:
                    raw_link = job_ele.attr('href')
                    if raw_link and raw_link.startswith('/'):
                        link = f"https://www.zhipin.com{raw_link}"
                    else: link = raw_link
                
                job_data.append({
                    '岗位名称': job_name,
                    '公司名称': company,
                    '直达链接': link
                })
                print(f"已捕获：{job_name} | {company}")
            except Exception:
                pass
                
        try:
            next_btn = page.ele('.ui-icon-arrow-right', timeout=2)
            if next_btn:
                next_btn.click()
                time.sleep(4)
            else: break
        except Exception: break

    # ==========================================
    # 核心数据库升级：新岗位追加，历史分析绝不覆盖
    # ==========================================
    if job_data:
        new_df = pd.DataFrame(job_data)
        file_name = 'boss_ai_jobs_final.csv'
        
        if os.path.exists(file_name):
            old_df = pd.read_csv(file_name)
            # 拼接新老数据
            combined_df = pd.concat([old_df, new_df], ignore_index=True)
            # keep='first' 极为关键！如果公司+岗位重复，保留靠前的（即保留历史分析过的老数据）
            combined_df.drop_duplicates(subset=['公司名称', '岗位名称'], keep='first', inplace=True)
            combined_df.to_csv(file_name, index=False, encoding='utf-8-sig')
            print(f"\n🎉 囤货成功！总职位库现有 {len(combined_df)} 条数据（已自动剔除重复）。")
        else:
            new_df.drop_duplicates(subset=['公司名称', '岗位名称'], inplace=True)
            new_df.to_csv(file_name, index=False, encoding='utf-8-sig')
            print(f"\n🎉 首次建库成功！共 {len(new_df)} 条数据。")
    else:
        print("\n⚠️ 本次未提取到新数据。")

except Exception as e:
    print(f"\n❌ 程序出错：{e}")

print("\n==================================================")
input("🛑 运行结束！按【回车键】退出...")