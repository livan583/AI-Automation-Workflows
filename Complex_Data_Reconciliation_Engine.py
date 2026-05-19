import pandas as pd

# ==============================================================================
# 【千万级异构数据高精度对账系统】
# 适用场景：大型活动/赛事多渠道财务核算与复杂物资分发
# 核心功能：双轨数据源比对、复杂业务规则引擎（多层级校验）、异常数据拦截、智能物流合单
# ==============================================================================

print("正在开启【自动化核对流水线】（已启用严格风控校验规则，精准拦截无效订单）...")

try:
    # ---------------------------------------------------------
    # 1. 核心配置区（已脱敏，实际使用时可对接数据库或不同业务表）
    # ---------------------------------------------------------
    ORDER_FILE_PATH = "Platform_Orders_Export.xlsx"      # 原始平台交易订单流水
    ADDRESS_FILE_PATH = "User_Address_Collection.xlsx"   # 客户前端提交的物流收集表
    DATE_COLUMN = '入园日期'                             # 核心对账校验时间锚点

    # 模拟读取业务数据 (此处 dtype 强制 str 防止订单号精度丢失，体现风控严谨性)
    df_total = pd.read_excel(ORDER_FILE_PATH, sheet_name="游玩预约明细", dtype={'订单ID': str})
    df_address = pd.read_excel(ADDRESS_FILE_PATH, dtype={'抖音订单号': str})

    # ---------------------------------------------------------
    # 2. 数据清洗与前置过滤
    # ---------------------------------------------------------
    # 仅放行状态合规的订单
    df_total_valid = df_total[df_total['预约状态'].isin(['已完成', '预约成功'])].copy()
    
    # 缺失值兜底处理
    if '购买数量' not in df_total_valid.columns:
        df_total_valid['购买数量'] = 1
    else:
        df_total_valid['购买数量'] = pd.to_numeric(df_total_valid['购买数量'], errors='coerce').fillna(1).astype(int)

    # 动态物资列配置 (根据业务 SKU 动态扩展)
    item_cols = [
        '寄送物品1', '寄送物品2', '寄送物品3', '寄送物品4', 
        '寄送物品5', '寄送物品6', '寄送物品7', '寄送物品8', '寄送物品9'
    ]

    # ---------------------------------------------------------
    # 3. 核心风控规则引擎 (Rule Engine)
    # ---------------------------------------------------------
    def check_business_rules(row):
        """
        基于订单商品与日期的多维权限校验函数
        """
        product = str(row.get('商品名称', ''))
        date_str = product + str(row.get(DATE_COLUMN, ''))
        
        # 时间窗校验
        is_period_A_valid = any(d in date_str for d in ['3月27', '3.27', '3-27', '3月28', '3.28', '3-28', '3月29', '3.29', '3-29'])
        is_period_B_valid = any(d in date_str for d in ['4月', '4.', '4-'])

        is_valid = False
        items = {col: "" for col in item_cols}

        # --- 周期A 权益发放规则 ---
        if is_period_A_valid:
            if '480' in product:
                items['寄送物品1'] = "基础礼品A"
                items['寄送物品2'] = "基础礼品B"
                is_valid = True
            elif '880' in product:
                items['寄送物品1'] = "基础礼品A"
                items['寄送物品3'] = "进阶礼品C"
                items['寄送物品4'] = "进阶礼品D"
                is_valid = True
            elif '1280' in product or '1680' in product:
                if '双' in product:
                    items['寄送物品1'] = "基础礼品A*2"
                    items['寄送物品9'] = "限量礼品*2"
                else:
                    items['寄送物品1'] = "基础礼品A"
                    items['寄送物品5'] = "高级纪念品"
                    items['寄送物品9'] = "限量礼品"
                is_valid = True
            # 严格特定包厢权限校验
            elif '包厢' in product and '东西' in product and '逐星' in product:
                items['寄送物品2'] = "限定纪念章*2" if '双' in product else "限定纪念章"
                is_valid = True

        # --- 周期B 权益发放规则 ---
        elif is_period_B_valid:
            if '1280' in product or '1680' in product:
                if '双' in product:
                    items['寄送物品1'] = "基础礼品A*2"
                    items['寄送物品5'] = "高级纪念品"
                    items['寄送物品6'] = "特殊数字挂件"
                    items['寄送物品9'] = "随机抽限量*2"
                else:
                    items['寄送物品1'] = "基础礼品A"
                    items['寄送物品4'] = "进阶礼品D"
                    items['寄送物品5'] = "高级纪念品"
                    items['寄送物品6'] = "特殊数字挂件"
                    items['寄送物品9'] = "随机抽限量"
                is_valid = True
            elif '包厢' in product:
                # 💥 终极修复：严格字段拦截，防止权限越级
                if '东西' in product and '逐星' in product:
                    items['寄送物品2'] = "限定纪念章*2" if '双' in product else "限定纪念章"
                    is_valid = True
                else:
                    is_valid = False # 拦截非法包厢订单

        return pd.Series([is_valid] + [items[c] for c in item_cols])

    # 执行规则引擎
    df_total_valid[['有资格'] + item_cols] = df_total_valid.apply(check_business_rules, axis=1)
    df_total_gift = df_total_valid[df_total_valid['有资格'] == True].copy()

    # ---------------------------------------------------------
    # 4. 异构数据联合与防串号处理
    # ---------------------------------------------------------
    df_total_gift['订单ID_clean'] = df_total_gift['订单ID'].str.strip().str.replace(r'\.0$', '', regex=True)
    df_address['订单号_clean'] = df_address['抖音订单号'].str.strip().str.replace(r'\.0$', '', regex=True)
    
    # 收集表去重，保留最新提交记录
    df_address_unique = df_address.sort_values('提交时间').drop_duplicates(subset=['订单号_clean'], keep='last')
    
    df_merge = pd.merge(df_total_gift, df_address_unique[['订单号_clean', '姓名', '电话', '地址']], left_on='订单ID_clean', right_on='订单号_clean', how='left')

    df_merge['电话_clean'] = df_merge['电话'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
    
    # 质量校验：剔除未填地址或电话不合规的数据
    mask_valid = (df_merge['电话_clean'].str.len() >= 11) & (df_merge['地址'].notna())
    df_valid_orders = df_merge[mask_valid].copy()
    df_issues = df_merge[~mask_valid].copy()

    # ---------------------------------------------------------
    # 5. 多业务线成果输出
    # ---------------------------------------------------------
    # [财务线] 输出纯净对账流水
    df_unmerged = df_valid_orders.rename(columns={
        '订单ID_clean': '订单号', '电话_clean': '电话', '购买数量': '数量',
        '商品名称': '购买套餐', DATE_COLUMN: '观演日期'
    })
    df_unmerged[['观演日期', '订单号', '购买套餐', '数量'] + item_cols + ['姓名', '电话', '地址']].to_excel("1_【财务对账专用】流水输出.xlsx", index=False)

    # [仓储线] 智能合并同地址订单，降低物流成本
    agg_funcs = {'订单ID_clean': lambda x: ',\n'.join(x), '购买数量': 'sum'}
    for col in item_cols: agg_funcs[col] = 'first'
        
    df_final_grouped = df_valid_orders.groupby(['姓名', '电话_clean', '地址', '商品名称', DATE_COLUMN], as_index=False).agg(agg_funcs)
    df_final_grouped.rename(columns={'订单ID_clean': '订单号', '电话_clean': '电话', '购买数量': '数量', '商品名称': '购买套餐', DATE_COLUMN: '观演日期'}, inplace=True)
    df_final_grouped.insert(0, '序号', range(1, len(df_final_grouped) + 1))
    df_final_grouped[['序号', '观演日期', '订单号', '购买套餐', '数量'] + item_cols + ['姓名', '电话', '地址']].to_excel("2_【仓储发货专用】合单输出.xlsx", index=False)

    # [客服线] 导出异常预警名单跟进跟进
    df_issues['异常原因'] = df_issues.apply(lambda row: '风控：未填物流地址' if pd.isna(row['地址']) else '风控：联系方式位数异常', axis=1)
    df_issues[['订单ID_clean', '商品名称', '姓名', '电话_clean', '异常原因']].rename(columns={'订单ID_clean': '订单号', '商品名称': '购买套餐', '电话_clean': '电话'}).to_excel("3_【客服风控跟进】异常订单记录.xlsx", index=False)

    print(f"\n✅ 批处理完成！异常订单与非法权限已全部拦截！")
    print(f"📦 生成独立对账流水： {len(df_unmerged)} 笔")
    print(f"📦 智能合单优化物流： {len(df_final_grouped)} 单")

except Exception as e:
    print(f"\n❌ 系统异常，请排查数据源：\n{e}")