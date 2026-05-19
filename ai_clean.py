import pandas as pd
import json
import time
from openai import OpenAI

# ================= 配置你的 API =================
API_KEY = " YOUR_API_KEY_HERE"  # 👉 请务必替换为你的真实 Key
BASE_URL = "https://api.deepseek.com"    

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
# ================================================

def analyze_with_ai(text_content, retries=3):
    """带精准中英翻译控制的 AI 提取引擎"""
    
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
        "桌面厚度": "【数字+中文单位】寻找 Tabletop Thickness，如：0.59英寸",
        "长宽高尺寸": "【保留英文】提取整体长宽高尺寸，如：48'' L x 24'' W x 18'' H",
        "产品重量": "【数字+中文单位】寻找 Overall Product Weight，如：50磅",
        "承重": "【数字+中文单位】寻找 Weight Capacity，如：300磅。警告：绝对不是产品自重",
        "风格": "【保留英文】从描述判断该产品风格并输出英文原词，如：Mid-Century Modern, Industrial, Farmhouse",
        "储存功能": "【强制中文】如：带抽屉, 双层搁板, 升降桌面, 无额外储物",
        "核心好评": "【强制中文】请严格只从真实的买家评价(Customer Reviews)中提取 3-5 条最大的优点，绝对不要从商家的宣传语(About this item / Features)中摘抄！用分号(;)隔开。",
        "核心痛点": "【强制中文】请严格只从真实买家的 1星或2星评价中总结 3-5 条最大的缺点(如摇晃、掉漆、难安装等)。用分号(;)隔开。"
    }}
    """

    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",  
                messages=[
                    {"role": "system", "content": "你是一个严格遵循中英文输出指令的家具数据提炼引擎。"},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.0 # 绝对零度，确保严格听从指令
            )
            
            result_str = response.choices[0].message.content
            return json.loads(result_str)
            
        except Exception as e:
            print(f"  ⚠️ AI 响应稍慢 (第 {attempt + 1} 次重试): {e}")
            time.sleep(3)
    return None

def main():
    print("📂 正在读取网页复印成果...")
    try:
        df = pd.read_excel("wayfair_batch_results.xlsx")
    except:
        print("找不到文件，请确认先运行了爬虫！")
        return
    
    final_columns = [
        "源链接", "产品名称", "售价", "评价分", "总评论数", 
        "安装方式", "结构工艺", "真实桌面材质", "真实底座材质", 
        "桌面形状", "底座形状", "长宽高尺寸", "桌面厚度", "产品重量", "承重",
        "风格", "储存功能", "核心好评", "核心痛点"
    ]
    
    df_final = pd.DataFrame(columns=final_columns)

    total = len(df)
    print(f"🚀 开始让 AI 进行【中英双语定制化】提炼，共 {total} 条数据...\n")

    for index, row in df.iterrows():
        url = row.get('源链接', '/')
        print(f"--- 🧠 正在分析 ({index + 1}/{total})... ---")
        
        text_content = str(row.get('全网页纯文本', '/'))
        if len(text_content) < 100:
            print("  ⏩ 文本太短，疑似被拦截，跳过")
            continue
            
        ai_result = analyze_with_ai(text_content)
        
        if ai_result:
            new_row = {"源链接": url}
            for col in final_columns:
                if col != "源链接":
                    new_row[col] = ai_result.get(col, '/')
            
            df_final.loc[index] = new_row
            print(f"  ✅ 提取成功: 名称[{str(new_row['产品名称'])[:15]}...] | 材质[{new_row['真实桌面材质']}] | 尺寸[{new_row['长宽高尺寸']}]")
        
        time.sleep(1) 

    print("\n💾 正在保存最终净化版 Excel...")
    df_final.to_excel("Wayfair竞品分析_全自动超神版(中英对照).xlsx", index=False)
    print("🎉 大功告成！打开【Wayfair竞品分析_全自动超神版(中英对照).xlsx】见证奇迹吧！")

if __name__ == "__main__":
    main()