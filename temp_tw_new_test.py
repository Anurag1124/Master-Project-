import pandas as pd
import requests
from io import StringIO
from tester import CSV_URLS, detect_tw_new_columns, apply_tw_new_hierarchy_filters, build_tw_new_kpis, apply_tw_new_date_filter
url = CSV_URLS['two_wheeler_new']
resp = requests.get(url, timeout=20)
resp.raise_for_status()
df = pd.read_csv(StringIO(resp.text), low_memory=False)
df.columns = df.columns.str.strip()
detected = detect_tw_new_columns(df)
print('DETECTED', detected)
filters = {'date_from': '2026-05-01', 'date_to': '2026-05-31', 'rm': 'All', 'ah': 'All', 'asm': 'All', 'tl': 'All', 'executive': 'All', 'branch': 'All', 'state': 'All', 'professional_type': 'All'}
hier = apply_tw_new_hierarchy_filters(df, detected, filters)
kpis = build_tw_new_kpis(hier, detected, filters)
filt = apply_tw_new_date_filter(hier, detected, filters)
print('KPIS', kpis)
print('FILTERED ROWS', len(filt))
print('CREATED', detected['created_at'])
print('APPROVAL', detected['approval_date'])
print('DISBURSEMENT', detected['disbursement_date'])
print('SYNC', detected['sync_date'])
print('APPROVAL sample', hier[detected['approval_date']].dropna().astype(str).head(5).tolist())
print('DISBURSE sample', hier[detected['disbursement_date']].dropna().astype(str).head(5).tolist())
print('SYNC sample', hier[detected['sync_date']].dropna().astype(str).head(5).tolist())
