from flask import Flask, render_template, send_file, request, session, redirect, url_for, jsonify
import pandas as pd
import plotly.express as px
import plotly
import json
from io import BytesIO, StringIO
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import secrets
import os
import logging
import traceback
import sys
import requests
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')

# ══════════════════════════════════════════════════════════════════════
#  LOGGING SETUP
# ══════════════════════════════════════════════════════════════════════

logging.basicConfig(
    level=logging.DEBUG,
    format='[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger('IntelligenceDashboard')
app.logger.setLevel(logging.DEBUG)
for handler in logging.getLogger().handlers:
    app.logger.addHandler(handler)

# ══════════════════════════════════════════════════════════════════════
#  CONFIGURATION
# ══════════════════════════════════════════════════════════════════════

EMPLOYEE_CSV_URL = "https://metabase.srfc.tech/public/question/2b150ac5-2fd0-45b6-8651-8b1d6c77bf06.csv"

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

SMTP_SERVER     = os.environ.get('SMTP_SERVER',     'mail.multifysolutions.com')
SMTP_PORT       = int(os.environ.get('SMTP_PORT',   587))
SENDER_EMAIL    = os.environ.get('SENDER_EMAIL',    'noreply@multifysolutions.com')
SENDER_PASSWORD = os.environ.get('SENDER_PASSWORD', '4_hCa18n1')

OTP_VALIDITY_MINUTES = 5
MAX_OTP_ATTEMPTS     = 3

employee_db = pd.DataFrame()
otp_store   = {}

# ══════════════════════════════════════════════════════════════════════
#  CSV URLS
# ══════════════════════════════════════════════════════════════════════

CSV_URLS = {
    'collection_writeoff':      "https://metabase.srfc.tech/public/question/b586e04c-2eb4-4460-b199-b34d6ab60951.csv",
    'collection_bucket_0':      "https://metabase.srfc.tech/public/question/3883846a-875d-4a6f-b8b1-fcd9ceb1a291.csv",
    'collection_bucket_0_30':   "https://metabase.srfc.tech/public/question/914c5972-27e3-464c-bc7c-7b74a1ac317a.csv",
    'collection_bucket_30_60':  "https://metabase.srfc.tech/public/question/70e6ae71-3ee7-4daa-a63f-d826f765f8b4.csv",
    'collection_bucket_60_90':  "https://metabase.srfc.tech/public/question/fbde3f81-5649-4c5c-942a-f98166863270.csv",
    'collection_bucket_90_365': "https://metabase.srfc.tech/public/question/d7496e92-2968-45ab-8d1d-273f7bc44cca.csv",
    'collection_bucket_all':    "https://metabase.srfc.tech/public/question/9fb9ecf9-4ea0-4579-8c47-468448ec65dc.csv",
    'collection_visit':         "https://metabase.srfc.tech/public/question/5cd67fcd-7867-4e93-8139-695e27439b37.csv",
    'ah_report':                "https://metabase.srfc.tech/public/question/213e9539-5b0f-4bd1-aba3-31aaa97f0540.csv",
    'acm_data':                 "https://metabase.srfc.tech/public/question/ad445ba7-2eae-4148-8228-b40177d0a1d3.csv",
    'two_wheeler_stock':        "https://metabase.srfc.tech/public/question/cd2da2a6-3a86-4fb6-99c0-2cb9cd27f291.csv",
    'two_wheeler_customer':     "https://metabase.srfc.tech/public/question/a436c4c9-81af-4e57-bd00-91bf44e2bde9.csv",
    'two_wheeler_professional': "https://metabase.srfc.tech/public/question/fe4e0771-0a34-4349-bf73-47b3ffbccc14.csv",
    'msme_performance':         "https://metabase.srfc.tech/public/question/sample-msme.csv",
    'msme_loans':               "https://metabase.srfc.tech/public/question/sample-loans.csv",
    
    # ── API LOGS — replace with your actual Metabase CSV URL ──────────
    'api_logs':                 "https://metabase.srfc.tech/public/question/54bc1f2c-8cb0-4611-b127-274ffa6d571a.csv",
    
}

# ══════════════════════════════════════════════════════════════════════
#  DEPARTMENT REPORTS MAP
# ══════════════════════════════════════════════════════════════════════

DEPARTMENT_REPORTS = {
    'collection': {
        'writeoff':      {'name': '💰 Writeoff Intelligence', 'key': 'collection_writeoff',      'url': '/collection/writeoff'},
        'bucket_0':      {'name': '✅ 0 Bucket',              'key': 'collection_bucket_0',       'url': '/collection/bucket/0'},
        'bucket_0_30':   {'name': '📅 0–30 Days',             'key': 'collection_bucket_0_30',    'url': '/collection/bucket/0-30'},
        'bucket_30_60':  {'name': '⚠️ 30–60 Days',            'key': 'collection_bucket_30_60',   'url': '/collection/bucket/30-60'},
        'bucket_60_90':  {'name': '🔔 60–90 Days',            'key': 'collection_bucket_60_90',   'url': '/collection/bucket/60-90'},
        'bucket_90_365': {'name': '🚨 90–365 Days',           'key': 'collection_bucket_90_365',  'url': '/collection/bucket/90-365'},
        'bucket_all':    {'name': '📊 All Buckets',           'key': 'collection_bucket_all',     'url': '/collection/bucket/all'},
        'visit':         {'name': '👥 Visit Reports',         'key': 'collection_visit',          'url': '/collection/visit-report'},
        'ah_report':     {'name': '📋 Overall A.H. Report',   'key': 'ah_report',                 'url': '/collection/ah-report'},
    },
    'two_wheeler': {
        'dashboard':    {'name': '🏍️ Main Dashboard',   'key': 'two_wheeler_stock',        'url': '/two-wheeler/dashboard'},
        'stock':        {'name': '📦 Stock Register',    'key': 'two_wheeler_stock',        'url': '/two-wheeler/stock'},
        'customers':    {'name': '👥 Customer Records',  'key': 'two_wheeler_customer',     'url': '/two-wheeler/customers'},
        'professional': {'name': '📊 Product Analytics', 'key': 'two_wheeler_professional', 'url': '/two-wheeler/professional'},
    },
    'msme': {
        'performance': {'name': '📊 Performance Metrics', 'key': 'msme_performance', 'url': '/msme/performance'},
        'loans':       {'name': '💰 Loan Portfolio',      'key': 'msme_loans',       'url': '/msme/loans'},
    },
}

IT_DEPT_KEYWORDS = [
    'information technology', 'information_technology',
    'it department', 'it dept', 'i.t.', 'i.t',
    'tech', 'technology', 'software', 'systems',
]

_cache         = {}
MAX_TABLE_ROWS = 2000

# ══════════════════════════════════════════════════════════════════════
#  EMPLOYEE / AUTH HELPERS
# ══════════════════════════════════════════════════════════════════════

def load_employee_db_from_url(csv_url):
    global employee_db
    try:
        logger.info(f"[EMP-DB] 🔄 Fetching from: {csv_url}")
        response = requests.get(csv_url, timeout=30)
        response.raise_for_status()
        employee_db = pd.read_csv(StringIO(response.text), low_memory=False)
        employee_db.columns = [c.lower().strip() for c in employee_db.columns]
        logger.info(f"[EMP-DB] ✅ {len(employee_db)} employees loaded")
        return True
    except Exception as e:
        logger.error(f"[EMP-DB] ❌ Failed to load employee CSV: {e}")
        logger.error(traceback.format_exc())
        return False


def find_employee(emp_code):
    if employee_db.empty:
        return None
    emp_code_clean = str(emp_code).strip().lower()
    for col in ['employeecode', 'employee_code', 'empcode', 'emp_code', 'code']:
        if col in employee_db.columns:
            match = employee_db[
                employee_db[col].astype(str).str.strip().str.lower() == emp_code_clean
            ]
            if not match.empty:
                return match.iloc[0].to_dict()
    return None


def get_employee_email(emp_data):
    for col in ['officialemail', 'officialemailid', 'email', 'mail',
                'emp_email', 'employee_email', 'emailid']:
        if col in emp_data and emp_data[col]:
            email = str(emp_data[col]).strip()
            if email and '@' in email:
                return email
    return None


def get_employee_name(emp_data):
    for col in ['name', 'employee_name', 'emp_name', 'fullname', 'full_name']:
        if col in emp_data and emp_data[col]:
            name = str(emp_data[col]).strip()
            if name:
                return name
    return 'Employee'


def get_employee_department(emp_data):
    for col in ['department', 'dept', 'department_name']:
        if col in emp_data and emp_data[col]:
            raw  = str(emp_data[col]).strip()
            dept = raw.lower()
            if any(kw in dept for kw in IT_DEPT_KEYWORDS):
                return 'information_technology'
            if 'collection' in dept:
                return 'collection'
            if dept in ['tw', 'tw refinance', 'tw all product',
                        'two wheeler', 'two_wheeler', 'two-wheeler']:
                return 'two_wheeler'
            if 'msme' in dept:
                return 'msme'
            return dept
    return 'collection'


def get_employee_designation(emp_data):
    for col in ['designation', 'desig', 'title', 'position', 'job_title']:
        if col in emp_data and emp_data[col]:
            return str(emp_data[col]).strip()
    return 'Employee'


def generate_otp():
    return ''.join(str(secrets.randbelow(10)) for _ in range(6))


def send_otp_email(to_email, otp, emp_name):
    try:
        msg            = MIMEMultipart('alternative')
        msg['Subject'] = 'Your Login OTP - Intelligence Dashboard'
        msg['From']    = SENDER_EMAIL
        msg['To']      = to_email
        text = f"Hello {emp_name},\n\nYour OTP: {otp}\nValid for {OTP_VALIDITY_MINUTES} minutes.\n\n— Intelligence Dashboard"
        html = f"""<html><body style="font-family:Arial,sans-serif;color:#333;">
        <div style="max-width:600px;margin:0 auto;">
          <div style="background:linear-gradient(135deg,#3b82f6,#60a5fa);padding:30px;border-radius:10px;color:white;">
            <h1>🔐 Intelligence Dashboard</h1>
          </div>
          <div style="padding:30px;border:1px solid #e0e0e0;border-top:none;">
            <p>Hello <strong>{emp_name}</strong>,</p>
            <p>Your OTP:</p>
            <div style="background:#f5f5f5;padding:20px;border-radius:8px;text-align:center;margin:20px 0;">
              <h2 style="letter-spacing:5px;color:#3b82f6;margin:0;">{otp}</h2>
            </div>
            <p style="color:#666;">Valid for <strong>{OTP_VALIDITY_MINUTES} minutes</strong>.</p>
            <p style="color:#ff4444;"><strong>⚠️ Do not share this OTP.</strong></p>
          </div>
        </div></body></html>"""
        msg.attach(MIMEText(text, 'plain'))
        msg.attach(MIMEText(html,  'html'))
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        logger.info(f"[EMAIL] ✅ OTP sent to {to_email}")
        return True
    except Exception as e:
        logger.error(f"[EMAIL] ❌ Failed to send: {e}")
        return False


def is_it_admin():
    return session.get('employee', {}).get('department') == 'information_technology'


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'employee' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def department_required(dept):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'employee' not in session:
                return redirect(url_for('login'))
            emp_dept = session['employee'].get('department', '')
            if emp_dept == 'information_technology':
                return f(*args, **kwargs)
            if emp_dept != dept:
                return jsonify({'error': 'Unauthorized access'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# ══════════════════════════════════════════════════════════════════════
#  CORE DATA LOADER
# ══════════════════════════════════════════════════════════════════════

def load_data(key):
    """Load CSV with 5-minute cache."""
    if key in _cache:
        age = (datetime.now() - _cache[key]['time']).seconds
        if age < 300:
            return _cache[key]['df'].copy()

    url = CSV_URLS.get(key)
    if not url:
        logger.error(f"[LOAD] ❌ No URL for key '{key}'")
        return pd.DataFrame()

    try:
        logger.info(f"[LOAD] 🔄 Loading '{key}'...")
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        df = pd.read_csv(StringIO(response.text), low_memory=False)
        df.columns = df.columns.str.strip()

        for col in df.columns:
            if any(k in col.lower() for k in ['date', 'time']):
                df[col] = pd.to_datetime(
                    df[col], errors='coerce'
                ).dt.strftime('%Y-%m-%d').fillna('')

        df = df.fillna('')
        logger.info(f"[LOAD] ✅ '{key}' → {len(df):,} rows")
        _cache[key] = {'df': df, 'time': datetime.now()}
        return df.copy()

    except requests.exceptions.Timeout:
        logger.error(f"[LOAD] ⏰ Timeout while loading '{key}'")
        return pd.DataFrame()
    except Exception as e:
        logger.error(f"[LOAD] ❌ Error loading '{key}': {e}")
        return pd.DataFrame()

# ══════════════════════════════════════════════════════════════════════
#  COLLECTION HELPERS
# ══════════════════════════════════════════════════════════════════════

def find_status_color_column(df):
    if df.empty:
        return None
    for col in df.columns:
        cl = col.lower().strip()
        if cl in ('statuscolour', 'statuscolor', 'status_colour', 'status_color'):
            return col
    return None


def find_bucket_column(df):
    if df.empty:
        return None
    for col in df.columns:
        if col.lower().strip() in ('buckets', 'bucket'):
            return col
    return None


def find_status_column(df):
    if df.empty:
        return None
    priority = ['ProcessStatus', 'VisitStatus', 'Status', 'Action', 'Visit', 'VisitAction']
    for col in priority:
        if col in df.columns:
            return col
    for col in df.columns:
        if any(k in col.lower() for k in ['status', 'action', 'visit']):
            return col
    return None


def find_product_column(df):
    if df.empty:
        return None
    for col in df.columns:
        if 'product' in col.lower():
            return col
    return None


def find_amount_column(df):
    if df.empty:
        return None
    for col in df.columns:
        if any(k in col.lower() for k in ['amount', 'amt', 'principal']):
            return col
    return None


def find_date_column(df):
    if df.empty:
        return None
    priority = ['AmountDepositDate', 'VisitDate', 'ActionDate', 'UpdateDate', 'Date']
    for col in priority:
        if col in df.columns:
            return col
    for col in df.columns:
        if 'date' in col.lower():
            return col
    return None


def calculate_kpis(df, status_col=None):
    empty = {
        'Total': 0, 'Orange - Not Pay': 0, 'Red': 0,
        'Green - Paid': 0, 'Green - Not Meet': 0,
    }
    if df.empty:
        return empty
    if status_col is None:
        status_col = find_status_color_column(df)
    if status_col is None or status_col not in df.columns:
        return {**empty, 'Total': len(df)}
    s = df[status_col].astype(str).str.strip().str.lower()
    return {
        'Total': len(df),
        'Orange - Not Pay': int((s == 'orange - not pay').sum()),
        'Red': int((s == 'red').sum()),
        'Green - Paid': int((s == 'green - paid').sum()),
        'Green - Not Meet': int((s == 'green - not meet').sum()),
    }


def create_pie_chart(kpis):
    labels  = [k for k, v in kpis.items() if k != 'Total' and v > 0]
    values  = [kpis[k] for k in labels]
    colours = {
        'Orange - Not Pay': '#f97316', 'Red': '#ef4444',
        'Green - Paid': '#22c55e', 'Green - Not Meet': '#14b8a6',
        'Visited': '#22c55e', 'Not Visited': '#ef4444', 'Pending': '#f97316',
    }
    if not labels or sum(values) == 0:
        return '{}'
    color_map = {l: colours.get(l, '#3b82f6') for l in labels}
    fig = px.pie(names=labels, values=values, color=labels, color_discrete_map=color_map)
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans', font_color='#e8edf5',
        margin=dict(t=20, b=20, l=20, r=20),
        legend=dict(font=dict(color='#8aa0bb')),
    )
    fig.update_traces(textfont_color='white')
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)


def get_back_url():
    emp = session.get('employee', {})
    if emp.get('is_admin'):
        return '/admin'
    dept = emp.get('department', '')
    if dept == 'two_wheeler':
        return '/two-wheeler/home'
    elif dept == 'msme':
        return '/msme/home'
    else:
        return '/collection/home'


def build_product_stats(df, product_col, status_col, amount_col, date_col):
    stats = []
    total_count = len(df)
    if not product_col or product_col not in df.columns:
        return stats
    for product, grp in df.groupby(product_col):
        if not product or str(product).strip() in ('', 'nan'):
            continue
        total   = len(grp)
        visited = int((grp[status_col].astype(str).str.lower() == 'action').sum()) \
                  if status_col and status_col in grp.columns else 0
        not_vis = int((grp[status_col].astype(str).str.lower() == 'open').sum()) \
                  if status_col and status_col in grp.columns else 0
        vis_pct = round((visited / total) * 100, 1) if total > 0 else 0
        cnt_pct = round((total / total_count) * 100, 1) if total_count > 0 else 0

        amt_sum = amt_avg = amt_min = amt_max = 0
        if amount_col and amount_col in grp.columns:
            amounts = pd.to_numeric(grp[amount_col], errors='coerce').dropna()
            amt_sum = float(amounts.sum())
            amt_avg = float(amounts.mean()) if len(amounts) > 0 else 0
            amt_min = float(amounts.min())  if len(amounts) > 0 else 0
            amt_max = float(amounts.max())  if len(amounts) > 0 else 0

        date_min = date_max = ''
        if date_col and date_col in grp.columns:
            dates = grp[date_col][grp[date_col] != ''].tolist()
            dates.sort()
            date_min = dates[0]  if dates else ''
            date_max = dates[-1] if dates else ''

        stats.append({
            'product': str(product), 'total': total,
            'visited': visited, 'not_visited': not_vis,
            'visited_pct': vis_pct, 'count_pct': cnt_pct,
            'amount_sum': amt_sum, 'amount_avg': amt_avg,
            'amount_min': amt_min, 'amount_max': amt_max,
            'date_min': date_min, 'date_max': date_max,
        })

    stats.sort(key=lambda x: x['total'], reverse=True)
    return stats

# ══════════════════════════════════════════════════════════════════════
#  A.H. REPORT HELPERS
# ══════════════════════════════════════════════════════════════════════

def safe_num(val, default=0):
    try:
        if val is None or val == '' or val == 'nan':
            return default
        if pd.isna(val):
            return default
        return float(val)
    except (ValueError, TypeError):
        return default


def normalize_col_name(col):
    return (str(col).lower().strip()
            .replace(' ', '_').replace('.', '')
            .replace('(', '').replace(')', '')
            .replace('-', '_').replace('/', '_')
            .replace('&', 'and'))


def find_col(df, *candidates):
    if df.empty:
        return None
    normalized_map = {normalize_col_name(c): c for c in df.columns}
    for cand in candidates:
        c_norm = normalize_col_name(cand)
        if c_norm in normalized_map:
            return normalized_map[c_norm]
        for nk, actual in normalized_map.items():
            if c_norm in nk or nk in c_norm:
                return actual
    return None


def _find_amount_deposit_date_col(df):
    if df.empty:
        return None
    exact_candidates = [
        'AmountDepositDate', 'amountdepositdate', 'amount_deposit_date',
        'Amount Deposit Date', 'DepositDate', 'depositdate', 'deposit_date',
    ]
    col_lower_map = {c.lower().strip(): c for c in df.columns}
    for cand in exact_candidates:
        if cand.lower().strip() in col_lower_map:
            return col_lower_map[cand.lower().strip()]
    for col in df.columns:
        if 'deposit' in col.lower():
            return col
    for col in df.columns:
        if 'date' in col.lower():
            return col
    return None


def _build_col_map(df):
    return {
        'bucket':               find_col(df, 'bucket', 'buckets', 'bucket_name', 'category'),
        'no_of_visit':          find_col(df, 'no_of_visit', 'no_of_visit_count', 'visits', 'total_visit'),
        'emi_received':         find_col(df, 'NO_OF_CUS_EMI_RECIVED'),
        'pos':                  find_col(df, 'POS_WITH_EMI_RECEIVED'),
        'collection_amount':    find_col(df, 'Collection_Amount'),
        'roll_back_no':         find_col(df, 'RollBack_Count'),
        'roll_back_pos':        find_col(df, 'RollBack_POS'),
        'actual_pos':           find_col(df, 'actual_p'),
        'fund_loan_visit':      find_col(df, 'fund_loan_visit'),
        'fund_loan_collection': find_col(df, 'FundLoan_collection_amount'),
        'fund_loan_pos':        find_col(df, 'FundLoan_POS_With_EMI_Received'),
        'fund_loan_roll_back':  find_col(df, 'FundLoan_RollBack_POS'),
        'doc_signed':           find_col(df, 'no_of_document_signed', 'document_signed', 'doc_signed'),
        'sme_pl_pos':           find_col(df, 'sme_and_pol'),
        'sme_pl_collection':    find_col(df, 'sme_pl_collectionss'),
        'acm_name':             find_col(df, 'name_of_acm', 'acm_name', 'employee_name', 'name'),
        'visits_done':          find_col(df, 'no_of_visit_done', 'visit_done', 'visits_done'),
        'cases_amount':         find_col(df, 'no_of_case_in_which_amount', 'cases_amount', 'no_of_case_amount'),
        'cases_shift':          find_col(df, 'no_of_case_shift', 'case_shift', 'cases_shifted'),
        'total_collected':      find_col(df, 'total_amount_collected', 'amount_collected'),
        'roll_back_pct':        find_col(df, 'roll_back_pct', 'percent_roll_back', 'roll_back_percentage', '%_roll_back'),
    }


BUCKET_ORDER = ['Write Off', '90+', '60-90', '30-60', '0-30', 'Restructure']


def _classify_bucket(bucket_value):
    if bucket_value is None:
        return None
    s = str(bucket_value).strip().lower()
    if not s or s in ('nan', 'nat', 'total', ''):
        return None
    if any(k in s for k in ['write', 'wo', 'w/o', 'w.o']):
        return 'Write Off'
    if '90+' in s or '90 plus' in s or '90plus' in s:
        return '90+'
    if '90-365' in s or '90-180' in s or '90 to 365' in s:
        return '90+'
    if '60-90' in s or '60 to 90' in s or '60_90' in s:
        return '60-90'
    if '30-60' in s or '30 to 60' in s or '30_60' in s:
        return '30-60'
    if '0-30' in s or '0 to 30' in s or '0_30' in s or '1-30' in s:
        return '0-30'
    if s in ('restructure',):
        return 'Restructure'
    try:
        dpd = int(float(s))
        if 1   <= dpd <= 30: return '0-30'
        if 31  <= dpd <= 60: return '30-60'
        if 61  <= dpd <= 90: return '60-90'
        if dpd >  90:        return '90+'
    except (ValueError, TypeError):
        pass
    return None


def _extract_bucket_rows(df, col_map):
    bucket_col = col_map.get('bucket')
    if not bucket_col or bucket_col not in df.columns or df.empty:
        return []

    numeric_keys = [
        'no_of_visit', 'emi_received', 'pos', 'collection_amount',
        'roll_back_no', 'roll_back_pos', 'actual_pos',
        'fund_loan_visit', 'fund_loan_collection', 'fund_loan_pos',
        'fund_loan_roll_back', 'doc_signed',
        'sme_pl_pos', 'sme_pl_collection',
    ]
    agg = {b: {k: 0.0 for k in numeric_keys} for b in BUCKET_ORDER}
    agg_counts = {b: 0 for b in BUCKET_ORDER}

    for _, row in df.iterrows():
        raw_bucket = row.get(bucket_col, '')
        classified = _classify_bucket(raw_bucket)
        if classified is None:
            continue
        agg_counts[classified] += 1
        for key in numeric_keys:
            c = col_map.get(key)
            if c and c in df.columns:
                agg[classified][key] += safe_num(row.get(c, 0))

    bucket_rows = []
    for bucket_name in BUCKET_ORDER:
        if agg_counts[bucket_name] == 0 and all(v == 0 for v in agg[bucket_name].values()):
            bucket_rows.append({'bucket': bucket_name, **{k: 0 for k in numeric_keys}})
            continue
        if agg[bucket_name]['no_of_visit'] == 0:
            agg[bucket_name]['no_of_visit'] = agg_counts[bucket_name]
        bucket_rows.append({'bucket': bucket_name, **agg[bucket_name]})

    return bucket_rows


def _extract_team_metrics(df):
    team_metrics = {
        'no_of_repo_loan_sign': 0, 'repeat_customer_visit': 0,
        'repeat_customer_solve': 0, 'repeat_customer_pos': 0,
        'acm_visit': 0, 'tl_visit': 0,
        'acm_collection_done': 0, 'tl_collection_done': 0,
        'notice_sent': 0, 'calling_done_by_team': 0,
        'present_employee': 0, 'absent_employee': 0,
        'no_of_visit_bm': 0, 'case_count': 0,
        'coll_amt': 0, 'count_of_zero_bkt_transfer': 0,
        'todays_new_hiring': 0, 'total_new_hiring': 0,
        'exe_left': 0, 'sme_pl_exe_todays_hiring': 0,
        'total_sme_pl_exec_hiring': 0, 'new_agent_count': 0,
        'agent_solving_amount': 0, 'new_repo_sales_count': 0,
        'new_fund_loan_count': 0,
    }
    for metric_key in list(team_metrics.keys()):
        found_col = find_col(df, metric_key)
        if found_col and found_col in df.columns:
            vals = pd.to_numeric(df[found_col], errors='coerce').dropna()
            if len(vals) > 0:
                team_metrics[metric_key] = float(vals.sum())
    return team_metrics


def _compute_totals(bucket_rows):
    if not bucket_rows:
        return {}
    numeric_keys = [k for k in bucket_rows[0].keys() if k != 'bucket']
    return {k: sum(r.get(k, 0) for r in bucket_rows) for k in numeric_keys}


def _apply_date_filter(df, date_col, date_from, date_to):
    original_rows = len(df)
    filtered_df   = df.copy()

    if not date_col or date_col not in filtered_df.columns:
        return filtered_df, original_rows
    if not date_from and not date_to:
        return filtered_df, original_rows

    try:
        date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
        if date_from:
            df_from = pd.to_datetime(date_from, errors='coerce')
            if pd.notna(df_from):
                filtered_df = filtered_df[date_series >= df_from]
                date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
        if date_to:
            df_to = pd.to_datetime(date_to, errors='coerce')
            if pd.notna(df_to):
                df_to_end = df_to + timedelta(days=1)
                filtered_df = filtered_df[date_series < df_to_end]
    except Exception as e:
        logger.warning(f"[AH-FILTER] Date filter error: {e}")

    return filtered_df, original_rows

# ══════════════════════════════════════════════════════════════════════
#  ACM DATA HELPERS
# ══════════════════════════════════════════════════════════════════════

def _find_acm_date_col(df):
    if df.empty:
        return None
    exact_candidates = [
        'AmountDepositDate', 'amountdepositdate', 'amount_deposit_date',
        'DepositDate', 'depositdate', 'deposit_date',
        'Date', 'date', 'report_date', 'ReportDate',
    ]
    col_lower_map = {c.lower().strip(): c for c in df.columns}
    for cand in exact_candidates:
        if cand.lower().strip() in col_lower_map:
            return col_lower_map[cand.lower().strip()]
    for col in df.columns:
        if 'deposit' in col.lower():
            return col
    for col in df.columns:
        if 'date' in col.lower():
            return col
    return None


def _find_acm_col(df, *candidates):
    if df.empty:
        return None
    col_lower_map = {c.lower().strip().replace(' ', '_').replace('%', 'pct'): c
                     for c in df.columns}
    for cand in candidates:
        norm = cand.lower().strip().replace(' ', '_').replace('%', 'pct')
        if norm in col_lower_map:
            return col_lower_map[norm]
        for cl, actual in col_lower_map.items():
            if norm in cl or cl in norm:
                return actual
    return None


def build_acm_table_from_csv(date_from=None, date_to=None):
    df = load_data('acm_data')
    if df.empty:
        return []

    date_col        = _find_acm_date_col(df)
    name_col        = _find_acm_col(df, 'Name of ACM', 'name_of_acm', 'acm_name', 'name')
    visits_col      = _find_acm_col(df, 'No of visit done', 'no_of_visit_done', 'visits_done')
    cases_amt_col   = _find_acm_col(df, 'No of case in which amount', 'cases_amount')
    cases_shift_col = _find_acm_col(df, 'No of case shift', 'no_of_case_shift', 'cases_shift')
    amount_col      = _find_acm_col(df, 'Total Amount collected', 'total_amount_collected', 'Total_collection')

    filtered_df, _ = _apply_date_filter(df, date_col, date_from, date_to)

    if filtered_df.empty or not name_col or name_col not in filtered_df.columns:
        return []

    acm_groups = {}

    for _, row in filtered_df.iterrows():
        name = str(row.get(name_col, '')).strip()
        if not name or name.lower() in ('nan', '', 'total'):
            continue

        def g_num(col):
            if col and col in filtered_df.columns:
                return safe_num(row.get(col, 0))
            return 0

        if name not in acm_groups:
            acm_groups[name] = {
                'name':         name,
                'visits':       0,
                'cases_amount': 0,
                'cases_shift':  0,
                'amount':       0.0,
            }

        acm_groups[name]['visits']       += g_num(visits_col)
        acm_groups[name]['cases_amount'] += g_num(cases_amt_col)
        acm_groups[name]['cases_shift']  += g_num(cases_shift_col)
        acm_groups[name]['amount']       += g_num(amount_col)

    acm_rows = []
    for name, data in acm_groups.items():
        visits    = data['visits']
        cases_amt = data['cases_amount']
        rollback_pct = round((cases_amt / visits) * 100, 2) if visits > 0 else 0

        acm_rows.append({
            'name':          name,
            'visits':        int(visits),
            'cases_amount':  int(cases_amt),
            'cases_shift':   int(data['cases_shift']),
            'amount':        round(data['amount'], 2),
            'roll_back_pct': rollback_pct,
        })

    acm_rows.sort(key=lambda x: x['name'])
    logger.info(f"[ACM-CSV] ✅ Aggregated to {len(acm_rows)} unique ACMs")
    return acm_rows


def _compute_acm_totals(acm_rows):
    if not acm_rows:
        return {
            'name': 'TOTAL', 'visits': 0, 'cases_amount': 0,
            'cases_shift': 0, 'amount': 0.0, 'roll_back_pct': 0.0, 'acm_count': 0,
        }

    total_visits      = sum(safe_num(r.get('visits', 0))       for r in acm_rows)
    total_cases_amt   = sum(safe_num(r.get('cases_amount', 0)) for r in acm_rows)
    total_cases_shift = sum(safe_num(r.get('cases_shift', 0))  for r in acm_rows)
    total_amount      = sum(safe_num(r.get('amount', 0))       for r in acm_rows)

    total_rollback_pct = round((total_cases_amt / total_visits) * 100, 2) \
                         if total_visits > 0 else 0.0

    return {
        'name':          'TOTAL',
        'visits':        int(total_visits),
        'cases_amount':  int(total_cases_amt),
        'cases_shift':   int(total_cases_shift),
        'amount':        round(total_amount, 2),
        'roll_back_pct': total_rollback_pct,
        'acm_count':     len(acm_rows),
    }

# ══════════════════════════════════════════════════════════════════════
#  MAIN A.H. REPORT BUILDER
# ══════════════════════════════════════════════════════════════════════

def build_ah_report_data(date_from=None, date_to=None):
    df = load_data('ah_report')

    if df.empty:
        acm_table  = build_acm_table_from_csv(date_from, date_to)
        acm_totals = _compute_acm_totals(acm_table)
        empty_filter = {
            'date_from': date_from, 'date_to': date_to,
            'filtered_rows': 0, 'original_rows': 0,
            'date_col': None, 'is_filtered': bool(date_from or date_to),
        }
        return {
            'bucket_rows': [], 'totals': {}, 'team_metrics': {},
            'acm_table': acm_table, 'acm_totals': acm_totals,
            'raw_columns': [], 'raw_data': [],
            'filter_info': empty_filter, 'date_col': None,
            'available_dates': [],
            'kpis': {
                'total_visits': 0, 'total_emi_received': 0,
                'total_pos': 0, 'total_collection': 0,
                'total_roll_back': 0, 'total_actual_pos': 0,
            },
        }

    date_col = _find_amount_deposit_date_col(df)

    available_dates = []
    if date_col and date_col in df.columns:
        dates_raw = df[date_col].astype(str).replace('', pd.NA).dropna().unique()
        available_dates = sorted([
            d for d in dates_raw
            if d and d.lower() not in ('nan', 'nat', '')
        ])

    filtered_df, original_rows = _apply_date_filter(df, date_col, date_from, date_to)

    col_map      = _build_col_map(filtered_df)
    bucket_rows  = _extract_bucket_rows(filtered_df, col_map)
    totals       = _compute_totals(bucket_rows)
    team_metrics = _extract_team_metrics(filtered_df)

    acm_table  = build_acm_table_from_csv(date_from, date_to)
    acm_totals = _compute_acm_totals(acm_table)

    kpis = {
        'total_visits':       int(totals.get('no_of_visit', 0)),
        'total_emi_received': int(totals.get('emi_received', 0)),
        'total_pos':          totals.get('pos', 0),
        'total_collection':   totals.get('collection_amount', 0),
        'total_roll_back':    int(totals.get('roll_back_no', 0)),
        'total_actual_pos':   totals.get('actual_pos', 0),
        'total_employee':     totals.get('employee', 0),
    }

    filter_info = {
        'date_from': date_from, 'date_to': date_to,
        'filtered_rows': len(filtered_df), 'original_rows': original_rows,
        'date_col': date_col, 'is_filtered': bool(date_from or date_to),
    }

    return {
        'bucket_rows': bucket_rows, 'totals': totals,
        'team_metrics': team_metrics, 'acm_table': acm_table,
        'acm_totals': acm_totals,
        'raw_columns': filtered_df.columns.tolist(),
        'raw_data': filtered_df.head(MAX_TABLE_ROWS).to_dict(orient='records'),
        'filter_info': filter_info, 'date_col': date_col,
        'available_dates': available_dates, 'kpis': kpis,
    }


def create_ah_charts(bucket_rows, acm_table):
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans', font_color='#e8edf5',
        margin=dict(t=30, b=50, l=50, r=20),
    )

    if bucket_rows:
        buckets  = [r['bucket'] for r in bucket_rows]
        coll_amt = [r['collection_amount'] for r in bucket_rows]
        pos_amt  = [r['pos'] for r in bucket_rows]

        fig = px.bar(x=buckets, y=coll_amt,
                     labels={'x': 'Bucket', 'y': 'Collection Amount (₹)'},
                     color=coll_amt,
                     color_continuous_scale=['#3b82f6', '#22c55e'],
                     title='Bucket-wise Collection Amount')
        fig.update_layout(**cfg, coloraxis_showscale=False)
        charts['bucket_collection_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

        fig2 = px.bar(x=buckets * 2, y=pos_amt + coll_amt,
                      color=['POS'] * len(buckets) + ['Collection'] * len(buckets),
                      barmode='group',
                      labels={'x': 'Bucket', 'y': 'Amount (₹)', 'color': 'Type'},
                      color_discrete_map={'POS': '#3b82f6', 'Collection': '#22c55e'},
                      title='POS vs Collection by Bucket')
        fig2.update_layout(**cfg)
        charts['pos_vs_collection'] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)

        visits = [r['no_of_visit'] for r in bucket_rows]
        fig3 = px.bar(x=buckets, y=visits,
                      labels={'x': 'Bucket', 'y': 'Visits'},
                      color=visits,
                      color_continuous_scale=['#f59e0b', '#ef4444'],
                      title='Visits by Bucket')
        fig3.update_layout(**cfg, coloraxis_showscale=False)
        charts['visits_bar'] = json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder)

        roll_back = [r['roll_back_no'] for r in bucket_rows]
        if sum(roll_back) > 0:
            fig4 = px.pie(names=buckets, values=roll_back,
                          hole=0.45, title='Roll Back Distribution')
            fig4.update_layout(**cfg)
            fig4.update_traces(textfont_color='white')
            charts['rollback_pie'] = json.dumps(fig4, cls=plotly.utils.PlotlyJSONEncoder)

    if acm_table:
        acm_names = [a['name']   for a in acm_table[:15]]
        acm_amt   = [a['amount'] for a in acm_table[:15]]
        fig5 = px.bar(x=acm_amt, y=acm_names, orientation='h',
                      labels={'x': 'Amount Collected (₹)', 'y': 'ACM'},
                      color=acm_amt,
                      color_continuous_scale=['#06b6d4', '#8b5cf6'],
                      title='Top ACM Collection Performance')
        fig5.update_layout(**cfg, coloraxis_showscale=False,
                           yaxis=dict(autorange='reversed'))
        charts['acm_performance'] = json.dumps(fig5, cls=plotly.utils.PlotlyJSONEncoder)

    return charts

