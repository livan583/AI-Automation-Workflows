import pandas as pd
from DrissionPage import ChromiumPage
import time
import os
import json
from openai import OpenAI

# ==========================================
# 1. 配置 API
# ==========================================
client = OpenAI(
    api_key="sk-9ba23af325ac4a86bb6261a1d031c40d", 
    base_url="https://api.deepseek.com"
)

# ==========================================
# 2. 地狱级防误伤 Prompt + 话术自动生成器
# ==========================================
RESUME_PROMPT = """
你是一个极其严苛、毒舌的高级技术猎头。你的候选人是一个“极度懂业务的自动化操盘手与数据风控专家”，而非传统科班程序员，更不是画原型的产品经理。宁可错杀一千，绝不放过一个垃圾岗位！

【候选人真实的硬核画像】：
1. 业务基底：投资学专业出身，懂实体供应链与风控，对商业数据异动极其敏感，精通财务对账与利润核算逻辑。
2. 技术边界：精通 Python 自动化脚本，写过跨境电商数据爬虫，能用大模型清洗万行级异构票务流水。懂 LangChain/FAISS 本地知识库搭建和 Coze/Dify 业务工作流编排。
3. 绝对短板：不懂传统后端架构、不懂画UI原型图、不懂做短视频/销售。

【绝对雷区（一票否决，直接判“放弃”，给0分）】：
只要详情中出现以下任何一种倾向，立刻拒绝：
1. 传统纯后端开发/数据工程：要求 Java, Go, C++, SpringBoot, ETL, 数据仓库, Kettle, 复杂SQL调优。
2. 传统纯产品经理(PM)：要求使用 Axure, Figma, 墨刀 等原型设计工具，要求画高保真原型。
3. 传统BI报表开发：要求 FineBI, Tableau 等。
4. 纯底层硬核算法：要求 PyTorch、TensorFlow、Keras、底层模型微调/训练。
5. 销售/多媒体/客服：催收、线索开发、生图生视频、影视编导、短视频、抖音、小红书、代购业务、纯数据标注客服。

【输出格式要求】：
必须严格输出纯 JSON 对象。如果是"投递"，请根据岗位痛点，从他的Python/RAG/对账能力中挑出最匹配的2-3项，在 greeting 中生成一段150字以内的专业、直接的打招呼语。格式严格如下：
{
  "decision": "投递", 
  "score": 95,
  "reason": "一句话核心评价",
  "greeting": "您好！仔细研读了贵司需求...我精通Python爬虫...独立跑通了本地RAG检索系统...期待与您沟通！"
}
如果决策是"放弃"，greeting 字段直接留空 ""。
"""

print("【系统启动】全链路 AI 增量自动化分析仪（话术直出版）...")

file_path = 'boss_ai_jobs_final.csv'
if not os.path.exists(file_path):
    print(f"❌ 找不到 {file_path}！")
    exit()

df = pd.read_csv(file_path)

# 动态补齐列
for col in ['岗位详情原文', 'AI决策', '匹配分', '诊断理由', '快捷打招呼语']:
    if col not in df.columns: df[col] = ""

# 内存粗筛
black_words = ['销售', '售前', '售后', '标注', '免费送', '合伙人', '推广', '全栈', '算法']
df['粗筛得分'] = df['岗位名称'].apply(lambda t: 0 if any(bw in str(t).upper() for bw in black_words) else 50)

# 智能跳过已分析岗位
target_jobs = df[(df['粗筛得分'] >= 50) & (df['AI决策'].isna() | (df['AI决策'] == '') | (df['AI决策'] == '解析失败'))].copy()

if target_jobs.empty:
    print("\n🎉 报告老张：没有发现新增岗位，所有数据均已分析完毕！")
