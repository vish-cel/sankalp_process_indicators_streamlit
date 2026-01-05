import streamlit as st
import pandas as pd
import numpy as np

# --- 1. Page Configuration ---
st.set_page_config(page_title="Sankalp Indicators Dashboard", layout="wide")

st.title("🏥 Sankalp Process Indicators Dashboard")
st.markdown("This dashboard tracks key performance indicators across postnatal and SNCU wards.")

# --- 2. Data Loading with Caching ---
@st.cache_data
def load_data():
    FILES = {
        'tool3': "sankalp_process_indicators_vs - Tool_3.csv",
        'tool4': "sankalp_process_indicators_vs - Tool_4.csv",
        'tool5': "sankalp_process_indicators_vs - Tool_5.csv"
    }
    try:
        t3 = pd.read_csv(FILES['tool3'])
        t4 = pd.read_csv(FILES['tool4'])
        t5 = pd.read_csv(FILES['tool5'])
        
        # Date Preprocessing
        t3['date'] = pd.to_datetime(t3['Reference period start date'], dayfirst=True, errors='coerce')
        t4['date'] = pd.to_datetime(t4['1.6 Date and time of Delivery?'], dayfirst=True, errors='coerce')
        t5['date'] = pd.to_datetime(t5['1.7 Date of Delivery'], dayfirst=True, errors='coerce')
        
        return {'t3': t3, 't4': t4, 't5': t5}
    except Exception as e:
        st.error(f"Error loading files: {e}. Ensure CSV files are in the same folder.")
        return None

# --- 3. Indicator Logic ---
def calculate_metrics(data, month, year):
    t3_m = data['t3'][(data['t3']['date'].dt.month == month) & (data['t3']['date'].dt.year == year)].copy()
    t4_m = data['t4'][(data['t4']['date'].dt.month == month) & (data['t4']['date'].dt.year == year)].copy()
    t5_m = data['t5'][(data['t5']['date'].dt.month == month) & (data['t5']['date'].dt.year == year)].copy()
    
    results = {}

    # Ind 1: Early BF (Non-SNCU)
    bf_col = '3.1 When did you first initiate breastfeeding your baby after the delivery?    '
    num1 = t5_m[bf_col].isin(['< 0.5 hrs', '0.5-1hrs']).sum()
    den1 = len(t5_m)
    results['Early BF (Non-SNCU)'] = (num1, den1)

    # Ind 2: Early BF (SNCU)
    feed_time_col = '5.1.a When was the baby started on oral/nasogastric (NG)/ orogastric (OG) feeding?'
    feed_time = pd.to_datetime(t4_m[feed_time_col], dayfirst=True, errors='coerce')
    diff_hrs = (feed_time - t4_m['date']).dt.total_seconds() / 3600.0
    results['Early BF (SNCU)'] = ((diff_hrs <= 1.0).sum(), len(t4_m))

    # Ind 3: Resuscitation
    c_num = t3_m['2.7 For number of newborns who did not cry breathing after birth and were initiated on positive pressure ventilation (PPV) with bag and mask?'].replace(9999, np.nan)
    c_den = t3_m['2.4.a  Number of newborns who did not cry immediately after birth '].replace(9999, np.nan)
    valid = c_num.notna() & c_den.notna()
    results['Resuscitation'] = (int(c_num[valid].sum()), int(c_den[valid].sum()))

    # Ind 4: Immediate KMC (SNCU)
    ga4 = pd.to_numeric(t4_m['1.8b Gestational Age  at birth (in completed weeks)  '], errors='coerce')
    bw4 = pd.to_numeric(t4_m['1.9 Birth weight of the baby  '], errors='coerce')
    is_eligible4 = (ga4 < 37) | (bw4 < 2500)
    kmc_col4 = '4.1 Was KMC initiated during NBSU/SNCU/NICU stay?'
    is_kmc4 = t4_m[kmc_col4].astype(str).str.contains('Yes', case=False, na=False)
    results['Immediate KMC (SNCU)'] = ((is_eligible4 & is_kmc4).sum(), is_eligible4.sum())

    # Ind 5: Immediate KMC (PNW)
    ga5 = pd.to_numeric(t5_m['1.11 Gestational Age (USG)'], errors='coerce')
    if '1.8.b Gestational Age (lmp)' in t5_m.columns:
        ga5 = ga5.fillna(pd.to_numeric(t5_m['1.8.b Gestational Age (lmp)'], errors='coerce'))
    bw5 = pd.to_numeric(t5_m['1.13 Birth weight of the baby(grams)'], errors='coerce')
    is_eligible5 = (ga5 < 37) | (bw5 < 2500)
    is_early5 = t5_m['4.2.a If yes, when did you first initiate Kangaroo Mother Care after the birth of your child?'] == '< 1 hour'
    results['Immediate KMC (PNW)'] = ((is_eligible5 & is_early5).sum(), is_eligible5.sum())

    return results

# --- 4. Sidebar / Controls ---
st.sidebar.header("Filters")
datasets = load_data()

if datasets:
    # Let user select months to compare
    months = {11: "November", 12: "December"}
    selected_month = st.sidebar.selectbox("Primary Month", options=[11, 12], format_func=lambda x: months[x])
    compare_month = 12 if selected_month == 11 else 11

    # Calculate results
    main_res = calculate_metrics(datasets, selected_month, 2025)
    comp_res = calculate_metrics(datasets, compare_month, 2025)

    # --- 5. UI Layout: Metrics Row ---
    st.subheader(f"Key Performance Metrics - {months[selected_month]} 2025")
    cols = st.columns(len(main_res))
    
    for i, (name, (n, d)) in enumerate(main_res.items()):
        pct = (n / d * 100) if d > 0 else 0
        prev_pct = (comp_res[name][0] / comp_res[name][1] * 100) if comp_res[name][1] > 0 else 0
        delta = pct - prev_pct
        cols[i].metric(label=name, value=f"{pct:.1f}%", delta=f"{delta:.1f}% vs {months[compare_month]}")

    # --- 6. UI Layout: Comparison Table ---
    st.divider()
    st.subheader("Comparative Data Table")
    
    table_data = []
    for name in main_res.keys():
        n1, d1 = main_res[name]
        n2, d2 = comp_res[name]
        p1 = f"{(n1/d1*100):.1f}% ({n1}/{d1})" if d1 > 0 else "0% (0/0)"
        p2 = f"{(n2/d2*100):.1f}% ({n2}/{d2})" if d2 > 0 else "0% (0/0)"
        table_data.append({
            "Indicator": name,
            f"{months[selected_month]} 2025": p1,
            f"{months[compare_month]} 2025": p2
        })
    
    st.table(pd.DataFrame(table_data))

    # Add a data preview option
    with st.expander("🔍 View Raw Tool Data"):
        tool_choice = st.selectbox("Select Tool", ["t3", "t4", "t5"])
        st.dataframe(datasets[tool_choice].head(20))

else:
    st.warning("Upload or place your CSV files in the directory to begin.")