# ══════════════════════════════════════════════════════════════════════
#  TWO WHEELER HELPERS
# ══════════════════════════════════════════════════════════════════════

TW_LEFT_KEY_CANDIDATES  = [
    'srfc_code', 'srfccode', 'srfc code', 'srfc_no',
    'regno', 'reg_no', 'reg no', 'registrationno',
    'registration_no', 'registration no', 'vehicle_no',
    'vehicleno', 'chassis_no', 'chassisno',
]
TW_RIGHT_KEY_CANDIDATES = [
    'regno', 'reg_no', 'reg no', 'registrationno',
    'registration_no', 'registration no', 'srfc_code',
    'srfccode', 'srfc_no', 'vehicle_no', 'vehicleno',
    'chassis_no', 'chassisno',
]


def _find_col(df, candidates):
    col_map = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower().strip() in col_map:
            return col_map[cand.lower().strip()]
    return None


def load_two_wheeler_merged():
    stock_df    = load_data('two_wheeler_stock')
    customer_df = load_data('two_wheeler_customer')

    join_info = {
        'stock_rows': len(stock_df), 'customer_rows': len(customer_df),
        'stock_cols': stock_df.columns.tolist() if not stock_df.empty else [],
        'customer_cols': customer_df.columns.tolist() if not customer_df.empty else [],
        'merge_key_left': None, 'merge_key_right': None,
        'merged_rows': 0, 'match_count': 0, 'unmatch_count': 0,
    }

    if stock_df.empty or customer_df.empty:
        return pd.DataFrame(), stock_df, customer_df, join_info

    left_key  = _find_col(stock_df,    TW_LEFT_KEY_CANDIDATES)
    right_key = _find_col(customer_df, TW_RIGHT_KEY_CANDIDATES)

    if not left_key or not right_key:
        return pd.DataFrame(), stock_df, customer_df, join_info

    join_info['merge_key_left']  = left_key
    join_info['merge_key_right'] = right_key

    stock_df = stock_df.copy()
    customer_df = customer_df.copy()
    stock_df[left_key]     = stock_df[left_key].astype(str).str.strip().str.upper()
    customer_df[right_key] = customer_df[right_key].astype(str).str.strip().str.upper()

    merged = pd.merge(stock_df, customer_df,
                      left_on=left_key, right_on=right_key,
                      how='left', suffixes=('_stock', '_cust'))

    right_only_cols = [c for c in customer_df.columns if c != right_key]
    matched = 0
    if right_only_cols:
        check_col = right_only_cols[0]
        merged_check = None
        for mc in merged.columns:
            if mc == check_col or mc == f"{check_col}_cust":
                merged_check = mc
                break
        if merged_check:
            matched = int(merged[merged_check].replace('', pd.NA).notna().sum())

    join_info['merged_rows']   = len(merged)
    join_info['match_count']   = matched
    join_info['unmatch_count'] = len(stock_df) - matched

    return merged, stock_df, customer_df, join_info


