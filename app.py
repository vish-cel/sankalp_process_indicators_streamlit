import streamlit as st
import pandas as pd
import numpy as np
import datetime

# --- Page Configuration ---
st.set_page_config(page_title="Sankalp Process Indicators", layout="wide")

st.title("🏥 Sankalp Process Indicators Dashboard")
st.markdown("This dashboard tracks maternal and neonatal health indicators across SNCU and Postnatal Wards.")

# --- Data Loading Logic ---
@st.cache_data
def load_data(tool3_file, tool4_file, tool5_file):
    try:
        t3 = pd.read_csv(tool3_file)
        t4 = pd.read_csv(tool4_file)
        t5 = pd.read_csv(tool5_file)
        
        # Parse Dates
        t3['date'] = pd.to_datetime(t3['Reference period start date'], dayfirst=True, errors='coerce')
        t4['date'] = pd.to_datetime(t4['1.6 Date and time of Delivery?'], dayfirst=True, errors='coerce')
        t5['date'] = pd.to_datetime(t5['1.7 Date of Delivery'], dayfirst=True, errors='coerce')
        
        return {'t3': t3, 't4': t4, 't5': t5}
    except Exception as e:
        st.error(f"Error loading files: {e}")
        return None

def calculate_monthly_indicators(data, month, year):
    results = {}
    
    t3_m = data['t3'][(data['t3']['date'].dt.month == month) & (data['t3']['date'].dt.year == year)].copy()
    t4_m = data['t4'][(data['t4']['date'].dt.month == month) & (data['t4']['date'].dt.year == year)].copy()
    t5_m = data['t5'][(data['t5']['date'].dt.month == month) & (data['t5']['date'].dt.year == year)].copy()
    
    # 1. Early BF Initiation (Non-SNCU)
    bf_col = '3.1 When did you first initiate breastfeeding your baby after the delivery?    '
    num1 = t5_m[bf_col].isin(['< 0.5 hrs', '0.5-1hrs']).sum()
    den1 = len(t5_m)
    results['Early BF (Non-SNCU)'] = (num1, den1)

    # 2. Early BF Initiation (SNCU)
    feed_time_col = '5.1.a When was the baby started on oral/nasogastric (NG)/ orogastric (OG) feeding?'
    feed_time = pd.to_datetime(t4_m[feed_time_col], dayfirst=True, errors='coerce')
    diff_hours = (feed_time - t4_m['date']).dt.total_seconds() / 3600.0
    num2 = (diff_hours <= 1.0).sum()
    den2 = len(t4_m)
    results['Early BF (SNCU)'] = (num2, den2)

    # 3. Resuscitation (Facility)
    col_num3 = '2.7 For number of newborns who did not cry breathing after birth and were initiated on positive pressure ventilation (PPV) with bag and mask?'
    col_den3 = '2.4.a  Number of newborns who did not cry immediately after birth '
    clean_num = t3_m[col_num3].replace(9999, np.nan)
    clean_den = t3_m[col_den3].replace(9999, np.nan)
    valid_mask = clean_num.notna() & clean_den.notna()
    results['Resuscitation'] = (int(clean_num[valid_mask].sum()), int(clean_den[valid_mask].sum()))

    # 4. Immediate KMC (SNCU)
    bw_col = '1.9 Birth weight of the baby  '
    ga_lmp = '1.8b Gestational Age  at birth (in completed weeks)  '
    ga_usg = '1.8.c.ii Gestational Age (USG)'
    ga_clin = '1.8.d.i Clinically estimated Gestational Age at birth (in completed weeks)'
    kmc_yn_col = '4.1 Was KMC initiated during NBSU/SNCU/NICU stay?'
    kmc_time_col = '4.2 When was KMC first initiated after the birth of the baby?    '
    
    bw = pd.to_numeric(t4_m[bw_col], errors='coerce')
    final_ga = pd.to_numeric(t4_m[ga_lmp], errors='coerce').fillna(pd.to_numeric(t4_m[ga_clin], errors='coerce')).fillna(pd.to_numeric(t4_m[ga_usg], errors='coerce'))
    is_eligible = (final_ga < 37) | (bw < 2500)
    
    kmc_yes = t4_m[kmc_yn_col].astype(str).str.strip().str.lower() == 'yes'
    t_birth = pd.to_datetime(t4_m['1.6 Date and time of Delivery?'], dayfirst=True, errors='coerce')
    t_kmc = pd.to_datetime(t4_m[kmc_time_col], dayfirst=True, errors='coerce')
    time_diff_hours = (t_kmc - t_birth).dt.total_seconds() / 3600.0
    
    num4 = (is_eligible & kmc_yes & (time_diff_hours < 2.0) & (time_diff_hours >= 0)).sum()
    results['Immediate KMC (SNCU)'] = (num4, is_eligible.sum())

    # 5. Immediate KMC (Postnatal Ward)
    bw_col5 = '1.13 Birth weight of the baby(grams)'
    ga_lmp5 = '1.8.b Gestational Age (lmp)'
    kmc_cat_col = '4.2.a If yes, when did you first initiate Kangaroo Mother Care after the birth of your child?'
    
    bw5 = pd.to_numeric(t5_m[bw_col5], errors='coerce')
    ga5 = pd.to_numeric(t5_m[ga_lmp5], errors='coerce')
    is_eligible5 = (ga5 < 37) | (bw5 < 2500)
    is_early_kmc = t5_m[kmc_cat_col].isin(['< 1 hour', '1-2 hours'])
    results['Immediate KMC (PNW)'] = ( (is_eligible5 & is_early_kmc).sum(), is_eligible5.sum())

    return results

# --- Sidebar: Configuration ---
st.sidebar.header("📁 Data Upload")
t3_file = st.sidebar.file_uploader("Upload Tool 3 (Facility)", type="csv")
t4_file = st.sidebar.file_uploader("Upload Tool 4 (SNCU)", type="csv")
t5_file = st.sidebar.file_uploader("Upload Tool 5 (PNW)", type="csv")

st.sidebar.header("📅 Select Period")
selected_month = st.sidebar.selectbox("Month", range(1, 13), index=10) # Default Nov
selected_year = st.sidebar.selectbox("Year", [2024, 2025, 2026], index=1)

# --- Main Dashboard ---
if t3_file and t4_file and t5_file:
    data = load_data(t3_file, t4_file, t5_file)
    
    if data:
        results = calculate_monthly_indicators(data, selected_month, selected_year)
        
        # Display Metrics in Columns
        st.subheader(f"Performance Summary: {datetime.date(selected_year, selected_month, 1).strftime('%B %Y')}")
        cols = st.columns(len(results))
        
        summary_data = []
        for i, (label, (num, den)) in enumerate(results.items()):
            pct = (num / den * 100) if den > 0 else 0
            cols[i].metric(label, f"{pct:.1f}%", f"{num}/{den}")
            summary_data.append({"Indicator": label, "Numerator": num, "Denominator": den, "Percentage": f"{pct:.1f}%"})
        
        st.divider()
        
        # Detailed Table
        st.subheader("Detailed Indicators Table")
        st.table(pd.DataFrame(summary_data))
        
else:
    st.info("Please upload all three CSV files in the sidebar to generate the report.")
    st.image("https://via.placeholder.com/800x400.png?text=Waiting+for+Data+Upload", use_container_width=True)