else:
    print(f"\n💡 发现总库中新增了 {len(target_jobs)} 个未分析岗位，开始针对性狙击...")
    page = ChromiumPage()
    page.get('https://www.zhipin.com/')
    print("\n==================================================")
    input("⚠️ 扫码登录 BOSS，看到头像后按【回车键】开始自动化分析...")

    for index, row in target_jobs.iterrows():
        link = row.get('直达链接')
        job_name = row.get('岗位名称', '未知')
        company = row.get('公司名称', '未知')
        
        if pd.isna(link) or "http" not in str(link): continue
            
        print(f"\n👉 正在分析：[{company}] - {job_name}...")
        try:
            tab = page.new_tab(link)
            time.sleep(3) 
            detail_ele = tab.ele('.job-sec-text', timeout=3)
            detail_text = detail_ele.text if detail_ele else ""
            tab.close()
            time.sleep(1)
            
            if not detail_text: continue
                
            df.at[index, '岗位详情原文'] = detail_text
            
            messages = [
                {"role": "system", "content": RESUME_PROMPT},
                {"role": "user", "content": f"岗位名称：{job_name}\n岗位详情：{detail_text}"}
            ]
            
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=messages,
                response_format={"type": "json_object"}, 
                temperature=0.2 
            )
            
            raw_content = response.choices[0].message.content
            result_dict = {}
            
            try:
                start_idx = raw_content.find('{')
                end_idx = raw_content.rfind('}')
                if start_idx != -1 and end_idx != -1:
                    raw_dict = json.loads(raw_content[start_idx:end_idx+1])
                    result_dict = {str(k).lower(): v for k, v in raw_dict.items()}
            except Exception: pass

            decision_val = str(result_dict.get('decision', '解析失败'))
            score_val = str(result_dict.get('score', '0'))
            reason_val = str(result_dict.get('reason', '格式错误'))
            greeting_val = str(result_dict.get('greeting', ''))

            df.at[index, 'AI决策'] = decision_val
            df.at[index, '匹配分'] = score_val
            df.at[index, '诊断理由'] = reason_val
            df.at[index, '快捷打招呼语'] = greeting_val
            
            print(f"   🤖 判决：[{decision_val}] 分数:{score_val}")
            
        except Exception as e:
            print(f"   ❌ 失败：{e}")
            try: tab.close()
            except: pass

    df.to_csv(file_path, index=False, encoding='utf-8-sig')

# ==========================================
# 3. 导出包含“快捷打招呼语”的完美排版 Excel
# ==========================================
report_df = df[df['粗筛得分'] >= 50].copy()
report_df['排序列'] = pd.to_numeric(report_df['匹配分'], errors='coerce').fillna(0)
report_df = report_df.sort_values(by='排序列', ascending=False)
report_df.drop(columns=['排序列'], inplace=True)

output_name = 'AI_Jobs_Final_Report.xlsx'
print(f"📝 正在更新终极报表 Excel：{output_name}...")

writer = pd.ExcelWriter(output_name, engine='xlsxwriter')
report_df.to_excel(writer, index=False, sheet_name='AI投递决策')

workbook = writer.book
worksheet = writer.sheets['AI投递决策']
wrap_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})
normal_format = workbook.add_format({'valign': 'top'})

worksheet.set_column('A:A', 25, normal_format) # 岗位名称
worksheet.set_column('B:B', 20, normal_format) # 公司名称
worksheet.set_column('C:C', 15, normal_format) # 直达链接
worksheet.set_column('D:D', 10, normal_format) # 粗筛得分
worksheet.set_column('E:E', 50, wrap_format)   # 岗位详情
worksheet.set_column('F:F', 10, normal_format) # AI决策
worksheet.set_column('G:G', 10, normal_format) # 匹配分
worksheet.set_column('H:H', 30, wrap_format)   # 诊断理由
worksheet.set_column('I:I', 60, wrap_format)   # 【新增列】快捷打招呼语（自动换行）

writer.close()
print(f"🎉 终极流水线全面竣工！请直接打开 {output_name} 爽一把！")