def tw_detect_columns(df):
    if df.empty:
        return {}
    cols = {c.lower().strip(): c for c in df.columns}
    def find(names):
        for n in names:
            for cl, actual in cols.items():
                if n in cl:
                    return actual
        return None
    return {
        "employee": find(["employee_name"]),
        "employee_id": find(["employee_id"]),
        "rm": find(["rm_name"]),
        "tl": find(["tl_name"]),
        "arm": find(["arm_name"]),
        "asm": find(["asm_name"]),
        "area_head": find(["area_head"]),
        "branch": find(["branch_name"]),
        "office_type": find(["office_type"]),
        "monthly_login": find(["monthly_login"]),
        "monthly_approval": find(["monthly_approval"]),
        "today_login": find(["today_login"]),
        "today_approval": find(["today_approval"]),
        "disbursement": find(["total_disbursement"]),
        "score": find(["performance_score"]),
        "survey": find(["total_survey_done"]),
        "interested": find(["total_interested"]),
        "not_interested": find(["total_not_interested"]),
        "calling": find(["total_calling_done"]),
        "kms": find(["total_kms"]),
    }


def tw_build_kpis(merged_df, stock_df, customer_df, detected_cols):
    df = merged_df if not merged_df.empty else stock_df
    kpis = {'Total Employees': int(len(df))}

    for key, label in [("branch", "Branches"), ("rm", "RMs"),
                       ("tl", "TLs"), ("asm", "ASMs"), ("area_head", "Area Heads")]:
        col = detected_cols.get(key)
        if col and col in df.columns:
            kpis[label] = df[col].nunique()

    numeric_map = {
        "monthly_login": "Monthly Login", "monthly_approval": "Monthly Approval",
        "today_login": "Today Login", "today_approval": "Today Approval",
        "survey": "Survey Done", "interested": "Interested",
        "not_interested": "Not Interested", "calling": "Calling Done",
        "kms": "Total KMs",
    }
    for key, label in numeric_map.items():
        col = detected_cols.get(key)
        if col and col in df.columns:
            vals = pd.to_numeric(df[col], errors='coerce')
            kpis[label] = int(vals.fillna(0).sum())

    disb_col = detected_cols.get("disbursement")
    if disb_col and disb_col in df.columns:
        vals = pd.to_numeric(df[disb_col], errors='coerce')
        kpis["Total Disbursement"] = round(float(vals.fillna(0).sum()), 2)

    score_col = detected_cols.get("score")
    if score_col and score_col in df.columns:
        vals = pd.to_numeric(df[score_col], errors='coerce')
        kpis["Avg Performance Score"] = round(float(vals.mean()), 2) if vals.notna().any() else 0

    return kpis


