import streamlit as st
import pandas as pd
import sqlite3
import qrcode
import plotly.express as px
from io import BytesIO
from datetime import datetime

# --- 1. 頁面配置與美化 CSS ---
st.set_page_config(page_title="質感記帳本 V7", page_icon="💎", layout="wide")

# 注入自定義 CSS
st.markdown("""
    <style>
    .main { background-color: #f8f9fa; }
    /* 指標卡片 */
    .stMetric { background-color: white; padding: 20px; border-radius: 15px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
    /* 警告樣式優化 */
    .stAlert { border-radius: 15px; border: 2px solid #ff4b4b; }
    /* 按鈕樣式 */
    div.stButton > button:first-child { border-radius: 10px; background-color: #2ecc71; color: white; width: 100%; height: 3.5em; font-weight: bold; }
    .delete-btn button { background-color: #ff4b4b !important; color: white !important; }
    </style>
    """, unsafe_allow_html=True)

# --- 2. 資料庫初始化 ---
conn = sqlite3.connect('vivid_accounting.db', check_same_thread=False)
c = conn.cursor()
c.execute('CREATE TABLE IF NOT EXISTS records (amount REAL, category TEXT, date DATE, note TEXT)')
conn.commit()

# --- 3. 側邊欄 ---
st.sidebar.markdown("# 💎 智慧帳本")
st.sidebar.divider()
menu = ["➕ 快速記帳", "📊 數據分析與管理", "🧾 發票載具"]
choice = st.sidebar.radio("導覽菜單", menu)

# --- 4. 功能區：快速記帳 (強化警告功能) ---
if choice == "➕ 快速記帳":
    st.title("💸 新增消費項目")
   
    # 在最上方設定警戒水位
    st.markdown("### 📢 預算控管設定")
    limit = st.number_input("設定「單筆超支」警示金額 (NTD)", value=1000.0, step=100.0)
   
    st.divider()

    col_input, col_status = st.columns([2, 1])
   
    with col_input:
        with st.form("add_form", clear_on_submit=True):
            st.markdown("### 🖋️ 填寫明細")
            amount = st.number_input("金額 (NTD)", min_value=0.0, step=10.0)
            category = st.selectbox("分類", ["🍔 食", "👗 衣", "🏠 住", "🚗 行", "🎮 樂", "📦 其他"])
            date = st.date_input("消費日期", datetime.now())
            note = st.text_input("備註", placeholder="買了什麼呢？")
           
            # 儲存按鈕
            submitted = st.form_submit_button("💰 確認儲存帳目")
           
            if submitted:
                if amount > 0:
                    c.execute('INSERT INTO records VALUES (?,?,?,?)', (amount, category, date, note))
                    conn.commit()
                   
                    if amount >= limit:
                        st.warning(f"🚨 已紀錄，但這筆消費 (${amount}) 已經超過預算門檻 (${limit})！")
                        st.snow() # 除了撒花，超支時改用下雪效果增加警示感
                    else:
                        st.balloons()
                        st.success(f"✅ 成功存檔：{category} ${amount}")
                else:
                    st.error("⚠️ 請輸入正確的金額。")

    with col_status:
        # 即時動態警告 (不用按儲存就會顯示)
        st.markdown("### ⚠️ 即時監測")
        if amount >= limit:
            st.error(f"☢️ **超標預警**：目前輸入的金額 ${amount} 已經超過您的單筆上限！")
        elif amount > 0:
            st.success(f"👍 金額 ${amount} 在預算範圍內，請放心儲存。")
        else:
            st.info("請在左側輸入金額。")

# --- 5. 功能區：數據分析與管理 (與之前相同) ---
elif choice == "📊 數據分析與管理":
    st.title("📈 消費視覺化管理")
    df = pd.read_sql_query('SELECT rowid as ID, * FROM records', conn)
   
    if not df.empty:
        m1, m2, m3 = st.columns(3)
        m1.metric("本期累計", f"${df['amount'].sum():,.0f}")
        m2.metric("最高單筆", f"${df['amount'].max():,.0f}")
        m3.metric("紀錄筆數", f"{len(df)} 筆")
       
        tab1, tab2 = st.tabs(["📊 佔比分析", "⚙️ 資料編輯與刪除"])
        with tab1:
            chart_df = df.groupby('category')['amount'].sum().reset_index()
            fig = px.pie(chart_df, values='amount', names='category', hole=0.5, color_discrete_sequence=px.colors.qualitative.Pastel)
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df.drop(columns=['ID']), use_container_width=True)
        with tab2:
            df['label'] = df['ID'].astype(str) + " | " + df['category'] + " | $" + df['amount'].astype(str)
            selected_label = st.selectbox("選擇要操作的紀錄", df['label'].tolist())
            selected_id = int(selected_label.split(" | ")[0])
            row = df[df['ID'] == selected_id].iloc[0]
            with st.expander("操作面板"):
                e_col, d_col = st.columns([2, 1])
                with e_col:
                    new_amt = st.number_input("修改金額", value=row['amount'])
                    if st.button("💾 更新"):
                        c.execute('UPDATE records SET amount=? WHERE rowid=?', (new_amt, selected_id))
                        conn.commit()
                        st.success("已更新"); st.rerun()
                with d_col:
                    st.markdown('<div class="delete-btn">', unsafe_allow_html=True)
                    if st.button("🗑️ 刪除"):
                        c.execute('DELETE FROM records WHERE rowid=?', (selected_id,))
                        conn.commit()
                        st.warning("已刪除"); st.rerun()
                    st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.info("尚無紀錄。")

# --- 6. 功能區：發票載具 ---
elif choice == "🧾 發票載具":
    st.title("📲 快速載具")
    if 'carrier_id' not in st.session_state: st.session_state['carrier_id'] = ""
    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        cid = st.text_input("載具編號", value=st.session_state['carrier_id'], placeholder="/ABC1234")
        if st.button("確認存儲"): st.session_state['carrier_id'] = cid; st.rerun()
        if st.session_state['carrier_id']:
            qr = qrcode.make(st.session_state['carrier_id'])
            buf = BytesIO(); qr.save(buf, format="PNG")
            st.image(buf.getvalue(), caption="結帳請出示", use_container_width=True)