def tw_create_charts(merged_df, stock_df, customer_df, detected_cols):
    charts = {}
    df = merged_df if not merged_df.empty else stock_df
    if df.empty:
        return charts

    for col in [detected_cols.get(k) for k in [
        "score", "monthly_login", "monthly_approval", "disbursement",
        "survey", "interested", "not_interested", "calling", "kms",
    ]]:
        if col and col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans', font_color='#e8edf5',
        margin=dict(t=30, b=40, l=40, r=20),
    )

    rm_col = detected_cols.get("rm")
    score_col = detected_cols.get("score")
    if rm_col and score_col:
        grp = df.groupby(rm_col)[score_col].mean().dropna().sort_values(ascending=False).head(15)
        if not grp.empty:
            fig = px.bar(x=grp.index, y=grp.values,
                         color=grp.values, color_continuous_scale=["#06b6d4", "#22c55e"],
                         labels={"x": "RM", "y": "Avg Performance"})
            fig.update_layout(**cfg, coloraxis_showscale=False)
            charts["model_bar"] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    branch_col = detected_cols.get("branch")
    disb_col   = detected_cols.get("disbursement")
    if branch_col and disb_col:
        grp = df.groupby(branch_col)[disb_col].sum().sort_values(ascending=False).head(15)
        if not grp.empty:
            fig = px.bar(x=grp.values, y=grp.index, orientation="h",
                         color=grp.values, color_continuous_scale=["#3b82f6", "#8b5cf6"],
                         labels={"x": "Total Disbursement", "y": "Branch"})
            fig.update_layout(**cfg, coloraxis_showscale=False, yaxis=dict(autorange="reversed"))
            charts["branch_bar"] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    interested_col = detected_cols.get("interested")
    not_col        = detected_cols.get("not_interested")
    if interested_col and not_col:
        interested = df[interested_col].fillna(0).sum()
        not_interested = df[not_col].fillna(0).sum()
        fig = px.pie(names=["Interested", "Not Interested"],
                     values=[interested, not_interested], hole=0.45,
                     color_discrete_map={"Interested": "#22c55e", "Not Interested": "#ef4444"})
        fig.update_layout(**cfg)
        charts["status_pie"] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    login_col    = detected_cols.get("monthly_login")
    approval_col = detected_cols.get("monthly_approval")
    if login_col and approval_col:
        tmp = df[[login_col, approval_col]].dropna()
        if not tmp.empty:
            fig = px.scatter(tmp, x=login_col, y=approval_col,
                             labels={"x": "Monthly Login", "y": "Monthly Approval"})
            fig.update_layout(**cfg)
            charts["trend_line"] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    return charts

# ══════════════════════════════════════════════════════════════════════
#  PROFESSIONAL HELPERS
# ══════════════════════════════════════════════════════════════════════

def detect_professional_type_column(df):
    if df.empty:
        return None
    candidates = ['professional_type', 'producttype', 'product_type',
                  'product', 'type', 'category', 'productcategory']
    col_lower = {c.lower().replace('_', ''): c for c in df.columns}
    for cand in candidates:
        normalized = cand.lower().replace('_', '')
        if normalized in col_lower:
            return col_lower[normalized]
    return None


def get_unique_product_types(df, prof_col):
    if prof_col is None or prof_col not in df.columns:
        return []
    unique_types = df[prof_col].astype(str).str.strip().unique()
    return sorted([t for t in unique_types if t and t.lower() != 'nan'])


PRODUCT_TYPE_CONFIG = {
    'Two Wheeler Auto Loan': {'label': '💳 Auto Loan',   'emoji': '💳', 'color': '#3b82f6', 'accent': '#60a5fa'},
    'Two Wheeler Auto Deal': {'label': '🤝 Auto Deal',   'emoji': '🤝', 'color': '#22c55e', 'accent': '#4ade80'},
    'Two Wheeler Loan':      {'label': '💰 Direct Loan', 'emoji': '💰', 'color': '#f59e0b', 'accent': '#fbbf24'},
}


def build_product_wise_kpis(df, prof_col, amount_col=None, status_col=None):
    kpis_by_product = {}
    if prof_col is None or prof_col not in df.columns:
        return kpis_by_product

    for prod_type in get_unique_product_types(df, prof_col):
        prod_df = df[df[prof_col].astype(str).str.strip() == prod_type]
        kpis = {
            'Total Records': len(prod_df),
            'Unique Customers': prod_df.nunique().iloc[0] if len(prod_df) > 0 else 0,
        }
        if amount_col and amount_col in prod_df.columns:
            amounts = pd.to_numeric(prod_df[amount_col], errors='coerce').dropna()
            if len(amounts) > 0:
                kpis['Total Amount (₹)'] = float(amounts.sum())
                kpis['Avg Amount (₹)']   = float(amounts.mean())
                kpis['Max Amount (₹)']   = float(amounts.max())
                kpis['Min Amount (₹)']   = float(amounts.min())
        if status_col and status_col in prod_df.columns:
            for status, count in prod_df[status_col].astype(str).str.lower().value_counts().items():
                kpis[f'Status: {status}'] = int(count)
        kpis_by_product[prod_type] = kpis

    return kpis_by_product


def create_product_charts(df, prof_col, amount_col=None, status_col=None, date_col=None):
    charts = {}
    if prof_col is None or prof_col not in df.columns:
        return charts

    product_counts = df[prof_col].value_counts()
    if not product_counts.empty:
        fig = px.pie(names=product_counts.index, values=product_counts.values, hole=0.4)
        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font_family='DM Sans', font_color='#e8edf5',
                          margin=dict(t=20, b=20, l=20, r=20))
        fig.update_traces(textfont_color='white')
        charts['product_pie'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    if amount_col and amount_col in df.columns:
        prod_df = df.copy()
        prod_df[amount_col] = pd.to_numeric(prod_df[amount_col], errors='coerce')
        amt_by_prod = prod_df.groupby(prof_col)[amount_col].sum().sort_values(ascending=False)
        if not amt_by_prod.empty:
            fig = px.bar(x=amt_by_prod.index, y=amt_by_prod.values,
                         color=amt_by_prod.values, color_continuous_scale=['#3b82f6', '#22c55e'],
                         labels={'x': 'Product Type', 'y': 'Total Amount (₹)'})
            fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                              font_family='DM Sans', font_color='#e8edf5',
                              margin=dict(t=30, b=40, l=40, r=20), coloraxis_showscale=False)
            charts['amount_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    if not product_counts.empty:
        fig = px.bar(x=product_counts.index, y=product_counts.values,
                     labels={'x': 'Product Type', 'y': 'Number of Records'})
        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font_family='DM Sans', font_color='#e8edf5',
                          margin=dict(t=30, b=40, l=40, r=20))
        charts['records_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    return charts


def detect_professional_columns(df):
    if df.empty:
        return {}
    cols = {c.lower().strip(): c for c in df.columns}
    def find(names):
        for n in names:
            for cl, actual in cols.items():
                if n in cl or cl in n:
                    return actual
        return None
    return {
        'professional_type': detect_professional_type_column(df),
        'customer_name':     find(['customer', 'name', 'customername']),
        'customer_mobile':   find(['mobile', 'phone', 'phoneno']),
        'amount':            find(['amount', 'amt', 'loanamount', 'principal']),
        'status':            find(['status', 'statuscolour', 'statuscolor']),
        'date':              find(['date', 'createddate', 'applicationdate']),
        'branch':            find(['branch', 'branchname']),
        'city':              find(['city', 'location']),
        'state':             find(['state', 'region']),
        'vehicle_model':     find(['model', 'vehiclemodel']),
        'vehicle_type':      find(['vehicle', 'vehicletype']),
    }

# ══════════════════════════════════════════════════════════════════════
#  API LOGS HELPERS
# ══════════════════════════════════════════════════════════════════════

def detect_api_log_columns(df):
    """Auto-detect column names from API log CSV — strict matching."""
    if df.empty:
        return {}

    cols = {c.lower().strip(): c for c in df.columns}

    def find_exact(*names):
        """Only exact match — no partial fallback."""
        for n in names:
            n_norm = n.lower().strip()
            if n_norm in cols:
                return cols[n_norm]
        return None

    def find_loose(*names):
        """Exact first, then partial match."""
        exact = find_exact(*names)
        if exact:
            return exact
        for n in names:
            n_norm = n.lower().strip()
            for cl, actual in cols.items():
                if n_norm == cl:
                    return actual
            for cl, actual in cols.items():
                if n_norm in cl:
                    return actual
        return None

    detected = {
        'vendor':        find_exact('vendor', 'vendor_name', 'provider'),
        'api_name':      find_exact('api_name', 'api', 'endpoint_name'),
        'api_url':       find_exact('api_url', 'url', 'endpoint'),
        'status':        find_exact('status', 'api_status'),
        'loan_no':       find_exact('loan_id', 'loan_no', 'loan_number', 'loanid'),
        'user':          find_exact('api_hitby', 'api_hit_by', 'hitby',
                                     'user_id', 'created_by', 'emp_code'),
        # ── Use loose match ONLY for these (less common columns) ──
        'created_at':    find_loose('created_at', 'created_date', 'timestamp',
                                     'date_time', 'datetime', 'request_time',
                                     'hit_time', 'api_date', 'date', 'time'),
        'response_time': find_exact('response_time', 'duration', 'time_taken',
                                     'latency', 'response_ms', 'elapsed'),
        'error_msg':     find_exact('error_message', 'error_msg', 'error',
                                     'failure_reason', 'remarks'),
        'request_id':    find_exact('request_id', 'transaction_id', 'log_id',
                                     'uid', 'uuid'),
        'environment':   find_exact('environment', 'env'),
        'http_method':   find_exact('http_method', 'method', 'verb'),
        'response_code': find_exact('response_code', 'http_code', 'status_code'),
    }

    return detected

def is_api_success(status_val):
    """Determine if an API call was successful."""
    if status_val is None:
        return False
    s = str(status_val).strip().lower()
    if not s or s in ('nan', 'none', ''):
        return False
    success_keywords = [
        'success', 'successful', 'successfull',
        'true', '1', 'ok', 'completed', 'done',
        'pass', 'passed', 'active', 'yes', '200',
    ]
    return s in success_keywords or any(s.startswith(k) for k in success_keywords)


def load_api_logs(date_from=None, date_to=None):
    """Load and optionally filter API logs CSV."""
    df = load_data('api_logs')

    if df.empty:
        logger.warning("[API-LOGS] api_logs key returned empty DataFrame")
        return pd.DataFrame(), {}

    detected = detect_api_log_columns(df)
    logger.info(f"[API-LOGS] Detected columns: {detected}")

    # Apply date filter
    date_col = detected.get('created_at')
    if date_col and date_col in df.columns and (date_from or date_to):
        try:
            date_series = pd.to_datetime(df[date_col], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    df = df[date_series >= df_from]
                    date_series = pd.to_datetime(df[date_col], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    df_to_end = df_to + timedelta(days=1)
                    df = df[date_series < df_to_end]
        except Exception as e:
            logger.warning(f"[API-LOGS] Date filter error: {e}")

    logger.info(f"[API-LOGS] After filter: {len(df)} rows")
    return df, detected


def build_api_dashboard_summary(df, detected):
    """Build top-level summary statistics."""
    if df.empty:
        return {
            'total_hits': 0, 'success_count': 0, 'failed_count': 0,
            'success_rate': 0, 'total_vendors': 0, 'total_apis': 0,
            'avg_response_time': 0,
        }

    status_col = detected.get('status')
    vendor_col = detected.get('vendor')
    api_col    = detected.get('api_name')
    resp_col   = detected.get('response_time')

    total_hits = len(df)

    if status_col and status_col in df.columns:
        success_mask  = df[status_col].apply(lambda x: is_api_success(x))
        success_count = int(success_mask.sum())
        failed_count  = total_hits - success_count
    else:
        success_count = 0
        failed_count  = total_hits

    success_rate  = round((success_count / total_hits * 100), 1) if total_hits > 0 else 0
    total_vendors = df[vendor_col].nunique() if vendor_col and vendor_col in df.columns else 0
    total_apis    = df[api_col].nunique()    if api_col    and api_col    in df.columns else 0

    avg_resp = 0
    if resp_col and resp_col in df.columns:
        vals = pd.to_numeric(df[resp_col], errors='coerce').dropna()
        avg_resp = round(float(vals.mean()), 2) if len(vals) > 0 else 0

    return {
        'total_hits':        total_hits,
        'success_count':     success_count,
        'failed_count':      failed_count,
        'success_rate':      success_rate,
        'total_vendors':     total_vendors,
        'total_apis':        total_apis,
        'avg_response_time': avg_resp,
    }


def build_vendor_stats(df, detected):
    """Build per-vendor statistics."""
    vendor_col = detected.get('vendor')
    status_col = detected.get('status')
    api_col    = detected.get('api_name')
    resp_col   = detected.get('response_time')

    if not vendor_col or vendor_col not in df.columns or df.empty:
        return []

    vendors = []
    for vendor_name, grp in df.groupby(vendor_col):
        if not vendor_name or str(vendor_name).strip() in ('', 'nan'):
            continue

        total = len(grp)

        if status_col and status_col in grp.columns:
            success = int(grp[status_col].apply(lambda x: is_api_success(x)).sum())
        else:
            success = 0

        failed   = total - success
        rate     = round((success / total * 100), 1) if total > 0 else 0
        api_count = grp[api_col].nunique() if api_col and api_col in grp.columns else 0

        avg_resp = 0
        if resp_col and resp_col in grp.columns:
            vals = pd.to_numeric(grp[resp_col], errors='coerce').dropna()
            avg_resp = round(float(vals.mean()), 2) if len(vals) > 0 else 0

        vendors.append({
            'vendor':        str(vendor_name).strip(),
            'total_hits':    total,
            'success_count': success,
            'failed_count':  failed,
            'success_rate':  rate,
            'api_count':     api_count,
            'avg_response':  avg_resp,
        })

    vendors.sort(key=lambda x: x['total_hits'], reverse=True)
    return vendors


def build_vendor_api_list(df, detected, vendor_name):
    """Build API list for a specific vendor."""
    vendor_col = detected.get('vendor')
    api_col    = detected.get('api_name')
    status_col = detected.get('status')
    resp_col   = detected.get('response_time')

    if not vendor_col or vendor_col not in df.columns:
        return [], []

    vendor_df = df[df[vendor_col].astype(str).str.strip() == str(vendor_name).strip()]

    if vendor_df.empty or not api_col or api_col not in vendor_df.columns:
        return [], vendor_df.columns.tolist()

    apis = []
    for api_name, grp in vendor_df.groupby(api_col):
        if not api_name or str(api_name).strip() in ('', 'nan'):
            continue

        total = len(grp)

        if status_col and status_col in grp.columns:
            success = int(grp[status_col].apply(lambda x: is_api_success(x)).sum())
        else:
            success = 0

        failed   = total - success
        rate     = round((success / total * 100), 1) if total > 0 else 0
        avg_resp = 0

        if resp_col and resp_col in grp.columns:
            vals = pd.to_numeric(grp[resp_col], errors='coerce').dropna()
            avg_resp = round(float(vals.mean()), 2) if len(vals) > 0 else 0

        apis.append({
            'api_name':      str(api_name).strip(),
            'total_hits':    total,
            'success_count': success,
            'failed_count':  failed,
            'success_rate':  rate,
            'avg_response':  avg_resp,
        })

    apis.sort(key=lambda x: x['total_hits'], reverse=True)
    return apis, vendor_df.columns.tolist()


def build_api_activity(df, detected, vendor_name, api_name):
    """Build detailed activity for a specific API."""
    vendor_col = detected.get('vendor')
    api_col    = detected.get('api_name')
    status_col = detected.get('status')
    resp_col   = detected.get('response_time')

    if not vendor_col or vendor_col not in df.columns:
        return [], df.columns.tolist(), {}

    filtered = df[df[vendor_col].astype(str).str.strip() == str(vendor_name).strip()]

    if api_col and api_col in filtered.columns:
        filtered = filtered[filtered[api_col].astype(str).str.strip() == str(api_name).strip()]

    total = len(filtered)

    if status_col and status_col in filtered.columns:
        success = int(filtered[status_col].apply(lambda x: is_api_success(x)).sum())
    else:
        success = 0

    failed = total - success
    rate   = round((success / total * 100), 1) if total > 0 else 0

    avg_resp = min_resp = max_resp = 0
    if resp_col and resp_col in filtered.columns:
        vals = pd.to_numeric(filtered[resp_col], errors='coerce').dropna()
        if len(vals) > 0:
            avg_resp = round(float(vals.mean()), 2)
            min_resp = round(float(vals.min()),  2)
            max_resp = round(float(vals.max()),  2)

    api_stats = {
        'total_hits':    total,
        'success_count': success,
        'failed_count':  failed,
        'success_rate':  rate,
        'avg_response':  avg_resp,
        'min_response':  min_resp,
        'max_response':  max_resp,
    }

    records = json.loads(filtered.head(2000).to_json(orient='records'))
    return records, filtered.columns.tolist(), api_stats


def create_api_charts(df, detected, vendor_stats=None):
    """Create Plotly charts for API dashboard."""
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )

    # ── Overall success/fail donut ───────────────────────────────
    summary = build_api_dashboard_summary(df, detected)
    if summary['total_hits'] > 0:
        fig = px.pie(
            names=['Success', 'Failed'],
            values=[summary['success_count'], summary['failed_count']],
            hole=0.6,
            color_discrete_map={'Success': '#22c55e', 'Failed': '#ef4444'},
            title='Overall API Status',
        )
        fig.update_layout(**cfg)
        fig.update_traces(textfont_color='white')
        charts['status_donut'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    # ── Vendor hit distribution pie ──────────────────────────────
    if vendor_stats and len(vendor_stats) > 0:
        names  = [v['vendor']     for v in vendor_stats[:10]]
        values = [v['total_hits'] for v in vendor_stats[:10]]
        if sum(values) > 0:
            fig2 = px.pie(names=names, values=values, hole=0.45,
                          title='API Hits by Vendor')
            fig2.update_layout(**cfg)
            fig2.update_traces(textfont_color='white')
            charts['vendor_pie'] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)

        # ── Vendor success vs fail bar ───────────────────────────
        top_vendors = vendor_stats[:10]
        if top_vendors:
            vnames = [v['vendor'] for v in top_vendors]
            fig3 = px.bar(
                x=vnames * 2,
                y=[v['success_count'] for v in top_vendors] +
                  [v['failed_count']  for v in top_vendors],
                color=['Success'] * len(top_vendors) + ['Failed'] * len(top_vendors),
                barmode='group',
                color_discrete_map={'Success': '#22c55e', 'Failed': '#ef4444'},
                labels={'x': 'Vendor', 'y': 'Count', 'color': 'Status'},
                title='Success vs Failed by Vendor',
            )
            fig3.update_layout(**cfg)
            charts['vendor_bar'] = json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder)

    # ── Hourly trend ─────────────────────────────────────────────
    date_col   = detected.get('created_at')
    status_col = detected.get('status')

    if date_col and date_col in df.columns and not df.empty:
        try:
            df_t = df.copy()
            df_t['_dt'] = pd.to_datetime(df_t[date_col], errors='coerce')
            df_t = df_t.dropna(subset=['_dt'])

            if len(df_t) > 0:
                df_t['_hour'] = df_t['_dt'].dt.floor('h')
                hourly = df_t.groupby('_hour').size().reset_index(name='count')
                hourly['_hour_str'] = hourly['_hour'].dt.strftime('%H:%M')

                fig4 = px.line(hourly, x='_hour_str', y='count',
                               title='API Hits Over Time',
                               labels={'_hour_str': 'Hour', 'count': 'API Calls'})
                fig4.update_traces(
                    line_color='#3b82f6', line_width=2,
                    fill='tozeroy', fillcolor='rgba(59,130,246,0.1)',
                )
                fig4.update_layout(**cfg)
                charts['hourly_trend'] = json.dumps(fig4, cls=plotly.utils.PlotlyJSONEncoder)

                # ── Success/Fail trend ───────────────────────────
                if status_col and status_col in df_t.columns:
                    df_t['_success'] = df_t[status_col].apply(lambda x: is_api_success(x))
                    trend_data = df_t.groupby(['_hour', '_success']).size().reset_index(name='count')
                    trend_data['Status'] = trend_data['_success'].map(
                        {True: 'Success', False: 'Failed'})
                    trend_data['_hour_str'] = trend_data['_hour'].dt.strftime('%H:%M')

                    fig5 = px.line(
                        trend_data, x='_hour_str', y='count', color='Status',
                        color_discrete_map={'Success': '#22c55e', 'Failed': '#ef4444'},
                        title='Success vs Failed Trend',
                        labels={'_hour_str': 'Hour', 'count': 'Count'},
                    )
                    fig5.update_layout(**cfg)
                    charts['status_trend'] = json.dumps(fig5, cls=plotly.utils.PlotlyJSONEncoder)

        except Exception as e:
            logger.warning(f"[API-CHARTS] Time chart error: {e}")

    return charts


def create_api_detail_charts(records, detected, api_name):
    """Create charts for the API detail page."""
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans', font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )

    if not records:
        return charts

    rec_df     = pd.DataFrame(records)
    status_col = detected.get('status')
    resp_col   = detected.get('response_time')
    date_col   = detected.get('created_at')

    # Status distribution pie
    if status_col and status_col in rec_df.columns:
        status_counts = rec_df[status_col].value_counts()
        if not status_counts.empty:
            fig = px.pie(
                names=status_counts.index, values=status_counts.values,
                hole=0.5, title=f'{api_name} — Status Distribution',
                color_discrete_sequence=['#22c55e', '#ef4444', '#f59e0b', '#3b82f6'],
            )
            fig.update_layout(**cfg)
            fig.update_traces(textfont_color='white')
            charts['api_status_pie'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    # Response time histogram
    if resp_col and resp_col in rec_df.columns:
        vals = pd.to_numeric(rec_df[resp_col], errors='coerce').dropna()
        if len(vals) > 1:
            fig2 = px.histogram(
                x=vals, nbins=30,
                title='Response Time Distribution (ms)',
                labels={'x': 'Response Time (ms)', 'y': 'Count'},
                color_discrete_sequence=['#3b82f6'],
            )
            fig2.update_layout(**cfg)
            charts['response_hist'] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)

    # Activity timeline
    if date_col and date_col in rec_df.columns:
        try:
            rec_df2 = rec_df.copy()
            rec_df2['_dt'] = pd.to_datetime(rec_df2[date_col], errors='coerce')
            rec_df2 = rec_df2.dropna(subset=['_dt'])
            if len(rec_df2) > 0:
                rec_df2['_min'] = rec_df2['_dt'].dt.floor('T')
                timeline = rec_df2.groupby('_min').size().reset_index(name='count')
                timeline['_min_str'] = timeline['_min'].dt.strftime('%H:%M')
                fig3 = px.line(
                    timeline, x='_min_str', y='count',
                    title='Activity Timeline',
                    labels={'_min_str': 'Time', 'count': 'Calls'},
                )
                fig3.update_traces(line_color='#8b5cf6', line_width=2)
                fig3.update_layout(**cfg)
                charts['activity_timeline'] = json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[API-DETAIL-CHART] Timeline error: {e}")

    # Success vs Failed over time
    if status_col and status_col in rec_df.columns and date_col and date_col in rec_df.columns:
        try:
            rec_df3 = rec_df.copy()
            rec_df3['_dt'] = pd.to_datetime(rec_df3[date_col], errors='coerce')
            rec_df3 = rec_df3.dropna(subset=['_dt'])
            if len(rec_df3) > 0:
                rec_df3['_hour'] = rec_df3['_dt'].dt.floor('h')
                rec_df3['_success'] = rec_df3[status_col].apply(lambda x: is_api_success(x))
                grp = rec_df3.groupby(['_hour', '_success']).size().reset_index(name='count')
                grp['Status'] = grp['_success'].map({True: 'Success', False: 'Failed'})
                grp['_hour_str'] = grp['_hour'].dt.strftime('%H:%M')
                fig4 = px.bar(
                    grp, x='_hour_str', y='count', color='Status', barmode='stack',
                    color_discrete_map={'Success': '#22c55e', 'Failed': '#ef4444'},
                    title='Success vs Failed Over Time',
                    labels={'_hour_str': 'Hour', 'count': 'Calls'},
                )
                fig4.update_layout(**cfg)
                charts['success_fail_trend'] = json.dumps(fig4, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[API-DETAIL-CHART] S/F trend error: {e}")

    return charts

# ══════════════════════════════════════════════════════════════════════
#  GLOBAL ERROR HANDLER
# ══════════════════════════════════════════════════════════════════════

@app.errorhandler(Exception)
def handle_exception(e):
    logger.error(f"[GLOBAL-ERROR] {type(e).__name__}: {e}")
    logger.error(traceback.format_exc())
    if request.is_json or request.path.startswith('/api/'):
        return jsonify({'error': str(e), 'type': type(e).__name__, 'path': request.path}), 500
    return f"<h1>Internal Server Error</h1><pre>{traceback.format_exc()}</pre>", 500


@app.before_request
def log_request_info():
    logger.debug(f"[REQUEST] {request.method} {request.path} from {request.remote_addr}")


@app.before_request
def ensure_employee_db_loaded():
    global employee_db
    if request.endpoint == 'static':
        return
    if employee_db.empty:
        logger.warning("[SAFETY] ⚠️  Employee DB empty — reloading...")
        try:
            load_employee_db_from_url(EMPLOYEE_CSV_URL)
        except Exception as e:
            logger.error(f"[SAFETY] ❌ {e}")

# ══════════════════════════════════════════════════════════════════════
#  DEBUG / HEALTH CHECK
# ══════════════════════════════════════════════════════════════════════

@app.route('/_health')
def health_check():
    return jsonify({
        'status': 'ok',
        'employee_db_loaded': not employee_db.empty,
        'employee_count': len(employee_db),
        'cache_keys': list(_cache.keys()),
        'cache_sizes': {k: len(v['df']) for k, v in _cache.items()},
        'timestamp': datetime.now().isoformat(),
    })


@app.route('/_reload-employees')
def reload_employees():
    global employee_db
    try:
        success = load_employee_db_from_url(EMPLOYEE_CSV_URL)
        return jsonify({
            'success': success,
            'employee_count': len(employee_db),
            'columns': employee_db.columns.tolist() if not employee_db.empty else [],
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/_acm-debug')
@login_required
def acm_debug():
    df = load_data('acm_data')
    if df.empty:
        return jsonify({'error': 'ACM CSV is empty or failed to load'})
    return jsonify({
        'rows': len(df),
        'columns': df.columns.tolist(),
        'detected': {
            'date':        _find_acm_date_col(df),
            'name':        _find_acm_col(df, 'Name of ACM', 'name_of_acm', 'acm_name', 'name'),
            'visits':      _find_acm_col(df, 'No of visit done', 'no_of_visit_done', 'visits_done'),
            'cases_amt':   _find_acm_col(df, 'No of case in which amount', 'cases_amount'),
            'cases_shift': _find_acm_col(df, 'No of case shift', 'no_of_case_shift', 'cases_shift'),
            'amount':      _find_acm_col(df, 'Total Amount collected', 'amount_collected'),
            'rollback':    _find_acm_col(df, '% Roll back', 'roll_back_pct'),
        },
        'sample': df.head(5).to_dict(orient='records'),
    })


@app.route('/_api-logs-debug')
@login_required
def api_logs_debug():
    """Debug endpoint to verify API logs column detection."""
    df = load_data('api_logs')
    if df.empty:
        return jsonify({'error': 'API logs CSV is empty or failed to load'})
    detected = detect_api_log_columns(df)
    return jsonify({
        'rows':     len(df),
        'columns':  df.columns.tolist(),
        'detected': detected,
        'sample':   df.head(5).to_dict(orient='records'),
        'summary':  build_api_dashboard_summary(df, detected),
    })

# ══════════════════════════════════════════════════════════════════════
#  AUTH ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            data = request.get_json() if request.is_json else request.form
            emp_code = str(data.get('emp_code', '')).strip()
            if not emp_code:
                return jsonify({'error': 'Employee code required'}), 400

            emp_data = find_employee(emp_code)
            if not emp_data:
                return jsonify({'error': 'Employee not found'}), 404

            email = get_employee_email(emp_data)
            if not email:
                return jsonify({'error': 'Email not found in employee record'}), 400

            otp = generate_otp()
            otp_store[emp_code] = {
                'otp': otp, 'email': email,
                'expiry': datetime.now() + timedelta(minutes=OTP_VALIDITY_MINUTES),
                'attempts': 0, 'emp_data': emp_data,
            }

            if send_otp_email(email, otp, get_employee_name(emp_data)):
                return jsonify({'success': True, 'message': f'OTP sent to {email}', 'emp_code': emp_code}), 200
            del otp_store[emp_code]
            return jsonify({'error': 'Failed to send OTP'}), 500
        except Exception as e:
            return jsonify({'error': f'Server error: {str(e)}'}), 500

    return render_template('login.html')


@app.route('/verify-otp', methods=['POST'])
def verify_otp():
    data     = request.get_json()
    emp_code = str(data.get('emp_code', '')).strip()
    otp      = str(data.get('otp', '')).strip()

    if emp_code not in otp_store:
        return jsonify({'error': 'OTP expired or invalid'}), 400

    otp_data = otp_store[emp_code]
    if datetime.now() > otp_data['expiry']:
        del otp_store[emp_code]
        return jsonify({'error': 'OTP expired'}), 400
    if otp_data['attempts'] >= MAX_OTP_ATTEMPTS:
        del otp_store[emp_code]
        return jsonify({'error': 'Too many attempts'}), 400
    if otp != otp_data['otp']:
        otp_data['attempts'] += 1
        return jsonify({'error': 'Invalid OTP'}), 400

    emp_data   = otp_data['emp_data']
    department = get_employee_department(emp_data)
    is_admin   = (department == 'information_technology')

    session['employee'] = {
        'code':        emp_code,
        'name':        get_employee_name(emp_data),
        'email':       otp_data['email'],
        'department':  department,
        'designation': get_employee_designation(emp_data),
        'is_admin':    is_admin,
        'login_time':  datetime.now().isoformat(),
    }
    del otp_store[emp_code]

    if is_admin:
        redirect_url = url_for('admin_dashboard')
    elif department == 'two_wheeler':
        redirect_url = url_for('two_home')
    elif department == 'msme':
        redirect_url = url_for('msme_home')
    else:
        redirect_url = url_for('collection_home')

    return jsonify({'success': True, 'message': 'Login successful', 'redirect': redirect_url}), 200


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ══════════════════════════════════════════════════════════════════════
#  MAIN PAGES
# ══════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    if 'employee' in session:
        dept = session['employee'].get('department', '')
        if dept == 'information_technology':
            return redirect(url_for('admin_dashboard'))
        elif dept == 'two_wheeler':
            return redirect(url_for('two_home'))
        elif dept == 'msme':
            return redirect(url_for('msme_home'))
        else:
            return redirect(url_for('collection_home'))
    return redirect(url_for('login'))


@app.route('/collection/home')
@login_required
@department_required('collection')
def collection_home():
    emp = session.get('employee', {})
    return render_template('home.html',
        employee_name=emp.get('name', ''),
        employee_code=emp.get('code', ''),
        designation=emp.get('designation', ''),
        department=emp['department'],
        current_date=datetime.now().strftime('%B %d, %Y'),
        department_reports=DEPARTMENT_REPORTS.get('collection', {}),
    )


@app.route('/two-wheeler/home')
@login_required
@department_required('two_wheeler')
def two_home():
    emp = session.get('employee', {})
    merged, stock_df, customer_df, join_info = load_two_wheeler_merged()
    working_df    = merged if not merged.empty else stock_df
    detected_cols = tw_detect_columns(working_df)
    kpis          = tw_build_kpis(merged, stock_df, customer_df, detected_cols)
    charts        = tw_create_charts(merged, stock_df, customer_df, detected_cols)
    columns       = working_df.columns.tolist() if not working_df.empty else []
    data          = json.loads(working_df.head(MAX_TABLE_ROWS).to_json(orient='records'))

    return render_template('two_home.html',
        module_name='🏍️ Employee Performance Dashboard',
        employee_name=emp.get('name', ''),
        current_date=datetime.now().strftime('%B %d, %Y'),
        join_info=join_info, detected_cols=detected_cols,
        kpis=kpis, charts=charts, columns=columns, data=data,
        total_rows=len(working_df), displayed_rows=len(data),
        back_url=get_back_url(),
    )


@app.route('/msme/home')
@login_required
@department_required('msme')
def msme_home():
    emp = session.get('employee', {})
    return render_template('msme_home.html',
        employee_name=emp.get('name', ''),
        employee_code=emp.get('code', ''),
        designation=emp.get('designation', ''),
        department=emp['department'],
        current_date=datetime.now().strftime('%B %d, %Y'),
        department_reports=DEPARTMENT_REPORTS.get('msme', {}),
    )


@app.route('/home')
@login_required
def home():
    emp  = session['employee']
    dept = emp.get('department', '')
    if emp.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    elif dept == 'two_wheeler':
        return redirect(url_for('two_home'))
    elif dept == 'msme':
        return redirect(url_for('msme_home'))
    else:
        return redirect(url_for('collection_home'))


@app.route('/admin')
@login_required
def admin_dashboard():
    emp = session['employee']
    if not emp.get('is_admin'):
        dept = emp.get('department', '')
        if dept == 'two_wheeler':
            return redirect(url_for('two_home'))
        elif dept == 'msme':
            return redirect(url_for('msme_home'))
        else:
            return redirect(url_for('collection_home'))
    return render_template('admin_dashboard.html',
        employee_name=emp['name'],
        employee_code=emp['code'],
        designation=emp['designation'],
        department=emp['department'],
        is_admin=True,
        department_reports=DEPARTMENT_REPORTS,
    )

# ══════════════════════════════════════════════════════════════════════
#  COLLECTION ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/collection/writeoff')
@login_required
@department_required('collection')
def collection_writeoff():
    return render_report('collection_writeoff', '💰 Writeoff Intelligence')


BUCKET_MAP = {
    '0':      ('collection_bucket_0',      '✅ 0 Bucket'),
    '0-30':   ('collection_bucket_0_30',   '📅 0–30 Days Bucket'),
    '30-60':  ('collection_bucket_30_60',  '⚠️ 30–60 Days Bucket'),
    '60-90':  ('collection_bucket_60_90',  '🔔 60–90 Days Bucket'),
    '90-365': ('collection_bucket_90_365', '🚨 90–365 Days Bucket'),
    'all':    ('collection_bucket_all',    '📊 All Buckets Combined'),
}


@app.route('/collection/bucket/<bucket>')
@login_required
@department_required('collection')
def collection_bucket(bucket):
    if bucket not in BUCKET_MAP:
        return "Invalid bucket", 404
    key, name = BUCKET_MAP[bucket]
    return render_report(key, name)


@app.route('/collection/visit-report')
@login_required
@department_required('collection')
def collection_visit():
    return render_visit('today')


@app.route('/collection/visit-report/monthly')
@login_required
@department_required('collection')
def collection_visit_monthly():
    return render_visit('monthly')


@app.route('/collection/visit-report/products')
@login_required
@department_required('collection')
def collection_visit_products():
    return render_visit_products()

# ══════════════════════════════════════════════════════════════════════
#  A.H. REPORT ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/collection/ah-report')
@login_required
@department_required('collection')
def ah_report():
    emp       = session.get('employee', {})
    show_all  = request.args.get('show_all', '0') == '1'
    date_from = request.args.get('date_from', '').strip()
    date_to   = request.args.get('date_to', '').strip()
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')

    if show_all:
        date_from = ''
        date_to   = ''
    elif not date_from and not date_to:
        date_from = yesterday
        date_to   = yesterday

    logger.info(f"[AH-ROUTE] date_from={date_from!r} date_to={date_to!r} show_all={show_all}")

    report_data = build_ah_report_data(date_from=date_from, date_to=date_to)
    charts      = create_ah_charts(report_data['bucket_rows'], report_data['acm_table'])

    return render_template('ah_report.html',
        module_name='📋 Overall A.H. Report',
        module_key='ah_report',
        employee_name=emp.get('name', ''),
        employee_code=emp.get('code', ''),
        designation=emp.get('designation', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
        yesterday=yesterday,
        date_from=date_from, date_to=date_to, show_all=show_all,
        filter_info=report_data['filter_info'],
        date_col=report_data['date_col'],
        available_dates=report_data['available_dates'],
        kpis=report_data['kpis'],
        bucket_rows=report_data['bucket_rows'],
        totals=report_data['totals'],
        team_metrics=report_data['team_metrics'],
        acm_table=report_data['acm_table'],
        acm_totals=report_data['acm_totals'],
        raw_columns=report_data['raw_columns'],
        raw_data=report_data['raw_data'],
        charts=charts,
    )


@app.route('/api/ah-report/filter')
@login_required
@department_required('collection')
def api_ah_report_filter():
    show_all  = request.args.get('show_all', '0') == '1'
    date_from = '' if show_all else request.args.get('date_from', '').strip()
    date_to   = '' if show_all else request.args.get('date_to', '').strip()

    report_data = build_ah_report_data(date_from=date_from, date_to=date_to)
    charts      = create_ah_charts(report_data['bucket_rows'], report_data['acm_table'])

    return jsonify({
        'success': True,
        'filter_info': report_data['filter_info'],
        'kpis': report_data['kpis'],
        'bucket_rows': report_data['bucket_rows'],
        'totals': report_data['totals'],
        'team_metrics': report_data['team_metrics'],
        'acm_table': report_data['acm_table'],
        'acm_totals': report_data['acm_totals'],
        'raw_data': report_data['raw_data'][:500],
        'charts': charts,
    })


@app.route('/api/ah-report/yesterday')
@login_required
@department_required('collection')
def api_ah_report_yesterday():
    yesterday   = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    report_data = build_ah_report_data(yesterday, yesterday)
    charts      = create_ah_charts(report_data['bucket_rows'], report_data['acm_table'])
    return jsonify({
        'success': True, 'date': yesterday,
        'filter_info': report_data['filter_info'],
        'kpis': report_data['kpis'],
        'bucket_rows': report_data['bucket_rows'],
        'totals': report_data['totals'],
        'team_metrics': report_data['team_metrics'],
        'acm_table': report_data['acm_table'],
        'acm_totals': report_data['acm_totals'],
        'charts': charts,
    })


@app.route('/api/ah-report/today')
@login_required
@department_required('collection')
def api_ah_report_today():
    today       = datetime.now().strftime('%Y-%m-%d')
    report_data = build_ah_report_data(today, today)
    charts      = create_ah_charts(report_data['bucket_rows'], report_data['acm_table'])
    return jsonify({
        'success': True, 'date': today,
        'filter_info': report_data['filter_info'],
        'kpis': report_data['kpis'],
        'bucket_rows': report_data['bucket_rows'],
        'totals': report_data['totals'],
        'team_metrics': report_data['team_metrics'],
        'acm_table': report_data['acm_table'],
        'acm_totals': report_data['acm_totals'],
        'charts': charts,
    })


@app.route('/download/ah-report')
@login_required
@department_required('collection')
def download_ah_report():
    show_all  = request.args.get('show_all', '0') == '1'
    date_from = '' if show_all else request.args.get('date_from', '').strip()
    date_to   = '' if show_all else request.args.get('date_to', '').strip()

    report_data = build_ah_report_data(date_from=date_from, date_to=date_to)

    out = BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        if report_data['raw_data']:
            pd.DataFrame(report_data['raw_data']).to_excel(writer, sheet_name='Raw Data', index=False)
        if report_data['bucket_rows']:
            pd.DataFrame(report_data['bucket_rows']).to_excel(writer, sheet_name='Bucket Wise', index=False)
        if report_data['acm_table']:
            acm_df     = pd.DataFrame(report_data['acm_table'])
            totals_row = report_data['acm_totals']
            totals_df  = pd.DataFrame([{
                'name':          f"TOTAL ({totals_row.get('acm_count', 0)} ACMs)",
                'visits':        totals_row.get('visits', 0),
                'cases_amount':  totals_row.get('cases_amount', 0),
                'cases_shift':   totals_row.get('cases_shift', 0),
                'amount':        totals_row.get('amount', 0),
                'roll_back_pct': totals_row.get('roll_back_pct', 0),
            }])
            pd.concat([acm_df, totals_df], ignore_index=True).to_excel(
                writer, sheet_name='ACM Wise', index=False)
        if report_data['team_metrics']:
            pd.DataFrame([report_data['team_metrics']]).to_excel(
                writer, sheet_name='Team Metrics', index=False)
        fi = report_data['filter_info']
        pd.DataFrame([{
            'Date From':     fi.get('date_from', '') or 'ALL',
            'Date To':       fi.get('date_to', '') or 'ALL',
            'Filtered Rows': fi.get('filtered_rows', 0),
            'Original Rows': fi.get('original_rows', 0),
            'Date Column':   fi.get('date_col', ''),
        }]).to_excel(writer, sheet_name='Filter Info', index=False)

    out.seek(0)
    label = 'all' if show_all else (date_from or 'filtered')
    fname = f"ah_report_{label}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(out, download_name=fname, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# ══════════════════════════════════════════════════════════════════════
#  LEGACY COLLECTION ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/visit-report')
@login_required
@department_required('collection')
def visit_report_legacy():
    return render_visit('today')


@app.route('/visit-report/monthly')
@login_required
@department_required('collection')
def visit_report_monthly_legacy():
    return render_visit('monthly')


@app.route('/visit-report/products')
@login_required
@department_required('collection')
def visit_report_products_legacy():
    return render_visit_products()


@app.route('/writeoff')
@login_required
@department_required('collection')
def writeoff_legacy():
    return render_report('collection_writeoff', '💰 Writeoff Intelligence')


@app.route('/bucket/<bucket>')
@login_required
@department_required('collection')
def bucket_legacy(bucket):
    if bucket not in BUCKET_MAP:
        return "Invalid bucket", 404
    key, name = BUCKET_MAP[bucket]
    return render_report(key, name)

# ══════════════════════════════════════════════════════════════════════
#  TWO WHEELER ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/two-wheeler/dashboard')
@login_required
@department_required('two_wheeler')
def two_wheeler_dashboard():
    emp = session.get('employee', {})
    merged, stock_df, customer_df, join_info = load_two_wheeler_merged()
    working_df    = merged if not merged.empty else stock_df
    detected_cols = tw_detect_columns(working_df)
    kpis          = tw_build_kpis(merged, stock_df, customer_df, detected_cols)
    charts        = tw_create_charts(merged, stock_df, customer_df, detected_cols)
    columns       = working_df.columns.tolist() if not working_df.empty else []
    data          = json.loads(working_df.head(MAX_TABLE_ROWS).to_json(orient='records'))

    return render_template('two_home.html',
        module_name='🏍️ Two Wheeler Dashboard',
        kpis=kpis, charts=charts, columns=columns, data=data,
        join_info=join_info, detected_cols=detected_cols,
        total_rows=len(working_df), displayed_rows=len(data),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


@app.route('/two-wheeler/stock')
@login_required
@department_required('two_wheeler')
def two_wheeler_stock():
    emp  = session.get('employee', {})
    df   = load_data('two_wheeler_stock')
    data = json.loads(df.head(MAX_TABLE_ROWS).to_json(orient='records'))
    return render_template('two_home.html',
        module_name='📦 Stock Register', table_type='stock',
        columns=df.columns.tolist() if not df.empty else [],
        data=data, total_rows=len(df), displayed_rows=len(data),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


@app.route('/two-wheeler/customers')
@login_required
@department_required('two_wheeler')
def two_wheeler_customers():
    emp  = session.get('employee', {})
    df   = load_data('two_wheeler_customer')
    data = json.loads(df.head(MAX_TABLE_ROWS).to_json(orient='records'))
    return render_template('two_home.html',
        module_name='👥 Customer Records', table_type='customer',
        columns=df.columns.tolist() if not df.empty else [],
        data=data, total_rows=len(df), displayed_rows=len(data),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


@app.route('/two-wheeler/professional')
@login_required
@department_required('two_wheeler')
def two_wheeler_professional():
    emp = session.get('employee', {})
    df  = load_data('two_wheeler_professional')

    if df.empty:
        return render_template('professional_dashboard.html',
            module_name='📊 Professional Products Analytics',
            employee_name=emp.get('name', ''), is_admin=emp.get('is_admin', False),
            back_url=get_back_url(), current_date=datetime.now().strftime('%B %d, %Y'),
            detected_cols={}, kpis_by_product={}, product_types=[], charts={},
            data=[], columns=[], total_rows=0, displayed_rows=0, date_min='', date_max='',
        )

    detected_cols    = detect_professional_columns(df)
    prof_col         = detected_cols.get('professional_type')
    date_col         = detected_cols.get('date')
    product_types    = get_unique_product_types(df, prof_col) if prof_col else []
    amount_col       = detected_cols.get('amount')
    status_col       = detected_cols.get('status')
    kpis_by_product  = build_product_wise_kpis(df, prof_col, amount_col, status_col)
    kpis_by_product  = json.loads(json.dumps(kpis_by_product, default=int))
    charts           = create_product_charts(df, prof_col, amount_col, status_col, date_col)
    data             = json.loads(df.head(MAX_TABLE_ROWS).to_json(orient='records'))
    columns          = df.columns.tolist()
    date_min = date_max = ''
    if date_col and date_col in df.columns:
        dates = df[date_col].astype(str).replace('', pd.NA).dropna().tolist()
        dates_sorted = sorted([d for d in dates if d and d != 'nan'])
        if dates_sorted:
            date_min = dates_sorted[0]
            date_max = dates_sorted[-1]

    return render_template('professional_dashboard.html',
        module_name='📊 Professional Products Analytics',
        employee_name=emp.get('name', ''), employee_code=emp.get('code', ''),
        designation=emp.get('designation', ''), is_admin=emp.get('is_admin', False),
        back_url=get_back_url(), current_date=datetime.now().strftime('%B %d, %Y'),
        detected_cols=detected_cols, kpis_by_product=kpis_by_product,
        product_types=product_types, product_config=PRODUCT_TYPE_CONFIG,
        charts=charts, data=data, columns=columns,
        total_rows=int(len(df)), displayed_rows=int(len(data)),
        date_min=date_min, date_max=date_max,
    )


@app.route('/api/two-wheeler/search')
@login_required
@department_required('two_wheeler')
def tw_search():
    query = request.args.get('q', '').strip().lower()
    limit = int(request.args.get('limit', 100))
    if not query or len(query) < 2:
        return jsonify({'results': [], 'count': 0, 'query': query})

    merged, stock_df, _, _ = load_two_wheeler_merged()
    df = merged if not merged.empty else stock_df
    if df.empty:
        return jsonify({'results': [], 'count': 0})

    mask = pd.Series([False] * len(df), index=df.index)
    for col in df.columns:
        try:
            mask |= df[col].astype(str).str.lower().str.contains(query, na=False, regex=False)
        except Exception:
            continue

    results_df = df[mask].head(limit)
    return jsonify({
        'results': results_df.to_dict(orient='records'),
        'count': int(mask.sum()),
        'columns': df.columns.tolist(),
        'query': query,
    })


@app.route('/api/two-wheeler/professional-stats')
@login_required
@department_required('two_wheeler')
def tw_professional_stats():
    date_from = request.args.get('date_from', '').strip()
    date_to   = request.args.get('date_to', '').strip()

    df = load_data('two_wheeler_professional')
    if df.empty:
        return jsonify({'kpis_by_product': {}, 'count': 0})

    detected_cols = detect_professional_columns(df)
    prof_col   = detected_cols.get('professional_type')
    date_col   = detected_cols.get('date')
    amount_col = detected_cols.get('amount')
    status_col = detected_cols.get('status')
    filtered_df = df.copy()

    if date_col and date_col in filtered_df.columns and (date_from or date_to):
        try:
            date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    filtered_df = filtered_df[date_series >= df_from]
                    date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    filtered_df = filtered_df[date_series <= df_to]
        except Exception as e:
            logger.warning(f"[STATS] Date filter failed: {e}")

    kpis_by_product = build_product_wise_kpis(filtered_df, prof_col, amount_col, status_col)
    kpis_by_product = json.loads(json.dumps(kpis_by_product, default=int))

    return jsonify({
        'kpis_by_product': kpis_by_product,
        'count': int(len(filtered_df)),
        'data': json.loads(filtered_df.head(MAX_TABLE_ROWS).to_json(orient='records')),
    })


@app.route('/api/two-wheeler/refresh')
@login_required
@department_required('two_wheeler')
def tw_refresh_cache():
    cleared = []
    for key in ('two_wheeler_stock', 'two_wheeler_customer'):
        if key in _cache:
            del _cache[key]
            cleared.append(key)
    return jsonify({'success': True, 'cleared': cleared,
                    'message': 'Cache cleared — data will refresh on next load'})


@app.route('/api/two-wheeler/professional-drill')
@login_required
@department_required('two_wheeler')
def tw_professional_drill():
    product_type = request.args.get('type', '').strip()
    date_from    = request.args.get('date_from', '').strip()
    date_to      = request.args.get('date_to', '').strip()

    df = load_data('two_wheeler_professional')
    if df.empty:
        return jsonify({'data': [], 'count': 0})

    detected_cols = detect_professional_columns(df)
    prof_col      = detected_cols.get('professional_type')
    date_col      = detected_cols.get('date')
    filtered_df   = df.copy()

    if product_type and product_type != 'ALL' and prof_col and prof_col in filtered_df.columns:
        filtered_df = filtered_df[filtered_df[prof_col].astype(str).str.strip() == product_type]

    if date_col and date_col in filtered_df.columns and (date_from or date_to):
        try:
            date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    filtered_df = filtered_df[date_series >= df_from]
                    date_series = pd.to_datetime(filtered_df[date_col], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    filtered_df = filtered_df[date_series <= df_to]
        except Exception as e:
            logger.warning(f"[DRILL] Date filter failed: {e}")

    return jsonify({
        'data': json.loads(filtered_df.head(2000).to_json(orient='records')),
        'count': int(len(filtered_df)),
        'columns': filtered_df.columns.tolist(),
        'date_col': date_col,
    })


@app.route('/download/two-wheeler/<source>')
@login_required
@department_required('two_wheeler')
def tw_download(source):
    if source == 'stock':
        df, filename = load_data('two_wheeler_stock'), 'tw_stock'
    elif source == 'customer':
        df, filename = load_data('two_wheeler_customer'), 'tw_customers'
    elif source == 'merged':
        merged, *_ = load_two_wheeler_merged()
        df, filename = merged, 'tw_merged'
    else:
        return 'Unknown source', 404

    if df.empty:
        return 'No data available', 404

    out = BytesIO()
    df.to_excel(out, index=False, engine='openpyxl')
    out.seek(0)
    fname = f"{filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(out, download_name=fname, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/download/two-wheeler/professional/<product_type>')
@login_required
@department_required('two_wheeler')
def download_professional_product(product_type):
    df = load_data('two_wheeler_professional')
    if df.empty:
        return 'No data available', 404

    detected_cols = detect_professional_columns(df)
    prof_col      = detected_cols.get('professional_type')
    df_filtered   = df[df[prof_col].astype(str).str.strip() == product_type] if prof_col else df

    if df_filtered.empty:
        return 'No data for this product type', 404

    out = BytesIO()
    df_filtered.to_excel(out, index=False, engine='openpyxl')
    out.seek(0)
    safe_name = product_type.replace(' ', '_').lower()
    fname     = f"tw_professional_{safe_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(out, download_name=fname, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# ══════════════════════════════════════════════════════════════════════
#  MSME ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/msme/performance')
@login_required
@department_required('msme')
def msme_performance():
    return render_report('msme_performance', '📊 Performance Metrics')


@app.route('/msme/loans')
@login_required
@department_required('msme')
def msme_loans():
    return render_report('msme_loans', '💰 Loan Portfolio')

# ══════════════════════════════════════════════════════════════════════
#  GENERIC DOWNLOAD
# ══════════════════════════════════════════════════════════════════════

@app.route('/download/<module_key>')
@login_required
def download(module_key):
    key_map    = {'visit': 'collection_visit'}
    module_key = key_map.get(module_key, module_key)
    if module_key not in CSV_URLS:
        return 'Unknown module', 404

    df = load_data(module_key)
    if df.empty:
        return 'No data available', 404

    out = BytesIO()
    df.to_excel(out, index=False, engine='openpyxl')
    out.seek(0)
    filename = f"{module_key}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(out, download_name=filename, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# ══════════════════════════════════════════════════════════════════════
#  API LOGS ROUTES
# ══════════════════════════════════════════════════════════════════════

@app.route('/api-logs')
@login_required
def api_logs_dashboard():
    """Main API Logs Dashboard."""
    try:
        emp       = session.get('employee', {})
        today     = datetime.now().strftime('%Y-%m-%d')
        date_from = request.args.get('date_from', '').strip()
        date_to   = request.args.get('date_to',   '').strip()
        show_all  = request.args.get('show_all',  '0') == '1'

        df, detected = load_api_logs(date_from, date_to)

        summary      = build_api_dashboard_summary(df, detected)
        vendor_stats = build_vendor_stats(df, detected)
        charts       = create_api_charts(df, detected, vendor_stats)

        # Ensure all values are JSON-safe primitives
        summary = {
            'total_hits':        int(summary.get('total_hits', 0)),
            'success_count':     int(summary.get('success_count', 0)),
            'failed_count':      int(summary.get('failed_count', 0)),
            'success_rate':      float(summary.get('success_rate', 0)),
            'total_vendors':     int(summary.get('total_vendors', 0)),
            'total_apis':        int(summary.get('total_apis', 0)),
            'avg_response_time': float(summary.get('avg_response_time', 0)),
        }

        return render_template('api_logs_dashboard.html',
            employee_name = emp.get('name', 'User'),
            current_date  = datetime.now().strftime('%B %d, %Y'),
            today         = today,
            date_from     = date_from,
            date_to       = date_to,
            show_all      = show_all,
            summary       = summary,
            vendor_stats  = vendor_stats or [],
            charts        = charts or {},
            detected      = detected or {},
            total_rows    = int(len(df)),
        )
    except Exception as e:
        logger.error(f"[API-LOGS-ROUTE] CRASH: {e}")
        logger.error(traceback.format_exc())
        return f"""
        <html><body style="background:#0d1117;color:#fff;padding:40px;font-family:monospace">
        <h1 style="color:#ef4444">⚠️ API Logs Dashboard Error</h1>
        <h3>Error message:</h3>
        <pre style="background:#161b22;padding:20px;border-radius:8px;color:#f87171">{str(e)}</pre>
        <h3>Full traceback:</h3>
        <pre style="background:#161b22;padding:20px;border-radius:8px;color:#fbbf24;font-size:.85rem;white-space:pre-wrap">{traceback.format_exc()}</pre>
        <p><a href="/_api-logs-debug" style="color:#60a5fa;font-size:1rem">🔍 Check CSV debug info</a></p>
        <p><a href="/admin" style="color:#60a5fa">← Back to Admin</a></p>
        </body></html>
        """, 500


@app.route('/api-logs/vendor/<vendor_name>')
@login_required
def api_logs_vendor(vendor_name):
    """Vendor Detail View — API list for a vendor."""
    emp       = session.get('employee', {})
    today     = datetime.now().strftime('%Y-%m-%d')
    date_from = request.args.get('date_from', today).strip()
    date_to   = request.args.get('date_to',   today).strip()
    show_all  = request.args.get('show_all',  '0') == '1'

    if show_all:
        date_from = ''
        date_to   = ''

    df, detected = load_api_logs(date_from, date_to)
    vendor_stats = build_vendor_stats(df, detected)

    # Find this vendor's summary
    vendor_summary = next(
        (v for v in vendor_stats if v['vendor'] == vendor_name),
        {
            'vendor': vendor_name, 'total_hits': 0, 'success_count': 0,
            'failed_count': 0, 'success_rate': 0, 'api_count': 0, 'avg_response': 0,
        }
    )

    api_list, columns = build_vendor_api_list(df, detected, vendor_name)

    # Charts for this vendor only
    vendor_col = detected.get('vendor')
    vendor_df  = df[df[vendor_col].astype(str).str.strip() == vendor_name] \
                 if vendor_col and vendor_col in df.columns else pd.DataFrame()
    charts = create_api_charts(vendor_df, detected)

    return render_template('api_logs_vendor.html',
        module_name    = f'🏢 {vendor_name} — API Analytics',
        vendor_name    = vendor_name,
        vendor_summary = vendor_summary,
        api_list       = api_list,
        columns        = columns,
        charts         = charts,
        detected       = detected,
        employee_name  = emp.get('name', ''),
        is_admin       = emp.get('is_admin', False),
        back_url       = url_for('api_logs_dashboard',
                                  date_from=date_from, date_to=date_to,
                                  show_all='1' if show_all else '0'),
        current_date   = datetime.now().strftime('%B %d, %Y'),
        today          = today,
        date_from      = date_from,
        date_to        = date_to,
        show_all       = show_all,
        total_rows     = len(vendor_df),
    )


@app.route('/api-logs/vendor/<vendor_name>/api/<path:api_name>')
@login_required
def api_logs_api_detail(vendor_name, api_name):
    """API Detail View — All activity for a specific API."""
    emp       = session.get('employee', {})
    today     = datetime.now().strftime('%Y-%m-%d')
    date_from = request.args.get('date_from', today).strip()
    date_to   = request.args.get('date_to',   today).strip()
    show_all  = request.args.get('show_all',  '0') == '1'

    if show_all:
        date_from = ''
        date_to   = ''

    df, detected = load_api_logs(date_from, date_to)
    records, cols, api_stats = build_api_activity(df, detected, vendor_name, api_name)
    charts = create_api_detail_charts(records, detected, api_name)

    return render_template('api_logs_detail.html',
        module_name   = f'🔍 {api_name}',
        vendor_name   = vendor_name,
        api_name      = api_name,
        api_stats     = api_stats,
        records       = records,
        columns       = cols,
        detected      = detected,
        charts        = charts,
        employee_name = emp.get('name', ''),
        is_admin      = emp.get('is_admin', False),
        back_url      = url_for('api_logs_vendor', vendor_name=vendor_name,
                                 date_from=date_from, date_to=date_to,
                                 show_all='1' if show_all else '0'),
        current_date  = datetime.now().strftime('%B %d, %Y'),
        today         = today,
        date_from     = date_from,
        date_to       = date_to,
        show_all      = show_all,
        total_rows    = len(records),
    )


# ── JSON API Endpoints ──────────────────────────────────────────────

@app.route('/api/api-logs/summary')
@login_required
def api_logs_summary_json():
    """JSON: Dashboard summary stats with optional date filter."""
    today     = datetime.now().strftime('%Y-%m-%d')
    date_from = request.args.get('date_from', today).strip()
    date_to   = request.args.get('date_to',   today).strip()
    show_all  = request.args.get('show_all',  '0') == '1'

    if show_all:
        date_from = date_to = ''

    df, detected = load_api_logs(date_from, date_to)
    summary      = build_api_dashboard_summary(df, detected)
    vendor_stats = build_vendor_stats(df, detected)
    charts       = create_api_charts(df, detected, vendor_stats)

    return jsonify({
        'success':      True,
        'summary':      summary,
        'vendor_stats': vendor_stats,
        'charts':       charts,
        'total_rows':   len(df),
        'date_from':    date_from,
        'date_to':      date_to,
    })


@app.route('/api/api-logs/vendor/<vendor_name>/stats')
@login_required
def api_logs_vendor_stats_json(vendor_name):
    """JSON: Per-vendor API stats."""
    today     = datetime.now().strftime('%Y-%m-%d')
    date_from = request.args.get('date_from', today).strip()
    date_to   = request.args.get('date_to',   today).strip()
    show_all  = request.args.get('show_all',  '0') == '1'

    if show_all:
        date_from = date_to = ''

    df, detected  = load_api_logs(date_from, date_to)
    api_list, cols = build_vendor_api_list(df, detected, vendor_name)

    return jsonify({
        'success':     True,
        'vendor_name': vendor_name,
        'api_list':    api_list,
        'columns':     cols,
        'date_from':   date_from,
        'date_to':     date_to,
    })


@app.route('/api/api-logs/refresh')
@login_required
def api_logs_refresh_cache():
    """Clear API logs cache."""
    if 'api_logs' in _cache:
        del _cache['api_logs']
        return jsonify({'success': True, 'message': 'API logs cache cleared'})
    return jsonify({'success': True, 'message': 'No cache to clear'})


@app.route('/download/api-logs')
@login_required
def download_api_logs():
    """Download API logs as multi-sheet Excel."""
    today     = datetime.now().strftime('%Y-%m-%d')
    date_from = request.args.get('date_from', today).strip()
    date_to   = request.args.get('date_to',   today).strip()
    show_all  = request.args.get('show_all',  '0') == '1'
    vendor    = request.args.get('vendor',    '').strip()
    api_name  = request.args.get('api',       '').strip()

    if show_all:
        date_from = date_to = ''

    df, detected = load_api_logs(date_from, date_to)

    # Optional drill-down filters
    vendor_col = detected.get('vendor')
    api_col    = detected.get('api_name')

    if vendor and vendor_col and vendor_col in df.columns:
        df = df[df[vendor_col].astype(str).str.strip() == vendor]
    if api_name and api_col and api_col in df.columns:
        df = df[df[api_col].astype(str).str.strip() == api_name]

    if df.empty:
        return 'No data available for the selected filters', 404

    summary      = build_api_dashboard_summary(df, detected)
    vendor_stats = build_vendor_stats(df, detected)

    out = BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        # Raw logs
        df.to_excel(writer, sheet_name='API Logs', index=False)

        # Summary sheet
        pd.DataFrame([summary]).to_excel(writer, sheet_name='Summary', index=False)

        # Vendor stats
        if vendor_stats:
            pd.DataFrame(vendor_stats).to_excel(writer, sheet_name='Vendor Stats', index=False)

        # Filter info
        pd.DataFrame([{
            'Date From':  date_from or 'ALL',
            'Date To':    date_to   or 'ALL',
            'Vendor':     vendor    or 'ALL',
            'API':        api_name  or 'ALL',
            'Total Rows': len(df),
        }]).to_excel(writer, sheet_name='Filter Info', index=False)

    out.seek(0)
    label = vendor or 'all'
    fname = f"api_logs_{label}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        out, download_name=fname, as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )



@app.route('/_api-vendor-debug')
@login_required
def api_vendor_debug():
    """Debug: show unique vendors in API logs."""
    df = load_data('api_logs')
    if df.empty:
        return jsonify({'error': 'CSV empty'})

    detected = detect_api_log_columns(df)
    vendor_col = detected.get('vendor')
    
    if not vendor_col:
        return jsonify({'error': 'No vendor column detected', 'columns': df.columns.tolist()})

    # Get unique vendors with counts
    vendor_counts = df[vendor_col].astype(str).str.strip().value_counts().to_dict()
    
    # Also check api_name uniqueness
    api_col = detected.get('api_name')
    api_counts = {}
    if api_col:
        api_counts = df[api_col].astype(str).str.strip().value_counts().head(20).to_dict()
    
    return jsonify({
        'total_rows': len(df),
        'vendor_column': vendor_col,
        'unique_vendors_count': df[vendor_col].nunique(),
        'all_vendors_with_counts': vendor_counts,
        'api_column': api_col,
        'top_20_apis_with_counts': api_counts,
        'sample_5_rows': df[[vendor_col, api_col] if api_col else [vendor_col]].head(10).to_dict(orient='records'),
    })
# ══════════════════════════════════════════════════════════════════════
#  RENDER HELPERS
# ══════════════════════════════════════════════════════════════════════

def render_report(module_key, module_name):
    emp        = session.get('employee', {})
    df         = load_data(module_key)
    status_col = find_status_color_column(df)
    bucket_col = find_bucket_column(df)
    kpis       = calculate_kpis(df, status_col)
    graph      = create_pie_chart(kpis)
    columns    = df.columns.tolist() if not df.empty else []
    data       = df.head(MAX_TABLE_ROWS).to_dict(orient='records')

    return render_template('dashboard.html',
        module_name=module_name, module_key=module_key,
        kpis=kpis, columns=columns, data=data, graphJSON=graph,
        status_column=status_col or 'StatusColour',
        bucket_column=bucket_col or 'Buckets',
        total_rows=len(df), displayed_rows=len(data),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


def render_visit(report_type='today'):
    emp         = session.get('employee', {})
    df_full     = load_data('collection_visit')
    status_col  = find_status_column(df_full)
    product_col = find_product_column(df_full)
    today       = datetime.now().strftime('%Y-%m-%d')

    if report_type == 'today':
        date_col = find_date_column(df_full)
        if date_col and date_col in df_full.columns:
            df_view = df_full[df_full[date_col] == today]
        else:
            df_view = df_full
    else:
        df_view = df_full

    visited = int((df_view[status_col].astype(str).str.lower() == 'action').sum()) \
              if status_col and status_col in df_view.columns else 0
    not_visited = int((df_view[status_col].astype(str).str.lower() == 'open').sum()) \
                  if status_col and status_col in df_view.columns else 0

    kpis = {
        'Total': len(df_view),
        'Visited': visited,
        'Not Visited': not_visited,
        'Pending': max(0, len(df_view) - visited - not_visited),
    }

    product_stats = []
    if report_type == 'products':
        amount_col    = find_amount_column(df_full)
        date_col      = find_date_column(df_full)
        product_stats = build_product_stats(df_full, product_col, status_col, amount_col, date_col)

    df_display = df_view.head(MAX_TABLE_ROWS)

    return render_template('visit_report.html',
        module_name='👥 Visit Report', module_key='collection_visit',
        report_type=report_type, kpis=kpis,
        columns=df_view.columns.tolist() if not df_view.empty else [],
        data=df_display.to_dict(orient='records'),
        status_column=status_col or '',
        product_stats=product_stats,
        graphJSON=create_pie_chart(kpis),
        current_date=datetime.now().strftime('%B %d, %Y'),
        total_rows=len(df_view), displayed_rows=len(df_display),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
    )


def render_visit_products():
    emp         = session.get('employee', {})
    df_full     = load_data('collection_visit')
    status_col  = find_status_column(df_full)
    product_col = find_product_column(df_full)
    amount_col  = find_amount_column(df_full)
    date_col    = find_date_column(df_full)

    product_stats = build_product_stats(df_full, product_col, status_col, amount_col, date_col)

    graphJSON = '{}'
    if product_stats:
        top    = product_stats[:15]
        names  = [s['product'] for s in top]
        totals = [s['total']   for s in top]
        fig    = px.bar(x=names, y=totals, color=totals,
                        color_continuous_scale=['#06b6d4', '#22c55e'],
                        labels={'x': 'Product', 'y': 'Count'})
        fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font_family='DM Sans', font_color='#8aa0bb',
            margin=dict(t=20, b=40, l=40, r=20),
            coloraxis_showscale=False, xaxis=dict(tickangle=-30),
        )
        fig.update_traces(marker_line_width=0)
        graphJSON = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    total_amount = sum(s['amount_sum'] for s in product_stats)
    avg_amount   = (total_amount / len(product_stats)) if product_stats else 0

    kpis_obj = type('obj', (object,), {
        'Total': len(df_full), 'Products': len(product_stats),
        'Total_Amount': total_amount, 'Avg_Amount': avg_amount,
    })()

    df_display = df_full.head(MAX_TABLE_ROWS)

    return render_template('products_analysis.html',
        module_name='📦 Product-wise Analysis', module_key='collection_visit',
        kpis=kpis_obj, product_stats=product_stats,
        columns=df_full.columns.tolist() if not df_full.empty else [],
        data=df_display.to_dict(orient='records'),
        graphJSON=graphJSON,
        current_date=datetime.now().strftime('%B %d, %Y'),
        total_rows=len(df_full), displayed_rows=len(df_display),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=get_back_url(),
    )

# ══════════════════════════════════════════════════════════════════════
#  INITIALIZATION
# ══════════════════════════════════════════════════════════════════════

def initialize_app():
    global employee_db
    logger.info('=' * 80)
    logger.info('🚀  INTELLIGENCE DASHBOARD — INITIALIZING')
    logger.info('=' * 80)

    logger.info(f"[INIT] 📊 Loading Employee Database from: {EMPLOYEE_CSV_URL}")
    try:
        success = load_employee_db_from_url(EMPLOYEE_CSV_URL)
        if success and len(employee_db) > 0:
            logger.info(f"[INIT] ✅ Employee DB LOADED — {len(employee_db)} records")
        else:
            logger.error("[INIT] ❌ Employee DB EMPTY or failed")
    except Exception as e:
        logger.error(f"[INIT] ❌ {e}")

    # Pre-warm caches
    for key, label in [
        ('two_wheeler_stock',        '🏍️  TW Stock'),
        ('two_wheeler_customer',     '🏍️  TW Customer'),
        ('two_wheeler_professional', '📊 Professional'),
        ('ah_report',                '📋 A.H. Report'),
        ('acm_data',                 '👤 ACM Data'),
        ('api_logs',                 '🔌 API Logs'),
    ]:
        try:
            d = load_data(key)
            logger.info(f"[INIT] {label} → {len(d):,} rows")
        except Exception as e:
            logger.warning(f"[INIT] ⚠️  {label} pre-load failed: {e}")

    logger.info('=' * 80)
    logger.info("[INIT] ✅ INITIALIZATION COMPLETE")
    logger.info('=' * 80)


initialize_app()

# ══════════════════════════════════════════════════════════════════════
#  DEV SERVER
# ══════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    logger.info('🚀 Starting Flask DEV server on http://localhost:5000')
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)