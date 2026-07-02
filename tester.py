from flask import Flask, render_template, send_file, request, session, redirect, url_for, jsonify
import pandas as pd
import plotly
import plotly.express as px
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
import re
import requests
from functools import wraps
from types import SimpleNamespace
import plotly.graph_objects as go
import random
import numpy as np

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
    'ah_report':                "https://metabase.srfc.tech/public/question/38bea7ec-606d-457f-96c3-055e9a0b946c.csv",
    'acm_data':                 "https://metabase.srfc.tech/public/question/ad445ba7-2eae-4148-8228-b40177d0a1d3.csv",
    'two_wheeler_stock':        "https://metabase.srfc.tech/public/question/cd2da2a6-3a86-4fb6-99c0-2cb9cd27f291.csv",
    'two_wheeler_customer':     "https://metabase.srfc.tech/public/question/a436c4c9-81af-4e57-bd00-91bf44e2bde9.csv",
    'two_wheeler_professional': "https://metabase.srfc.tech/public/question/fe4e0771-0a34-4349-bf73-47b3ffbccc14.csv",
    'msme_performance':         "https://metabase.srfc.tech/public/question/sample-msme.csv",
    'msme_loans':               "https://metabase.srfc.tech/public/question/sample-loans.csv",
    'dealer_report':            "https://metabase.srfc.tech/public/question/7ab60eed-57c9-4832-8e7c-05aedc53c0a7.csv",
    'api_logs':                 "https://metabase.srfc.tech/public/question/54bc1f2c-8cb0-4611-b127-274ffa6d571a.csv",
    'CLUSTER_CSV_URL':  "https://metabase.srfc.tech/public/question/ff70f15f-5b00-4ae2-9fce-dd44e7482412.csv",
    'two_wheeler_stockk': "https://metabase.srfc.tech/public/question/618f507b-d4ff-4fb2-8a07-2d631e171c90.csv",
    'two_wheeler_loans': "https://metabase.srfc.tech/public/question/618f507b-d4ff-4fb2-8a07-2d631e171c90.csv",
    'two_wheeler_new': 'https://metabase.srfc.tech/public/question/24b1e1bc-a8e6-46b4-9b0c-ff3b944c60ed.csv',
    'visit_new':        "https://metabase.srfc.tech/public/question/30f41b5a-b96f-4579-a4e5-951be71efc27.csv",
    'hour_visit':       "https://metabase.srfc.tech/public/question/f0dc8720-e28e-48c1-96b7-3de4e4e56607.csv",

    
}
CLUSTER_CSV_URL = "https://metabase.srfc.tech/public/question/ff70f15f-5b00-4ae2-9fce-dd44e7482412.csv"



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


# Map internal names -> actual CSV column names
CLUSTER_COL_MAP = {
    'bucket':               'Buckets',
    'loan_no':              'LoanNumber',
    'loan_type':            'LoanType',
    'pos':                  'POS',
    'amount_deposit':       'AmountDeposit',
    'ReceiptDate':          'ReceiptDate',
    'process_status':       'ProcessStatus',
    'write_off':            'WriteOff',
    'emi':                  'EMI',
    'product_details':      'ProductDetails',
    'cluster_code':         'Cluster_srfc_code',
    'cluster_name':         'Cluster_name',
    'mis_code':             'MIS_Srfc_code',
    'mis_name':             'MISDisplayName',
    'executive_code':       'Executive_Srfc_code',
    'executive_name':       'sName',
    'total_amount':         'TotalAmount',
    'credit_amount':        'CreditAmount',
    'sme_pol':              'sme_and_pol',
    'collection_amount':    'collection_amount',
    'sme_pl_collection':    'sme_pl_collectionss',
    'pos_with_emi':         'POS_WITH_EMI_RECEIVED',
    'no_of_emi_received':   'NO_OF_CUS_EMI_RECIVED',
    'fund_loan_visit':      'Fund_loan_visit',
    'fund_loan_pos_emi':    'FundLoan_POS_With_EMI_Received',
    'fund_loan_collection': 'FundLoan_collection_amount',
    'fund_loan_rollback_pos':'FundLoan_RollBack_POS',
    'rollback_count':       'RollBack_Count',
    'rollback_pos':         'RollBack_POS',
    'no_of_visit':          'NO_OF_VISIT',
}

CLUSTER_SUM_COLS = [
    'pos', 'amount_deposit', 'collection_amount', 'sme_pl_collection',
    'pos_with_emi', 'no_of_emi_received', 'fund_loan_visit',
    'fund_loan_pos_emi', 'fund_loan_collection', 'fund_loan_rollback_pos',
    'rollback_count', 'rollback_pos', 'no_of_visit',
    'total_amount', 'credit_amount', 'sme_pol', 'emi',
]


EMPLOYEE_TYPES = {
    'RM': {'label': '🎯 Relationship Manager', 'color': '#3b82f6', 'accent': '#60a5fa'},
    'TL': {'label': '👔 Team Lead', 'color': '#8b5cf6', 'accent': '#a78bfa'},
    'ASM': {'label': '🏪 Area Sales Manager', 'color': '#06b6d4', 'accent': '#22d3ee'},
    'AH': {'label': '📊 Account Head', 'color': '#f59e0b', 'accent': '#fbbf24'},
}



# ══════════════════════════════════════════════════════════════════════
#  TWO WHEELER NEW DASHBOARD - ADD TO YOUR EXISTING .py FILE
# ══════════════════════════════════════════════════════════════════════

# Add this URL to your existing CSV_URLS dictionary:
# 'two_wheeler_new': 'YOUR_METABASE_CSV_URL_HERE',

# ── Column Detection for New Dashboard ─────────────────────────────
def detect_tw_new_columns(df):
    """Auto-detect columns — EXACT MATCH for your CSV."""
    if df.empty:
        return {}
    
    # Build normalized lookup
    cols_normalized = {}
    for original_col in df.columns:
        norm = re.sub(r'[^a-z0-9]', '', original_col.lower())
        cols_normalized[norm] = original_col
    
    logger.info(f"[TW-NEW-DETECT] All columns: {df.columns.tolist()}")
    logger.info(f"[TW-NEW-DETECT] Normalized: {list(cols_normalized.keys())}")
    
    def find(*names):
        """Match by exact normalized name, then partial."""
        for n in names:
            n_norm = re.sub(r'[^a-z0-9]', '', n.lower())
            if n_norm in cols_normalized:
                return cols_normalized[n_norm]
        for n in names:
            n_norm = re.sub(r'[^a-z0-9]', '', n.lower())
            for norm_col, original in cols_normalized.items():
                if n_norm in norm_col or norm_col in n_norm:
                    return original
        return None
    
    detected = {
        'loan_number':      find('loannumber', 'loanno', 'loanid'),
        'login_count':      find('logincount', 'login'),
        'approval_count':   find('sanctionverificationapproval', 'sanctionverification',
                                 'sanctionverificaion', 'sanction', 'approval'),
        'disbursement_count': find('disbursementstatus', 'disbursment', 'disbursement',
                                    'disbursed', 'disburse'),
        'rm':               find('rmname', 'rm', 'regionalmanager'),
        'area_head':        find('areahead', 'ah'),
        'asm':              find('asmname', 'asm'),
        'tl':               find('tlname', 'tl', 'teamleader'),
        'executive':        find('adminagentname', 'agentname', 'executive', 'Admins - Agent → Name','Admin-Agent','Executive Name','Admins', 'Agent'),
        'branch':           find('branchname', 'branch'),
        'state':            find('states', 'state', 'statename'),
        'professional_type': find('professional_type', 'Professional Type', 'professional type','producttype', 'product_type', 'Professional_Type'),  # NEW
        # 'created_at':       find('logindate', 'createdat', 'createddate', 'createat',
        #                          'created', 'date', 'applicationdate'),
        'punch_count':            find('punch'),
        'non_punch_count':        find('non punch'),
        'hold_count':             find('Hold'),
        
        # ── NEW SPECIFIC DATE COLUMNS ──
        'created_at':         find('logindate', 'createdat', 'createddate', 'createat', 'created', 'date', 'applicationdate'),
        'approval_date':      find('loanapprovaldateday', 'loanapprovaldate', 'approvaldate', 'sanctiondate'),
        'disbursement_date':  find('disbursementdateday', 'disbursementdate', 'disbursement', 'disbursedate', 'disbursementstatus', 'disbursment'),
        'sync_date':          find('synctojaguarupdatedatday', 'synctojaguar', 'updatedatday', 'updatedat', 'syncdate', 'sync'),
    }
    
    logger.info(f"[TW-NEW-DETECT] ✅ Final mapping: {detected}")
    return detected


def build_tw_new_kpis(df_hierarchy, detected, filters=None):
    if df_hierarchy.empty:
        return {
            'total_loans': 0, 'total_logins': 0, 'total_approvals': 0,
            'total_disbursements': 0, 'approval_rate': 0,
            'disbursement_rate': 0, 'login_to_disb_rate': 0,
            'total_branches': 0, 'total_states': 0,
            'punch_count': 0, 'non_punch_count': 0, 'hold_count': 0,
        }

    filters = filters or {}
    
    # ── STRICT DATE FILTER ──
    def filter_by_specific_date(df_in, col_name):
        if not col_name or col_name not in df_in.columns or not (filters.get('date_from') or filters.get('date_to')):
            return df_in
        
        date_series = pd.to_datetime(df_in[col_name], errors='coerce')
        mask = pd.Series(True, index=df_in.index)
        
        if filters.get('date_from'):
            df_from = pd.to_datetime(filters.get('date_from'), errors='coerce')
            if pd.notna(df_from):
                mask &= (date_series >= df_from)
                
        if filters.get('date_to'):
            df_to = pd.to_datetime(filters.get('date_to'), errors='coerce')
            if pd.notna(df_to):
                mask &= (date_series < (df_to + timedelta(days=1)))
                
        return df_in[mask.fillna(False)]

    # 1. Map columns
    login_date_col = detected.get('created_at')
    appr_date_col  = detected.get('approval_date')
    disb_date_col  = detected.get('disbursement_date')
    sync_date_col  = detected.get('sync_date')
    
    login_col  = detected.get('login_count')
    appr_col   = detected.get('approval_count')
    disb_col   = detected.get('disbursement_count')
    branch_col = detected.get('branch')
    state_col  = detected.get('state')
    
    # ── Explicit mapping for Punch, Non-Punch, and Hold ──
    punch_col     = detected.get('punch_count')
    non_punch_col = detected.get('non_punch_count')
    hold_col      = detected.get('hold_count')

    # 2. CALCULATE METRICS

    # ── Logins (Restored Original Logic) ──
    df_logins = filter_by_specific_date(df_hierarchy, login_date_col)
    total_loans = len(df_logins)
    total_logins = total_loans

    # ── Approvals (Restored Original Logic: accepts text like 'Approved' or numbers > 0) ──
    df_appr = filter_by_specific_date(df_hierarchy, appr_date_col if appr_date_col in df_hierarchy.columns else login_date_col)
    total_approvals = 0
    if appr_col and appr_col in df_appr.columns:
        is_appr = df_appr[appr_col].astype(str).str.lower().isin(['approved', 'yes', '1', 'success', 'done', 'sanctioned'])
        is_num_appr = pd.to_numeric(df_appr[appr_col], errors='coerce').fillna(0) > 0
        total_approvals = int((is_appr | is_num_appr).sum())

    # ── Hold (Strictly == 1) ──
    hold_count = 0
    if hold_col and hold_col in df_appr.columns:
        hold_count = int((pd.to_numeric(df_appr[hold_col], errors='coerce').fillna(0) == 1).sum())

    # ── Disbursements (Restored Original Logic) ──
    df_disb = filter_by_specific_date(df_hierarchy, disb_date_col if disb_date_col in df_hierarchy.columns else login_date_col)
    total_disbursements = 0
    if disb_col and disb_col in df_disb.columns:
        is_disb = df_disb[disb_col].astype(str).str.lower().isin(['disbursed', 'yes', '1', 'success', 'done', 'paid'])
        is_num_disb = pd.to_numeric(df_disb[disb_col], errors='coerce').fillna(0) > 0
        total_disbursements = int((is_disb | is_num_disb).sum())

    # ── Punch & Non-Punch (Strictly == 1) ──
    df_sync = filter_by_specific_date(df_hierarchy, sync_date_col if sync_date_col in df_hierarchy.columns else login_date_col)
    punch_count = 0
    non_punch_count = 0
    
    if punch_col and punch_col in df_sync.columns:
        punch_count = int((pd.to_numeric(df_sync[punch_col], errors='coerce').fillna(0) == 1).sum())
        
    if non_punch_col and non_punch_col in df_sync.columns:
        non_punch_count = int((pd.to_numeric(df_sync[non_punch_col], errors='coerce').fillna(0) == 1).sum())

    total_branches = df_hierarchy[branch_col].nunique() if branch_col and branch_col in df_hierarchy.columns else 0
    total_states = df_hierarchy[state_col].nunique() if state_col and state_col in df_hierarchy.columns else 0

    return {
        'total_loans': total_loans, 'total_logins': total_logins, 'total_approvals': total_approvals,
        'total_disbursements': total_disbursements,
        'approval_rate': round((total_approvals / total_logins * 100), 1) if total_logins > 0 else 0,
        'disbursement_rate': round((total_disbursements / total_approvals * 100), 1) if total_approvals > 0 else 0,
        'login_to_disb_rate': round((total_disbursements / total_logins * 100), 1) if total_logins > 0 else 0,
        'punch_count': punch_count, 'non_punch_count': non_punch_count, 'hold_count': hold_count,
        'total_branches': total_branches, 'total_states': total_states,
    }

# def build_tw_new_kpis(df, detected):
#     """Build KPI summary — handles text status columns and adds Punch/Non-Punch/Hold."""
#     if df.empty:
#         return {
#             'total_loans': 0, 'total_logins': 0, 'total_approvals': 0,
#             'total_disbursements': 0, 'approval_rate': 0,
#             'disbursement_rate': 0, 'login_to_disb_rate': 0,
#             'total_branches': 0, 'total_states': 0,
#             'punch_count': 0, 'non_punch_count': 0, 'hold_count': 0,  # NEW
#         }
    
#     login_col  = detected.get('login_count')
#     appr_col   = detected.get('approval_count')
#     disb_col   = detected.get('disbursement_count')
#     date_col   = detected.get('created_at')
#     branch_col = detected.get('branch')
#     state_col  = detected.get('state')
    
#     total_loans = len(df)
    
#     # ── LOGINS ──
#     if date_col and date_col in df.columns:
#         total_logins = int((df[date_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null']) == False).sum())
#     elif login_col and login_col in df.columns:
#         total_logins = int(pd.to_numeric(df[login_col], errors='coerce').fillna(0).sum())
#     else:
#         total_logins = total_loans
    
#     # ── APPROVALS ──
#     total_approvals = 0
#     if appr_col and appr_col in df.columns:
#         appr_values = df[appr_col].astype(str).str.strip().str.lower()
#         appr_mask = appr_values.isin(['approved', 'approve', 'sanctioned', 'sanction', 'verified',
#                                        'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'])
#         appr_numeric = pd.to_numeric(df[appr_col], errors='coerce')
#         appr_numeric_mask = appr_numeric > 0
#         total_approvals = int((appr_mask | appr_numeric_mask).sum())
    
#     # ── DISBURSEMENTS ──
#     total_disbursements = 0
#     if disb_col and disb_col in df.columns:
#         disb_values = df[disb_col].astype(str).str.strip().str.lower()
#         disb_mask = disb_values.isin(['disbursed', 'disburse', 'completed', 'done', 'paid',
#                                        'yes', '1', 'true', 'success'])
#         disb_numeric = pd.to_numeric(df[disb_col], errors='coerce')
#         disb_numeric_mask = disb_numeric > 0
#         total_disbursements = int((disb_mask | disb_numeric_mask).sum())
    
#     approval_rate = round((total_approvals / total_logins * 100), 1) if total_logins > 0 else 0
#     disbursement_rate = round((total_disbursements / total_approvals * 100), 1) if total_approvals > 0 else 0
#     login_to_disb_rate = round((total_disbursements / total_logins * 100), 1) if total_logins > 0 else 0
    
#     # ── NEW: Punch, Non-Punch, Hold ──
#     punch_count = total_disbursements  # Punch = Has both approval AND disbursement
#     non_punch_count = total_approvals - total_disbursements  # Non-Punch = Approved but not disbursed
#     hold_count = total_logins - total_approvals  # Hold = Logins but not approved
    
#     total_branches = df[branch_col].nunique() if branch_col and branch_col in df.columns else 0
#     total_states = df[state_col].nunique() if state_col and state_col in df.columns else 0
    
#     logger.info(f"[TW-NEW-KPI] loans={total_loans}, logins={total_logins}, "
#                 f"approvals={total_approvals}, disb={total_disbursements}, "
#                 f"punch={punch_count}, non_punch={non_punch_count}, hold={hold_count}")
    
#     return {
#         'total_loans': total_loans,
#         'total_logins': total_logins,
#         'total_approvals': total_approvals,
#         'total_disbursements': total_disbursements,
#         'approval_rate': approval_rate,
#         'disbursement_rate': disbursement_rate,
#         'login_to_disb_rate': login_to_disb_rate,
#         'total_branches': total_branches,
#         'total_states': total_states,
#         'punch_count': punch_count,
#         'non_punch_count': non_punch_count,
#         'hold_count': hold_count,
#     }

def apply_tw_new_hierarchy_filters(df, detected, filters):
    """Apply hierarchy + product filters to dataframe (Ignores Dates)."""
    if df.empty:
        return df
    
    filtered = df.copy()
    filter_map = {
        'rm':        detected.get('rm'),
        'ah':        detected.get('area_head'),
        'asm':       detected.get('asm'),
        'tl':        detected.get('tl'),
        'executive': detected.get('executive'),
        'branch':    detected.get('branch'),
        'state':     detected.get('state'),
        'professional_type': detected.get('professional_type'),
    }
    
    # Hierarchy filters
    for key, col in filter_map.items():
        val = filters.get(key, 'All')
        if val and val != 'All' and col and col in filtered.columns:
            filtered = filtered[filtered[col].astype(str).str.strip() == str(val).strip()]
            
    return filtered

def apply_tw_new_date_filter(df, detected, filters):
    """Apply primary date filter on created_at (Used for Charts/Tables)."""
    if df.empty:
        return df
        
    filtered = df.copy()
    date_col = detected.get('created_at')
    date_from = filters.get('date_from', '')
    date_to   = filters.get('date_to', '')
    
    if date_col and date_col in filtered.columns and (date_from or date_to):
        try:
            date_series = pd.to_datetime(filtered[date_col], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    mask = date_series >= df_from
                    filtered = filtered[mask.fillna(False)]
                    date_series = pd.to_datetime(filtered[date_col], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    df_to_end = df_to + timedelta(days=1)
                    mask = date_series < df_to_end
                    filtered = filtered[mask.fillna(False)]
        except Exception as e:
            logger.warning(f"[TW-NEW] Date filter error: {e}")
            
    return filtered

def apply_tw_new_filters(df, detected, filters):
    """Legacy wrapper for endpoints requiring both applied simultaneously."""
    df_hier = apply_tw_new_hierarchy_filters(df, detected, filters)
    return apply_tw_new_date_filter(df_hier, detected, filters)


def get_tw_new_filter_options(df, detected, current_filters=None):
    """Get filter options based on current filter selections."""
    opts = {}
    if df.empty:
        return opts
    
    if current_filters is None:
        current_filters = {}
    
    # Always return full RM list (independent)
    rm_col = detected.get('rm')
    if rm_col and rm_col in df.columns:
        opts['rm_list'] = sorted(df[rm_col].dropna().astype(str).str.strip().unique().tolist())
    
    # Apply RM + date filters to get child options
    filtered = apply_tw_new_filters(df, detected, current_filters)
    
    for key, col_key in [
        ('ah_list', 'area_head'), ('asm_list', 'asm'),
        ('tl_list', 'tl'), ('executive_list', 'executive'),
        ('branch_list', 'branch'), ('state_list', 'state'),
        ('professional_type_list', 'professional_type'),
    ]:
        col = detected.get(col_key)
        if col and col in filtered.columns:
            opts[key] = sorted(filtered[col].dropna().astype(str).str.strip().unique().tolist())
        else:
            opts[key] = []

    prof_col = detected.get('professional_type')
    if prof_col and prof_col in filtered.columns:
        professional_types = sorted(filtered[prof_col].dropna().astype(str).str.strip().unique().tolist())
        opts['professional_type_list'] = professional_types
        opts['professional_type'] = professional_types
    else:
        opts['professional_type_list'] = []
        opts['professional_type'] = []
    
    # ── Date range info ──
    date_col = detected.get('created_at')
    if date_col and date_col in df.columns:
        try:
            dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
            if not dates.empty:
                opts['date_min'] = dates.min().strftime('%Y-%m-%d')
                opts['date_max'] = dates.max().strftime('%Y-%m-%d')
        except Exception:
            opts['date_min'] = ''
            opts['date_max'] = ''
    else:
        opts['date_min'] = ''
        opts['date_max'] = ''
    
    return opts


# ══════════════════════════════════════════════════════════════════════
#  FIXED: build_tw_new_hierarchy_data
#  BUG: groupby(col).agg({col: 'count'}) fails silently in pandas
#  FIX: use .size() for counting, separate .agg() for sums
# ══════════════════════════════════════════════════════════════════════

def build_tw_new_hierarchy_data(df, detected, col_key):
    """Build data grouped by a hierarchy level — FIXED version."""
    col = detected.get(col_key)
    login_col = detected.get('login_count')
    appr_col  = detected.get('approval_count')
    disb_col  = detected.get('disbursement_count')

    if not col or col not in df.columns or df.empty:
        logger.warning(f"[TW-NEW-HIER] Skipped {col_key}: col={col}, in_df={col in df.columns if col else False}, empty={df.empty}")
        return []

    df = df.copy()

    # Convert numeric columns safely
    for c in [login_col, appr_col, disb_col]:
        if c and c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)

    try:
        # ── Step 1: Count rows per group using .size() ──
        counts = df.groupby(col).size().reset_index(name='count')

        logger.info(f"[TW-NEW-HIER] {col_key} → col='{col}' → {len(counts)} groups found")

        # ── Step 2: Sum numeric columns separately ──
        sum_agg = {}
        if login_col and login_col in df.columns and login_col != col:
            sum_agg['logins'] = (login_col, 'sum')
        if appr_col and appr_col in df.columns and appr_col != col:
            sum_agg['approvals'] = (appr_col, 'sum')
        if disb_col and disb_col in df.columns and disb_col != col:
            sum_agg['disbursements'] = (disb_col, 'sum')

        if sum_agg:
            sums = df.groupby(col).agg(**sum_agg).reset_index()
            grouped = counts.merge(sums, on=col, how='left')
        else:
            grouped = counts
            # If no separate numeric cols, use count as logins fallback
            grouped['logins'] = grouped['count']
            grouped['approvals'] = 0
            grouped['disbursements'] = 0

        grouped = grouped.sort_values(
            'logins' if 'logins' in grouped.columns else 'count',
            ascending=False
        )

        result = []
        for _, row in grouped.iterrows():
            name = str(row[col]).strip()
            if not name or name in ('nan', 'None', '', 'NaN', 'null'):
                continue

            logins        = int(row.get('logins', row.get('count', 0)))
            approvals     = int(row.get('approvals', 0))
            disbursements = int(row.get('disbursements', 0))
            conv = round((disbursements / logins * 100), 1) if logins > 0 else 0

            result.append({
                'name':          name,
                'count':         int(row['count']),
                'logins':        logins,
                'approvals':     approvals,
                'disbursements': disbursements,
                'conversion':    conv,
            })

        logger.info(f"[TW-NEW-HIER] {col_key} → {len(result)} results returned")
        return result

    except Exception as e:
        logger.error(f"[TW-NEW-HIER] Error for {col_key}: {e}\n{traceback.format_exc()}")
        return []


# ══════════════════════════════════════════════════════════════════════
#  FIXED: build_tw_new_branch_data
#  Same groupby bug — branch_col can't be in agg() when it's groupby key
# ══════════════════════════════════════════════════════════════════════

def build_tw_new_branch_data(df, detected):
    """Build branch-wise data — FIXED version."""
    branch_col = detected.get('branch')
    state_col  = detected.get('state')
    login_col  = detected.get('login_count')
    appr_col   = detected.get('approval_count')
    disb_col   = detected.get('disbursement_count')

    if not branch_col or branch_col not in df.columns or df.empty:
        logger.warning(f"[TW-NEW-BRANCH] Skipped: branch_col={branch_col}")
        return []

    df = df.copy()
    for c in [login_col, appr_col, disb_col]:
        if c and c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)

    group_cols = [branch_col]
    if state_col and state_col in df.columns:
        group_cols.append(state_col)

    try:
        # ── Step 1: Count per group ──
        counts = df.groupby(group_cols).size().reset_index(name='total_loans')

        # ── Step 2: Sum numeric columns (exclude groupby cols) ──
        sum_agg = {}
        if login_col and login_col in df.columns and login_col not in group_cols:
            sum_agg['logins'] = (login_col, 'sum')
        if appr_col and appr_col in df.columns and appr_col not in group_cols:
            sum_agg['approvals'] = (appr_col, 'sum')
        if disb_col and disb_col in df.columns and disb_col not in group_cols:
            sum_agg['disbursements'] = (disb_col, 'sum')

        if sum_agg:
            sums = df.groupby(group_cols).agg(**sum_agg).reset_index()
            grp = counts.merge(sums, on=group_cols, how='left')
        else:
            grp = counts
            grp['logins'] = grp['total_loans']
            grp['approvals'] = 0
            grp['disbursements'] = 0

        result = []
        for _, row in grp.iterrows():
            logins        = int(row.get('logins', row['total_loans']))
            approvals     = int(row.get('approvals', 0))
            disbursements = int(row.get('disbursements', 0))
            conv = round((disbursements / logins * 100), 1) if logins > 0 else 0

            result.append({
                'branch':        str(row[branch_col]).strip(),
                'state':         str(row[state_col]).strip() if state_col and state_col in row.index else '',
                'total_loans':   int(row['total_loans']),
                'logins':        logins,
                'approvals':     approvals,
                'disbursements': disbursements,
                'conversion':    conv,
            })

        result.sort(key=lambda x: x['logins'], reverse=True)
        logger.info(f"[TW-NEW-BRANCH] {len(result)} branches built")
        return result

    except Exception as e:
        logger.error(f"[TW-NEW-BRANCH] Error: {e}\n{traceback.format_exc()}")
        return []


# ══════════════════════════════════════════════════════════════════════
#  FIXED: build_tw_new_date_trend
# ══════════════════════════════════════════════════════════════════════

def build_tw_new_date_trend(df, detected):
    """Build daily trend data — FIXED version."""
    date_col  = detected.get('created_at')
    login_col = detected.get('login_count')
    appr_col  = detected.get('approval_count')
    disb_col  = detected.get('disbursement_count')

    if not date_col or date_col not in df.columns or df.empty:
        return []

    try:
        df = df.copy()
        df['_date'] = pd.to_datetime(df[date_col], errors='coerce').dt.date
        df = df.dropna(subset=['_date'])

        if df.empty:
            return []

        for c in [login_col, appr_col, disb_col]:
            if c and c in df.columns:
                df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)

        # Count per date
        counts = df.groupby('_date').size().reset_index(name='count')

        # Sum numeric columns
        sum_agg = {}
        if login_col and login_col in df.columns:
            sum_agg['logins'] = (login_col, 'sum')
        if appr_col and appr_col in df.columns:
            sum_agg['approvals'] = (appr_col, 'sum')
        if disb_col and disb_col in df.columns:
            sum_agg['disbursements'] = (disb_col, 'sum')

        if sum_agg:
            sums = df.groupby('_date').agg(**sum_agg).reset_index()
            grouped = counts.merge(sums, on='_date', how='left')
        else:
            grouped = counts
            grouped['logins'] = grouped['count']

        grouped = grouped.sort_values('_date')

        result = []
        for _, row in grouped.iterrows():
            result.append({
                'date':          str(row['_date']),
                'count':         int(row['count']),
                'logins':        int(row.get('logins', row['count'])),
                'approvals':     int(row.get('approvals', 0)),
                'disbursements': int(row.get('disbursements', 0)),
            })

        return result

    except Exception as e:
        logger.warning(f"[TW-NEW] Date trend error: {e}")
        return []


# ══════════════════════════════════════════════════════════════════════
#  FIXED: create_tw_new_charts — safer aggregation
# ══════════════════════════════════════════════════════════════════════

def create_tw_new_charts(df, detected, date_trend=None):
    """Create Plotly charts — FIXED version with safe aggregation."""
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )

    if df.empty:
        return charts

    login_col  = detected.get('login_count')
    appr_col   = detected.get('approval_count')
    disb_col   = detected.get('disbursement_count')
    branch_col = detected.get('branch')
    state_col  = detected.get('state')
    rm_col     = detected.get('rm')

    df = df.copy()
    for col in [login_col, appr_col, disb_col]:
        if col and col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # ── Total values for funnel / donut ──
    total_logins    = int(df[login_col].sum()) if login_col and login_col in df.columns else len(df)
    total_approvals = int(df[appr_col].sum())  if appr_col  and appr_col  in df.columns else 0
    total_disb      = int(df[disb_col].sum())  if disb_col  and disb_col  in df.columns else 0

    # ── Helper: safe grouped bar data ──
    def safe_group(group_col, top_n=15, ascending_sort=False):
        """Group by group_col, return df with count + logins + approvals + disbursements."""
        if not group_col or group_col not in df.columns:
            return pd.DataFrame()

        counts = df.groupby(group_col).size().reset_index(name='count')

        sum_agg = {}
        if login_col and login_col in df.columns and login_col != group_col:
            sum_agg['logins'] = (login_col, 'sum')
        if appr_col and appr_col in df.columns and appr_col != group_col:
            sum_agg['approvals'] = (appr_col, 'sum')
        if disb_col and disb_col in df.columns and disb_col != group_col:
            sum_agg['disbursements'] = (disb_col, 'sum')

        if sum_agg:
            sums = df.groupby(group_col).agg(**sum_agg).reset_index()
            result = counts.merge(sums, on=group_col, how='left')
        else:
            result = counts
            result['logins'] = result['count']

        sort_col = 'logins' if 'logins' in result.columns else 'count'
        result = result.sort_values(sort_col, ascending=ascending_sort)

        if top_n:
            if ascending_sort:
                result = result.tail(top_n)
            else:
                result = result.head(top_n)

        return result

    # ── Funnel Chart ──
    if total_logins > 0:
        try:
            fig = go.Figure(go.Funnel(
                y=['Logins', 'Sanctions (Approvals)', 'Disbursements'],
                x=[total_logins, total_approvals, total_disb],
                textinfo='value+percent initial',
                marker=dict(color=['#4361ee', '#00e396', '#ff6b35']),
                textfont=dict(color='white', size=13),
                connector=dict(line=dict(color='rgba(255,255,255,0.1)', width=1)),
            ))
            fig.update_layout(**cfg, title='Conversion Funnel')
            charts['funnel'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[TW-CHART] Funnel error: {e}")

    # ── Branch Bar Chart ──
    try:
        branch_grp = safe_group(branch_col, top_n=15)
        if not branch_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name='Logins', x=branch_grp[branch_col].tolist(),
                y=branch_grp.get('logins', branch_grp['count']).tolist(),
                marker_color='rgba(67,97,238,0.8)',
                text=branch_grp.get('logins', branch_grp['count']).astype(int).tolist(),
                textposition='outside',
                textfont=dict(color='white', size=9),
            ))
            if 'approvals' in branch_grp.columns:
                fig.add_trace(go.Bar(
                    name='Sanctions', x=branch_grp[branch_col].tolist(),
                    y=branch_grp['approvals'].tolist(),
                    marker_color='rgba(0,227,150,0.8)',
                ))
            if 'disbursements' in branch_grp.columns:
                fig.add_trace(go.Bar(
                    name='Disbursements', x=branch_grp[branch_col].tolist(),
                    y=branch_grp['disbursements'].tolist(),
                    marker_color='rgba(255,107,53,0.8)',
                ))
            fig.update_layout(**cfg, barmode='group', title='Branch Performance (Top 15)',
                              xaxis=dict(tickangle=-35))
            charts['branch_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] Branch bar error: {e}")

    # ── State Pie ──
    try:
        if state_col and state_col in df.columns:
            state_grp = df.groupby(state_col).size().sort_values(ascending=False).head(12)
            if not state_grp.empty:
                fig = px.pie(
                    names=state_grp.index.tolist(),
                    values=state_grp.values.tolist(),
                    hole=0.55, title='State Distribution',
                    color_discrete_sequence=px.colors.qualitative.Set3,
                )
                fig.update_layout(**cfg)
                fig.update_traces(textfont_color='white', textinfo='label+percent')
                charts['state_pie'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] State pie error: {e}")

    # ── RM Horizontal Bar ──
    try:
        rm_grp = safe_group(rm_col, top_n=20, ascending_sort=True)
        if not rm_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name='Logins', y=rm_grp[rm_col].tolist(),
                x=rm_grp.get('logins', rm_grp['count']).tolist(),
                orientation='h', marker_color='rgba(67,97,238,0.8)',
            ))
            if 'approvals' in rm_grp.columns:
                fig.add_trace(go.Bar(
                    name='Sanctions', y=rm_grp[rm_col].tolist(),
                    x=rm_grp['approvals'].tolist(),
                    orientation='h', marker_color='rgba(0,227,150,0.8)',
                ))
            if 'disbursements' in rm_grp.columns:
                fig.add_trace(go.Bar(
                    name='Disbursements', y=rm_grp[rm_col].tolist(),
                    x=rm_grp['disbursements'].tolist(),
                    orientation='h', marker_color='rgba(255,107,53,0.8)',
                ))
            fig.update_layout(**cfg, barmode='group', title='RM Performance')
            charts['rm_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] RM bar error: {e}")

    # ── Pipeline Donut ──
    try:
        if total_logins > 0:
            not_approved = max(0, total_logins - total_approvals)
            pending_disb = max(0, total_approvals - total_disb)
            fig = px.pie(
                names=['Disbursed', 'Sanctioned (Pending)', 'Not Sanctioned'],
                values=[total_disb, pending_disb, not_approved],
                hole=0.6,
                color_discrete_map={
                    'Disbursed': '#00e396',
                    'Sanctioned (Pending)': '#ffd60a',
                    'Not Sanctioned': '#ef4444',
                },
                title='Pipeline Status',
            )
            fig.update_layout(**cfg)
            fig.update_traces(textfont_color='white')
            charts['pipeline_donut'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] Pipeline donut error: {e}")

    # ── ASM Bar ──
    try:
        asm_col = detected.get('asm')
        asm_grp = safe_group(asm_col, top_n=15)
        if not asm_grp.empty:
            fig = px.bar(
                asm_grp, x=asm_col,
                y='logins' if 'logins' in asm_grp.columns else 'count',
                color='logins' if 'logins' in asm_grp.columns else 'count',
                color_continuous_scale=['#4361ee', '#00d4ff'],
                title='ASM Login Performance',
                labels={asm_col: 'ASM', 'logins': 'Total Logins', 'count': 'Count'},
            )
            fig.update_layout(**cfg, coloraxis_showscale=False, xaxis=dict(tickangle=-30))
            charts['asm_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] ASM bar error: {e}")

    # ── TL Bar ──
    try:
        tl_col = detected.get('tl')
        tl_grp = safe_group(tl_col, top_n=15)
        if not tl_grp.empty:
            fig = px.bar(
                tl_grp, x=tl_col,
                y='logins' if 'logins' in tl_grp.columns else 'count',
                color='logins' if 'logins' in tl_grp.columns else 'count',
                color_continuous_scale=['#7c3aed', '#f72585'],
                title='TL Performance',
                labels={tl_col: 'Team Leader', 'logins': 'Total Logins', 'count': 'Count'},
            )
            fig.update_layout(**cfg, coloraxis_showscale=False, xaxis=dict(tickangle=-30))
            charts['tl_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] TL bar error: {e}")

    # ── State Horizontal Bar ──
    try:
        st_grp = safe_group(state_col, top_n=20, ascending_sort=True)
        if not st_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name='Logins', y=st_grp[state_col].tolist(),
                x=st_grp.get('logins', st_grp['count']).tolist(),
                orientation='h', marker_color='rgba(67,97,238,0.8)',
            ))
            if 'approvals' in st_grp.columns:
                fig.add_trace(go.Bar(
                    name='Sanctions', y=st_grp[state_col].tolist(),
                    x=st_grp['approvals'].tolist(),
                    orientation='h', marker_color='rgba(0,227,150,0.8)',
                ))
            if 'disbursements' in st_grp.columns:
                fig.add_trace(go.Bar(
                    name='Disbursements', y=st_grp[state_col].tolist(),
                    x=st_grp['disbursements'].tolist(),
                    orientation='h', marker_color='rgba(255,107,53,0.8)',
                ))
            fig.update_layout(**cfg, barmode='group', title='State-wise Performance')
            charts['state_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[TW-CHART] State bar error: {e}")

    # ── Date Trend Chart ──
    if date_trend and len(date_trend) > 0:
        try:
            dates = [d['date'] for d in date_trend]
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=dates, y=[d['logins'] for d in date_trend],
                mode='lines+markers', name='Logins',
                line=dict(color='#4361ee', width=2.5),
                marker=dict(size=6),
                fill='tozeroy', fillcolor='rgba(67,97,238,0.08)',
            ))
            fig.add_trace(go.Scatter(
                x=dates, y=[d['approvals'] for d in date_trend],
                mode='lines+markers', name='Sanctions',
                line=dict(color='#00e396', width=2.5),
                marker=dict(size=6),
            ))
            fig.add_trace(go.Scatter(
                x=dates, y=[d['disbursements'] for d in date_trend],
                mode='lines+markers', name='Disbursements',
                line=dict(color='#ff6b35', width=2.5),
                marker=dict(size=6),
            ))
            fig.update_layout(**cfg, title='Daily Trend (created_at)',
                              xaxis=dict(tickangle=-30))
            charts['date_trend'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[TW-CHART] Date trend error: {e}")

    return charts

# ══════════════════════════════════════════════════════════════════════
#  TWO WHEELER NEW DASHBOARD - UPDATED WITH DATE FILTER & FIXED COLUMN
# ══════════════════════════════════════════════════════════════════════

# def detect_tw_new_columns(df):
#     """Auto-detect columns — EXACT MATCH for your CSV."""
#     if df.empty:
#         return {}
    
#     # Build normalized lookup
#     cols_normalized = {}
#     for original_col in df.columns:
#         norm = original_col.lower().strip().replace(' ', '').replace('_', '').replace('-', '')
#         cols_normalized[norm] = original_col
    
#     logger.info(f"[TW-NEW-DETECT] All columns: {df.columns.tolist()}")
#     logger.info(f"[TW-NEW-DETECT] Normalized: {list(cols_normalized.keys())}")
    
#     def find(*names):
#         """Match by exact normalized name, then partial."""
#         for n in names:
#             n_norm = n.lower().strip().replace(' ', '').replace('_', '').replace('-', '')
#             if n_norm in cols_normalized:
#                 return cols_normalized[n_norm]
#         for n in names:
#             n_norm = n.lower().strip().replace(' ', '').replace('_', '').replace('-', '')
#             for norm_col, original in cols_normalized.items():
#                 if n_norm in norm_col or norm_col in n_norm:
#                     return original
#         return None
    
#     detected = {
#         'loan_number':      find('loannumber', 'loanno', 'loanid'),
        
#         # ── No "LoginCount" column → each row = 1 login → use loan number as count ──
#         'login_count':      find('logincount', 'login'),  # may return None — handled later
        
#         # ── Sanction_verificationApproval ──
#         'approval_count':   find('sanctionverificationapproval', 'sanctionverification',
#                                  'sanctionverificaion', 'sanction', 'approval'),
        
#         # ── Disbursement Status ──
#         'disbursement_count': find('disbursementstatus', 'disbursment', 'disbursement',
#                                     'disbursed', 'disburse'),
        
#         # ── rm_name ──
#         'rm':               find('rmname', 'rm', 'regionalmanager'),
        
#         # ── area_head ──
#         'area_head':        find('areahead', 'ah'),
        
#         # ── asm_name ──
#         'asm':              find('asmname', 'asm'),
        
#         # ── tl_name ──
#         'tl':               find('tlname', 'tl', 'teamleader'),
        
#         # ── Admin_Agent_Name ──
#         'executive':        find('adminagentname', 'agentname', 'executive', 'Admins - Agent → Name','Admin-Agent','Executive Name'),
        
#         # ── Branch Name ──
#         'branch':           find('branchname', 'branch'),
        
#         # ── States ──
#         'state':            find('states', 'state', 'statename'),
        
#         # ── Professional Type ──
#         'professional_type': find('professional type', 'professional', 'producttype', 'Professional Type', 'Professional_Type', 'professional_type'),
        
#         # ── Login Date as Created At ──
#         'created_at':       find('logindate', 'createdat', 'createddate', 'createat',
#                                  'created', 'date', 'applicationdate'),
#     }
    
#     logger.info(f"[TW-NEW-DETECT] ✅ Final mapping: {detected}")
#     return detected



def apply_tw_new_hierarchy_filters(df, detected, filters):
    """Apply hierarchy + product filters to dataframe (Ignores Dates)."""
    if df.empty:
        return df
    
    filtered = df.copy()
    filter_map = {
        'rm':        detected.get('rm'),
        'ah':        detected.get('area_head'),
        'asm':       detected.get('asm'),
        'tl':        detected.get('tl'),
        'executive': detected.get('executive'),
        'branch':    detected.get('branch'),
        'state':     detected.get('state'),
        'professional_type': detected.get('professional_type'),
    }
    
    # Hierarchy filters
    for key, col in filter_map.items():
        val = filters.get(key, 'All')
        if val and val != 'All' and col and col in filtered.columns:
            filtered = filtered[filtered[col].astype(str).str.strip() == str(val).strip()]
            
    return filtered

def apply_tw_new_date_filter(df, detected, filters):
    """Apply primary date filter on created_at (Used for Charts/Tables)."""
    if df.empty:
        return df
        
    filtered = df.copy()
    date_col = detected.get('created_at')
    date_from = filters.get('date_from', '')
    date_to   = filters.get('date_to', '')
    
    if date_col and date_col in filtered.columns and (date_from or date_to):
        try:
            date_series = pd.to_datetime(filtered[date_col], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    mask = date_series >= df_from
                    filtered = filtered[mask.fillna(False)]
                    date_series = pd.to_datetime(filtered[date_col], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    df_to_end = df_to + timedelta(days=1)
                    mask = date_series < df_to_end
                    filtered = filtered[mask.fillna(False)]
        except Exception as e:
            logger.warning(f"[TW-NEW] Date filter error: {e}")
            
    return filtered

def apply_tw_new_filters(df, detected, filters):
    """Legacy wrapper for endpoints requiring both applied simultaneously."""
    df_hier = apply_tw_new_hierarchy_filters(df, detected, filters)
    return apply_tw_new_date_filter(df_hier, detected, filters)

# def apply_tw_new_filters(df, detected, filters):
#     """Apply hierarchy + date filters to dataframe."""
#     if df.empty:
#         return df
    
#     filtered = df.copy()
    
#     filter_map = {
#         'rm':        detected.get('rm'),
#         'ah':        detected.get('area_head'),
#         'asm':       detected.get('asm'),
#         'tl':        detected.get('tl'),
#         'executive': detected.get('executive'),
#         'branch':    detected.get('branch'),
#         'state':     detected.get('state'),
#         'professional_type': detected.get('professional_type'),
#     }
    
#     # Hierarchy filters
#     for key, col in filter_map.items():
#         val = filters.get(key, 'All')
#         if val and val != 'All' and col and col in filtered.columns:
#             filtered = filtered[filtered[col].astype(str).str.strip() == str(val).strip()]
    
#     # ── Date filter ──
#     date_col = detected.get('created_at')
#     date_from = filters.get('date_from', '')
#     date_to   = filters.get('date_to', '')
    
#     if date_col and date_col in filtered.columns and (date_from or date_to):
#         try:
#             date_series = pd.to_datetime(filtered[date_col], errors='coerce')
#             original_idx = filtered.index
            
#             if date_from:
#                 df_from = pd.to_datetime(date_from, errors='coerce')
#                 if pd.notna(df_from):
#                     mask = date_series >= df_from
#                     filtered = filtered[mask.fillna(False)]
#                     date_series = pd.to_datetime(filtered[date_col], errors='coerce')
            
#             if date_to:
#                 df_to = pd.to_datetime(date_to, errors='coerce')
#                 if pd.notna(df_to):
#                     df_to_end = df_to + timedelta(days=1)
#                     mask = date_series < df_to_end
#                     filtered = filtered[mask.fillna(False)]
#         except Exception as e:
#             logger.warning(f"[TW-NEW] Date filter error: {e}")
    
#     return filtered


def get_tw_new_filter_options(df, detected, current_filters=None):
    """Get filter options based on current filter selections."""
    opts = {}
    if df.empty:
        return opts
    
    if current_filters is None:
        current_filters = {}
    
    # Always return full RM list (independent)
    rm_col = detected.get('rm')
    if rm_col and rm_col in df.columns:
        opts['rm_list'] = sorted(df[rm_col].dropna().astype(str).str.strip().unique().tolist())
    
    # Apply RM + date filters to get child options
    filtered = apply_tw_new_filters(df, detected, current_filters)
    
    for key, col_key in [
        ('ah_list', 'area_head'), ('asm_list', 'asm'),
        ('tl_list', 'tl'), ('executive_list', 'executive'),
        ('branch_list', 'branch'), ('state_list', 'state'),
        ('professional_type_list', 'professional_type'),
    ]:
        col = detected.get(col_key)
        if col and col in filtered.columns:
            opts[key] = sorted(filtered[col].dropna().astype(str).str.strip().unique().tolist())
        else:
            opts[key] = []
    
    # ── Date range info ──
    date_col = detected.get('created_at')
    if date_col and date_col in df.columns:
        try:
            dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
            if not dates.empty:
                opts['date_min'] = dates.min().strftime('%Y-%m-%d')
                opts['date_max'] = dates.max().strftime('%Y-%m-%d')
        except Exception:
            opts['date_min'] = ''
            opts['date_max'] = ''
    else:
        opts['date_min'] = ''
        opts['date_max'] = ''
    
    return opts


# def build_tw_new_kpis(df, detected):
#     """Build KPI summary — handles text status columns."""
#     if df.empty:
#         return {
#             'total_loans': 0, 'total_logins': 0, 'total_approvals': 0,
#             'total_disbursements': 0, 'approval_rate': 0,
#             'disbursement_rate': 0, 'login_to_disb_rate': 0,
#             'total_branches': 0, 'total_states': 0,
#         }
    
#     login_col  = detected.get('login_count')  # may be None
#     appr_col   = detected.get('approval_count')
#     disb_col   = detected.get('disbursement_count')
#     date_col   = detected.get('created_at')
#     branch_col = detected.get('branch')
#     state_col  = detected.get('state')
    
#     total_loans = len(df)
    
#     # ── LOGINS: count rows with a valid Login Date OR all rows if no count column ──
#     if date_col and date_col in df.columns:
#         # Each row with a date = 1 login
#         total_logins = int(df[date_col].notna().sum())
#         # Filter out empty strings too
#         total_logins = int((df[date_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null']) == False).sum())
#     elif login_col and login_col in df.columns:
#         total_logins = int(pd.to_numeric(df[login_col], errors='coerce').fillna(0).sum())
#     else:
#         total_logins = total_loans
    
#     # ── APPROVALS: count rows where Sanction_verificationApproval indicates approval ──
#     total_approvals = 0
#     if appr_col and appr_col in df.columns:
#         appr_values = df[appr_col].astype(str).str.strip().str.lower()
#         # Match positive indicators
#         appr_mask = appr_values.isin([
#             'approved', 'approve', 'sanctioned', 'sanction', 'verified',
#             'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'
#         ])
#         # Also try numeric (1 = approved)
#         appr_numeric = pd.to_numeric(df[appr_col], errors='coerce')
#         appr_numeric_mask = appr_numeric > 0
        
#         total_approvals = int((appr_mask | appr_numeric_mask).sum())
    
#     # ── DISBURSEMENTS: count rows where Disbursement Status indicates disbursed ──
#     total_disbursements = 0
#     if disb_col and disb_col in df.columns:
#         disb_values = df[disb_col].astype(str).str.strip().str.lower()
#         disb_mask = disb_values.isin([
#             'disbursed', 'disburse', 'completed', 'done', 'paid',
#             'yes', '1', 'true', 'success'
#         ])
#         disb_numeric = pd.to_numeric(df[disb_col], errors='coerce')
#         disb_numeric_mask = disb_numeric > 0
        
#         total_disbursements = int((disb_mask | disb_numeric_mask).sum())
    
#     approval_rate = round((total_approvals / total_logins * 100), 1) if total_logins > 0 else 0
#     disbursement_rate = round((total_disbursements / total_approvals * 100), 1) if total_approvals > 0 else 0
#     login_to_disb_rate = round((total_disbursements / total_logins * 100), 1) if total_logins > 0 else 0
    
#     total_branches = df[branch_col].nunique() if branch_col and branch_col in df.columns else 0
#     total_states = df[state_col].nunique() if state_col and state_col in df.columns else 0
    
#     logger.info(f"[TW-NEW-KPI] loans={total_loans}, logins={total_logins}, "
#                 f"approvals={total_approvals}, disb={total_disbursements}")
    
#     return {
#         'total_loans': total_loans,
#         'total_logins': total_logins,
#         'total_approvals': total_approvals,
#         'total_disbursements': total_disbursements,
#         'approval_rate': approval_rate,
#         'disbursement_rate': disbursement_rate,
#         'login_to_disb_rate': login_to_disb_rate,
#         'total_branches': total_branches,
#         'total_states': total_states,
#     }

def build_tw_new_hierarchy_data(df, detected, col_key):
    """Build hierarchy data — uses row counts and status matching."""
    col = detected.get(col_key)
    appr_col = detected.get('approval_count')
    disb_col = detected.get('disbursement_count')
    date_col = detected.get('created_at')

    if not col or col not in df.columns or df.empty:
        logger.warning(f"[HIER] {col_key}: col={col!r}, found={col in df.columns if col else False}")
        return []

    df = df.copy()
    
    unique_count = df[col].nunique()
    logger.info(f"[HIER] {col_key}: groupby '{col}', {unique_count} unique values")
    
    if unique_count == 0:
        return []

    # ── Helper masks ──
    if appr_col and appr_col in df.columns:
        appr_vals = df[appr_col].astype(str).str.strip().str.lower()
        df['_is_approved'] = appr_vals.isin([
            'approved', 'approve', 'sanctioned', 'sanction', 'verified',
            'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'
        ]) | (pd.to_numeric(df[appr_col], errors='coerce') > 0)
    else:
        df['_is_approved'] = False
    
    if disb_col and disb_col in df.columns:
        disb_vals = df[disb_col].astype(str).str.strip().str.lower()
        df['_is_disbursed'] = disb_vals.isin([
            'disbursed', 'disburse', 'completed', 'done', 'paid',
            'yes', '1', 'true', 'success'
        ]) | (pd.to_numeric(df[disb_col], errors='coerce') > 0)
    else:
        df['_is_disbursed'] = False
    
    # ── Login indicator: row has a valid login date ──
    if date_col and date_col in df.columns:
        df['_has_login'] = ~df[date_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null'])
    else:
        df['_has_login'] = True  # all rows count as logins

    try:
        grouped = df.groupby(col).agg(
            count        = (col, 'size'),
            logins       = ('_has_login', 'sum'),
            approvals    = ('_is_approved', 'sum'),
            disbursements= ('_is_disbursed', 'sum'),
        ).reset_index()
        
        grouped = grouped.sort_values('logins', ascending=False)

        result = []
        for _, row in grouped.iterrows():
            name = str(row[col]).strip()
            if not name or name.lower() in ('nan', 'none', '', 'null'):
                continue

            logins        = int(row.get('logins', 0) or 0)
            approvals     = int(row.get('approvals', 0) or 0)
            disbursements = int(row.get('disbursements', 0) or 0)
            conv = round((disbursements / logins * 100), 1) if logins > 0 else 0

            result.append({
                'name':          name,
                'count':         int(row['count']),
                'logins':        logins,
                'approvals':     approvals,
                'disbursements': disbursements,
                'conversion':    conv,
            })

        logger.info(f"[HIER] {col_key}: ✅ returning {len(result)} items")
        return result

    except Exception as e:
        logger.error(f"[HIER] {col_key} ERROR: {e}\n{traceback.format_exc()}")
        return []

def build_tw_new_branch_data(df, detected):
    """Build branch-wise data — count-based."""
    branch_col = detected.get('branch')
    state_col  = detected.get('state')
    appr_col   = detected.get('approval_count')
    disb_col   = detected.get('disbursement_count')
    date_col   = detected.get('created_at')

    if not branch_col or branch_col not in df.columns or df.empty:
        logger.warning(f"[BRANCH] Skipped: branch_col={branch_col}")
        return []

    df = df.copy()

    # ── Helper masks ──
    if appr_col and appr_col in df.columns:
        appr_vals = df[appr_col].astype(str).str.strip().str.lower()
        df['_is_approved'] = appr_vals.isin([
            'approved', 'approve', 'sanctioned', 'sanction', 'verified',
            'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'
        ]) | (pd.to_numeric(df[appr_col], errors='coerce') > 0)
    else:
        df['_is_approved'] = False
    
    if disb_col and disb_col in df.columns:
        disb_vals = df[disb_col].astype(str).str.strip().str.lower()
        df['_is_disbursed'] = disb_vals.isin([
            'disbursed', 'disburse', 'completed', 'done', 'paid',
            'yes', '1', 'true', 'success'
        ]) | (pd.to_numeric(df[disb_col], errors='coerce') > 0)
    else:
        df['_is_disbursed'] = False
    
    if date_col and date_col in df.columns:
        df['_has_login'] = ~df[date_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null'])
    else:
        df['_has_login'] = True

    group_cols = [branch_col]
    if state_col and state_col in df.columns:
        group_cols.append(state_col)

    try:
        grp = df.groupby(group_cols).agg(
            total_loans   = (branch_col, 'size'),
            logins        = ('_has_login', 'sum'),
            approvals     = ('_is_approved', 'sum'),
            disbursements = ('_is_disbursed', 'sum'),
        ).reset_index()

        result = []
        for _, row in grp.iterrows():
            logins        = int(row.get('logins', row['total_loans']) or 0)
            approvals     = int(row.get('approvals', 0) or 0)
            disbursements = int(row.get('disbursements', 0) or 0)
            conv = round((disbursements / logins * 100), 1) if logins > 0 else 0

            result.append({
                'branch':        str(row[branch_col]).strip(),
                'state':         str(row[state_col]).strip() if state_col and state_col in row.index else '',
                'total_loans':   int(row['total_loans']),
                'logins':        logins,
                'approvals':     approvals,
                'disbursements': disbursements,
                'conversion':    conv,
            })

        result.sort(key=lambda x: x['logins'], reverse=True)
        logger.info(f"[BRANCH] ✅ {len(result)} branches built")
        return result

    except Exception as e:
        logger.error(f"[BRANCH] Error: {e}\n{traceback.format_exc()}")
        return []
    
def build_tw_new_date_trend(df, detected):
    """Build daily trend — uses Login Date."""
    date_col = detected.get('created_at')
    appr_col = detected.get('approval_count')
    disb_col = detected.get('disbursement_count')

    if not date_col or date_col not in df.columns or df.empty:
        return []

    try:
        df = df.copy()
        df['_date'] = pd.to_datetime(df[date_col], errors='coerce').dt.date
        df = df.dropna(subset=['_date'])

        if df.empty:
            return []

        # Build status masks
        if appr_col and appr_col in df.columns:
            appr_vals = df[appr_col].astype(str).str.strip().str.lower()
            df['_is_approved'] = appr_vals.isin([
                'approved', 'approve', 'sanctioned', 'sanction', 'verified',
                'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'
            ]) | (pd.to_numeric(df[appr_col], errors='coerce') > 0)
        else:
            df['_is_approved'] = False
        
        if disb_col and disb_col in df.columns:
            disb_vals = df[disb_col].astype(str).str.strip().str.lower()
            df['_is_disbursed'] = disb_vals.isin([
                'disbursed', 'disburse', 'completed', 'done', 'paid',
                'yes', '1', 'true', 'success'
            ]) | (pd.to_numeric(df[disb_col], errors='coerce') > 0)
        else:
            df['_is_disbursed'] = False

        grouped = df.groupby('_date').agg(
            count         = ('_date', 'size'),
            approvals     = ('_is_approved', 'sum'),
            disbursements = ('_is_disbursed', 'sum'),
        ).reset_index()
        
        grouped['logins'] = grouped['count']  # row count = login count
        grouped = grouped.sort_values('_date')

        result = []
        for _, row in grouped.iterrows():
            result.append({
                'date':          str(row['_date']),
                'count':         int(row['count']),
                'logins':        int(row['logins']),
                'approvals':     int(row['approvals']),
                'disbursements': int(row['disbursements']),
            })

        return result
    except Exception as e:
        logger.warning(f"[DATE-TREND] {e}")
        return []
    
def create_tw_new_charts(df, detected, date_trend=None):
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )

    if df.empty:
        return charts

    appr_col   = detected.get('approval_count')
    disb_col   = detected.get('disbursement_count')
    date_col   = detected.get('created_at')
    branch_col = detected.get('branch')
    state_col  = detected.get('state')
    rm_col     = detected.get('rm')
    asm_col    = detected.get('asm')
    tl_col     = detected.get('tl')

    df = df.copy()
    
    # ── Build status masks ──
    if appr_col and appr_col in df.columns:
        appr_vals = df[appr_col].astype(str).str.strip().str.lower()
        df['_is_approved'] = appr_vals.isin([
            'approved', 'approve', 'sanctioned', 'sanction', 'verified',
            'yes', '1', 'true', 'success', 'completed', 'done', 'pass', 'passed'
        ]) | (pd.to_numeric(df[appr_col], errors='coerce') > 0)
    else:
        df['_is_approved'] = False
    
    if disb_col and disb_col in df.columns:
        disb_vals = df[disb_col].astype(str).str.strip().str.lower()
        df['_is_disbursed'] = disb_vals.isin([
            'disbursed', 'disburse', 'completed', 'done', 'paid',
            'yes', '1', 'true', 'success'
        ]) | (pd.to_numeric(df[disb_col], errors='coerce') > 0)
    else:
        df['_is_disbursed'] = False
    
    if date_col and date_col in df.columns:
        df['_has_login'] = ~df[date_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null'])
    else:
        df['_has_login'] = True

    total_logins    = int(df['_has_login'].sum())
    total_approvals = int(df['_is_approved'].sum())
    total_disb      = int(df['_is_disbursed'].sum())

    # ── Safe grouping helper ──
    def safe_group(group_col, top_n=15, ascending=False):
        if not group_col or group_col not in df.columns:
            return pd.DataFrame()
        result = df.groupby(group_col).agg(
            count         = (group_col, 'size'),
            logins        = ('_has_login', 'sum'),
            approvals     = ('_is_approved', 'sum'),
            disbursements = ('_is_disbursed', 'sum'),
        ).reset_index()
        
        # Filter out empty names
        result = result[~result[group_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null'])]
        
        result = result.sort_values('logins', ascending=ascending)
        return result.tail(top_n) if ascending else result.head(top_n)

    # ── Funnel ──
    if total_logins > 0:
        try:
            fig = go.Figure(go.Funnel(
                y=['Logins', 'Sanctions (Approvals)', 'Disbursements'],
                x=[total_logins, total_approvals, total_disb],
                textinfo='value+percent initial',
                marker=dict(color=['#4361ee', '#00e396', '#ff6b35']),
                textfont=dict(color='white', size=13),
                connector=dict(line=dict(color='rgba(255,255,255,0.1)', width=1)),
            ))
            fig.update_layout(**cfg, title='Conversion Funnel')
            charts['funnel'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[CHART-FUNNEL] {e}")

    # ── Branch bar ──
    try:
        branch_grp = safe_group(branch_col, top_n=15)
        if not branch_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name='Logins', x=branch_grp[branch_col].tolist(),
                y=branch_grp['logins'].astype(int).tolist(),
                marker_color='rgba(67,97,238,0.8)',
                text=branch_grp['logins'].astype(int).tolist(),
                textposition='outside', textfont=dict(color='white', size=9),
            ))
            fig.add_trace(go.Bar(
                name='Sanctions', x=branch_grp[branch_col].tolist(),
                y=branch_grp['approvals'].astype(int).tolist(),
                marker_color='rgba(0,227,150,0.8)',
            ))
            fig.add_trace(go.Bar(
                name='Disbursements', x=branch_grp[branch_col].tolist(),
                y=branch_grp['disbursements'].astype(int).tolist(),
                marker_color='rgba(255,107,53,0.8)',
            ))
            fig.update_layout(**cfg, barmode='group', title='Branch Performance (Top 15)',
                              xaxis=dict(tickangle=-35))
            charts['branch_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-BRANCH] {e}")

    # ── State pie ──
    try:
        if state_col and state_col in df.columns:
            sg = df[~df[state_col].astype(str).str.strip().str.lower().isin(['','nan','none','null'])]
            state_grp = sg.groupby(state_col).size().sort_values(ascending=False).head(12)
            if not state_grp.empty:
                fig = px.pie(
                    names=state_grp.index.tolist(),
                    values=state_grp.values.tolist(),
                    hole=0.55, title='State Distribution',
                    color_discrete_sequence=px.colors.qualitative.Set3,
                )
                fig.update_layout(**cfg)
                fig.update_traces(textfont_color='white', textinfo='label+percent')
                charts['state_pie'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-STATE-PIE] {e}")

    # ── RM Horizontal ──
    try:
        rm_grp = safe_group(rm_col, top_n=20, ascending=True)
        if not rm_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(name='Logins', y=rm_grp[rm_col].tolist(),
                x=rm_grp['logins'].astype(int).tolist(), orientation='h',
                marker_color='rgba(67,97,238,0.8)'))
            fig.add_trace(go.Bar(name='Sanctions', y=rm_grp[rm_col].tolist(),
                x=rm_grp['approvals'].astype(int).tolist(), orientation='h',
                marker_color='rgba(0,227,150,0.8)'))
            fig.add_trace(go.Bar(name='Disbursements', y=rm_grp[rm_col].tolist(),
                x=rm_grp['disbursements'].astype(int).tolist(), orientation='h',
                marker_color='rgba(255,107,53,0.8)'))
            fig.update_layout(**cfg, barmode='group', title='RM Performance')
            charts['rm_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-RM] {e}")

    # ── Pipeline donut ──
    try:
        if total_logins > 0:
            not_approved = max(0, total_logins - total_approvals)
            pending_disb = max(0, total_approvals - total_disb)
            fig = px.pie(
                names=['Disbursed', 'Sanctioned (Pending)', 'Not Sanctioned'],
                values=[total_disb, pending_disb, not_approved],
                hole=0.6,
                color_discrete_map={
                    'Disbursed': '#00e396',
                    'Sanctioned (Pending)': '#ffd60a',
                    'Not Sanctioned': '#ef4444',
                },
                title='Pipeline Status',
            )
            fig.update_layout(**cfg)
            fig.update_traces(textfont_color='white')
            charts['pipeline_donut'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-PIPELINE] {e}")

    # ── ASM Bar ──
    try:
        asm_grp = safe_group(asm_col, top_n=15)
        if not asm_grp.empty:
            fig = px.bar(asm_grp, x=asm_col, y='logins',
                color='logins', color_continuous_scale=['#4361ee', '#00d4ff'],
                title='ASM Login Performance',
                labels={asm_col: 'ASM', 'logins': 'Logins'})
            fig.update_layout(**cfg, coloraxis_showscale=False, xaxis=dict(tickangle=-30))
            charts['asm_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-ASM] {e}")

    # ── TL Bar ──
    try:
        tl_grp = safe_group(tl_col, top_n=15)
        if not tl_grp.empty:
            fig = px.bar(tl_grp, x=tl_col, y='logins',
                color='logins', color_continuous_scale=['#7c3aed', '#f72585'],
                title='TL Performance',
                labels={tl_col: 'Team Leader', 'logins': 'Logins'})
            fig.update_layout(**cfg, coloraxis_showscale=False, xaxis=dict(tickangle=-30))
            charts['tl_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-TL] {e}")

    # ── State horizontal ──
    try:
        st_grp = safe_group(state_col, top_n=20, ascending=True)
        if not st_grp.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(name='Logins', y=st_grp[state_col].tolist(),
                x=st_grp['logins'].astype(int).tolist(), orientation='h',
                marker_color='rgba(67,97,238,0.8)'))
            fig.add_trace(go.Bar(name='Sanctions', y=st_grp[state_col].tolist(),
                x=st_grp['approvals'].astype(int).tolist(), orientation='h',
                marker_color='rgba(0,227,150,0.8)'))
            fig.add_trace(go.Bar(name='Disbursements', y=st_grp[state_col].tolist(),
                x=st_grp['disbursements'].astype(int).tolist(), orientation='h',
                marker_color='rgba(255,107,53,0.8)'))
            fig.update_layout(**cfg, barmode='group', title='State-wise Performance')
            charts['state_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception as e:
        logger.warning(f"[CHART-STATE-BAR] {e}")

    # ── Date trend chart ──
    if date_trend and len(date_trend) > 0:
        try:
            dates = [d['date'] for d in date_trend]
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=dates, y=[d['logins'] for d in date_trend],
                mode='lines+markers', name='Logins',
                line=dict(color='#4361ee', width=2.5), marker=dict(size=6),
                fill='tozeroy', fillcolor='rgba(67,97,238,0.08)',
            ))
            fig.add_trace(go.Scatter(
                x=dates, y=[d['approvals'] for d in date_trend],
                mode='lines+markers', name='Sanctions',
                line=dict(color='#00e396', width=2.5), marker=dict(size=6),
            ))
            fig.add_trace(go.Scatter(
                x=dates, y=[d['disbursements'] for d in date_trend],
                mode='lines+markers', name='Disbursements',
                line=dict(color='#ff6b35', width=2.5), marker=dict(size=6),
            ))
            fig.update_layout(**cfg, title='Daily Trend (Login Date)',
                              xaxis=dict(tickangle=-30))
            charts['date_trend'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception as e:
            logger.warning(f"[CHART-DATE-TREND] {e}")

    return charts

# ══════════════════════════════════════════════════════════════════════
#  ENHANCED COLUMN DETECTION FOR EMPLOYEE DATA
# ══════════════════════════════════════════════════════════════════════
 
def detect_employee_columns(df):
    """Enhanced detection for employee-centric columns."""
    if df.empty:
        return {}
    
    cols = {c.lower().strip(): c for c in df.columns}
    
    def find(names):
        for n in names:
            n_lower = n.lower().strip()
            for cl, actual in cols.items():
                if n_lower == cl or n_lower in cl or cl in n_lower:
                    return actual
        return None
    
    return {
        "employee_name":      find(["employee_name", "name", "emp_name", "fullname"]),
        "employee_id":        find(["employee_id", "emp_code", "emp_id", "code"]),
        "employee_type":      find(["type", "designation", "role", "position", "title"]),
        "rm_name":            find(["rm_name", "rm", "relationship_manager"]),
        "tl_name":            find(["tl_name", "team_lead", "tl"]),
        "asm_name":           find(["asm_name", "area_sales_manager", "asm"]),
        "branch":             find(["branch", "branch_name", "location"]),
        "monthly_login":      find(["sum", "total_login"]),
        "monthly_approval":   find(["monthly_approval", "approvals"]),
        "today_login":        find(["today_login", "login_today"]),
        "today_approval":     find(["today_approval", "approval_today"]),
        "disbursement":       find(["disbursement", "total_disbursement", "loan_disbursed"]),
        "performance_score":  find(["performance_score", "score", "rating"]),
        "survey_done":        find(["survey_done", "total_survey", "survey"]),
        "interested":         find(["interested", "total_interested"]),
        "not_interested":     find(["not_interested", "total_not_interested"]),
        "calling_done":       find(["calling_done", "total_calling", "calling"]),
        "kms_traveled":       find(["kms", "km", "distance", "total_kms"]),
        "loan_count":         find(["loan_count", "loans", "total_loans"]),
        "active_customers":   find(["active_customers", "customers"]),
        "conversion_rate":    find(["conversion_rate", "conversion", "success_rate"]),
    }
    
    
 
 
# ══════════════════════════════════════════════════════════════════════
#  BUILD EMPLOYEE LIST BY TYPE
# ══════════════════════════════════════════════════════════════════════
 
def get_employees_by_type(df, detected_cols, emp_type):
    """Filter employees by type (RM, TL, ASM, AH)."""
    if df.empty or not detected_cols:
        return []
    
    type_col = detected_cols.get('employee_type')
    name_col = detected_cols.get('employee_name')
    
    if not type_col or type_col not in df.columns:
        return []
    
    # Filter by employee type
    filtered = df[df[type_col].astype(str).str.strip().str.upper() == emp_type.upper()]
    
    if filtered.empty:
        return []
    
    employees = []
    for _, row in filtered.iterrows():
        emp_name = str(row.get(name_col, '')) if name_col and name_col in df.columns else 'Unknown'
        emp_id = str(row.get(detected_cols.get('employee_id'), '')) \
                 if detected_cols.get('employee_id') and detected_cols.get('employee_id') in df.columns \
                 else ''
        
        employees.append({
            'name': emp_name.strip(),
            'id': emp_id.strip(),
            'type': emp_type,
            'raw_row': row.to_dict()
        })
    
    return sorted(employees, key=lambda x: x['name'])
 
 
# ══════════════════════════════════════════════════════════════════════
#  BUILD EMPLOYEE TYPE SUMMARY
# ══════════════════════════════════════════════════════════════════════
 
def build_employee_type_summary(df, detected_cols, emp_type):
    """Build KPI summary for an employee type."""
    if df.empty:
        return {
            'type': emp_type,
            'count': 0,
            'total_disbursement': 0,
            'avg_score': 0,
            'total_logins': 0,
            'total_calls': 0,
        }
    
    type_col = detected_cols.get('employee_type')
    
    if not type_col or type_col not in df.columns:
        return {}
    
    filtered = df[df[type_col].astype(str).str.strip().str.upper() == emp_type.upper()]
    
    if filtered.empty:
        return {}
    
    summary = {
        'type': emp_type,
        'count': len(filtered),
    }
    
    # Sum/Average numeric columns
    numeric_fields = {
        'disbursement': ('total_disbursement', 'sum'),
        'performance_score': ('avg_score', 'mean'),
        'monthly_login': ('total_logins', 'sum'),
        'calling_done': ('total_calls', 'sum'),
        'survey_done': ('total_surveys', 'sum'),
        'loan_count': ('total_loans', 'sum'),
    }
    
    for field_key, (summary_key, method) in numeric_fields.items():
        col = detected_cols.get(field_key)
        if col and col in filtered.columns:
            vals = pd.to_numeric(filtered[col], errors='coerce').dropna()
            if len(vals) > 0:
                if method == 'sum':
                    summary[summary_key] = float(vals.sum())
                elif method == 'mean':
                    summary[summary_key] = round(float(vals.mean()), 2)
    
    return summary
 
 
# ══════════════════════════════════════════════════════════════════════
#  BUILD EMPLOYEE DETAIL CARD
# ══════════════════════════════════════════════════════════════════════
 
def build_employee_detail(df, detected_cols, emp_name, emp_type):
    """Build detailed KPI card for a specific employee."""
    if df.empty:
        return None
    
    type_col = detected_cols.get('employee_type')
    name_col = detected_cols.get('employee_name')
    
    if not type_col or type_col not in df.columns or not name_col or name_col not in df.columns:
        return None
    
    # Find the employee
    emp_df = df[
        (df[type_col].astype(str).str.strip().str.upper() == emp_type.upper()) &
        (df[name_col].astype(str).str.strip() == emp_name.strip())
    ]
    
    if emp_df.empty:
        return None
    
    row = emp_df.iloc[0]
    
    detail = {
        'name': emp_name,
        'type': emp_type,
        'type_label': EMPLOYEE_TYPES.get(emp_type, {}).get('label', emp_type),
    }
    
    # Extract all available fields
    field_mappings = {
        'employee_id': 'ID',
        'rm_name': 'Reports To (RM)',
        'tl_name': 'Reports To (TL)',
        'asm_name': 'Reports To (ASM)',
        'branch': 'Branch',
        'monthly_login': 'Monthly Logins',
        'monthly_approval': 'Monthly Approvals',
        'today_login': 'Today Logins',
        'today_approval': 'Today Approvals',
        'disbursement': 'Total Disbursement (₹)',
        'performance_score': 'Performance Score',
        'survey_done': 'Surveys Completed',
        'interested': 'Interested Customers',
        'not_interested': 'Not Interested',
        'calling_done': 'Calls Made',
        'kms_traveled': 'KMs Traveled',
        'loan_count': 'Total Loans',
        'active_customers': 'Active Customers',
        'conversion_rate': 'Conversion Rate (%)',
    }
    
    metrics = []
    for col_key, label in field_mappings.items():
        col = detected_cols.get(col_key)
        if col and col in df.columns:
            val = row.get(col)
            if pd.notna(val) and val != '' and val != 'nan':
                try:
                    num_val = float(val)
                    if num_val == 0 and col_key not in ['today_login', 'today_approval']:
                        continue
                    if col_key in ['disbursement', 'conversion_rate', 'performance_score']:
                        display_val = round(num_val, 2)
                    else:
                        display_val = int(num_val)
                    metrics.append({'label': label, 'value': display_val, 'key': col_key})
                except (ValueError, TypeError):
                    if str(val).strip():
                        metrics.append({'label': label, 'value': str(val).strip(), 'key': col_key})
    
    detail['metrics'] = metrics
    return detail
 
 
# ══════════════════════════════════════════════════════════════════════
#  CREATE EMPLOYEE TYPE COMPARISON CHARTS
# ══════════════════════════════════════════════════════════════════════
 
def create_employee_type_charts(df, detected_cols):
    """Create comparison charts across employee types."""
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )
    
    if df.empty:
        return charts
    
    type_col = detected_cols.get('employee_type')
    if not type_col or type_col not in df.columns:
        return charts
    
    # Chart 1: Employee count by type
    type_counts = df[type_col].astype(str).str.strip().str.upper().value_counts()
    if not type_counts.empty:
        colors_map = {
            'RM': '#3b82f6',
            'TL': '#8b5cf6',
            'ASM': '#06b6d4',
            'AH': '#f59e0b',
        }
        bar_colors = [colors_map.get(t, '#6366f1') for t in type_counts.index]
        
        fig1 = px.bar(
            x=type_counts.index,
            y=type_counts.values,
            color=type_counts.index,
            color_discrete_map=colors_map,
            title='Employee Count by Type',
            labels={'x': 'Employee Type', 'y': 'Count'},
        )
        fig1.update_layout(**cfg, coloraxis_showscale=False)
        charts['employee_count_bar'] = json.dumps(fig1, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Chart 2: Average performance by type
    disb_col = detected_cols.get('disbursement')
    if disb_col and disb_col in df.columns:
        df_copy = df.copy()
        df_copy[disb_col] = pd.to_numeric(df_copy[disb_col], errors='coerce')
        df_copy[type_col] = df_copy[type_col].astype(str).str.strip().str.upper()
        
        avg_disb = df_copy.groupby(type_col)[disb_col].sum().reset_index()
        
        if not avg_disb.empty:
            colors_map = {
                'RM': '#3b82f6',
                'TL': '#8b5cf6',
                'ASM': '#06b6d4',
                'AH': '#f59e0b',
            }
            
            fig2 = px.bar(
                avg_disb,
                x=type_col,
                y=disb_col,
                color=type_col,
                color_discrete_map=colors_map,
                title='Total Disbursement by Employee Type (₹)',
                labels={'x': 'Employee Type', disb_col: 'Total Disbursement'},
            )
            fig2.update_layout(**cfg, coloraxis_showscale=False)
            charts['disbursement_bar'] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Chart 3: Performance score distribution
    score_col = detected_cols.get('performance_score')
    if score_col and score_col in df.columns:
        df_copy = df.copy()
        df_copy[score_col] = pd.to_numeric(df_copy[score_col], errors='coerce')
        df_copy[type_col] = df_copy[type_col].astype(str).str.strip().str.upper()
        
        avg_score = df_copy.groupby(type_col)[score_col].mean().reset_index()
        
        if not avg_score.empty:
            colors_map = {
                'RM': '#3b82f6',
                'TL': '#8b5cf6',
                'ASM': '#06b6d4',
                'AH': '#f59e0b',
            }
            
            fig3 = px.bar(
                avg_score,
                x=type_col,
                y=score_col,
                color=type_col,
                color_discrete_map=colors_map,
                title='Average Performance Score by Type',
                labels={'x': 'Employee Type', score_col: 'Avg Score'},
            )
            fig3.update_layout(**cfg, coloraxis_showscale=False)
            charts['score_bar'] = json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder)
    
    return charts
 
 
# ══════════════════════════════════════════════════════════════════════
#  CREATE EMPLOYEE DETAIL CHARTS
# ══════════════════════════════════════════════════════════════════════
 
def create_employee_detail_charts(detail_data):
    """Create visualizations for individual employee detail."""
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )
    
    if not detail_data or 'metrics' not in detail_data:
        return charts
    
    metrics = detail_data['metrics']
    numeric_metrics = []
    
    for m in metrics:
        try:
            val = float(m['value'])
            numeric_metrics.append({
                'label': m['label'],
                'value': val,
                'key': m['key']
            })
        except (ValueError, TypeError):
            pass
    
    if numeric_metrics:
        # Top metrics bar chart
        labels = [m['label'] for m in numeric_metrics[:8]]
        values = [m['value'] for m in numeric_metrics[:8]]
        
        fig = px.bar(
            x=labels,
            y=values,
            color=values,
            color_continuous_scale=['#06b6d4', '#3b82f6'],
            title=f"Key Metrics - {detail_data['name']}",
            labels={'x': 'Metric', 'y': 'Value'},
        )
        fig.update_layout(**cfg, coloraxis_showscale=False, xaxis=dict(tickangle=-30))
        charts['employee_metrics'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    
    return charts
 
 
# ══════════════════════════════════════════════════════════════════════
#  LOAN DETAIL EXTRACTION
# ══════════════════════════════════════════════════════════════════════
 
def extract_employee_loans(loan_df, employee_name, employee_id=None, detected_cols=None):
    """Extract loans associated with an employee."""
    if loan_df.empty:
        return [], 0
    
    loans = []
    
    # Try to match by name or ID
    if detected_cols:
        emp_name_col = detected_cols.get('employee_name')
        emp_id_col = detected_cols.get('employee_id')
    else:
        emp_name_col = None
        emp_id_col = None
    
    # Search for loans
    for col in loan_df.columns:
        col_lower = col.lower()
        if 'employee' in col_lower or 'name' in col_lower:
            mask = loan_df[col].astype(str).str.strip() == employee_name.strip()
            if mask.any():
                matched_loans = loan_df[mask].head(100)
                for _, row in matched_loans.iterrows():
                    loans.append(row.to_dict())
                break
        elif 'empcode' in col_lower or 'emp_id' in col_lower:
            if employee_id:
                mask = loan_df[col].astype(str).str.strip() == employee_id.strip()
                if mask.any():
                    matched_loans = loan_df[mask].head(100)
                    for _, row in matched_loans.iterrows():
                        loans.append(row.to_dict())
                    break
    
    return loans, len(loans)
 
 
 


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
#  ↓↓↓ ALL YOUR EXISTING ROUTES STAY EXACTLY AS THEY ARE ↓↓↓
#
#  - /_health, /_reload-employees, /_acm-debug, /_api-logs-debug
#  - /login, /verify-otp, /logout
#  - /, /collection/home, /two-wheeler/home, /msme/home, /home, /admin
#  - All Enterprise Analytics routes
#  - All Collection routes (writeoff, bucket, visit, ah-report)
#  - All Two Wheeler routes (dashboard, stock, customers, professional)
#  - All MSME routes
#  - Generic /download/<module_key>
#  - All API Logs routes
#  - All Cluster Dashboard routes (already correct — no changes needed)
#  - All TW New Dashboard routes
#  - initialize_app() + dev server
#
#  NO CHANGES NEEDED in the route layer — the fix is ONLY in
#  load_cluster_csv() above.
# ══════════════════════════════════════════════════════════════════════
 
# ══════════════════════════════════════════════════════════════════════
#  EXPORT EMPLOYEE ANALYSIS
# ══════════════════════════════════════════════════════════════════════
 
def build_employee_export_data(df, detected_cols, emp_type=None):
    """Prepare employee data for export."""
    export_data = []
    
    if df.empty:
        return export_data
    
    type_col = detected_cols.get('employee_type')
    if not type_col or type_col not in df.columns:
        return export_data
    
    if emp_type:
        filtered = df[df[type_col].astype(str).str.strip().str.upper() == emp_type.upper()]
    else:
        filtered = df
    
    key_columns = [
        detected_cols.get('employee_name'),
        detected_cols.get('employee_id'),
        detected_cols.get('employee_type'),
        detected_cols.get('branch'),
        detected_cols.get('disbursement'),
        detected_cols.get('performance_score'),
        detected_cols.get('monthly_login'),
        detected_cols.get('calling_done'),
        detected_cols.get('loan_count'),
    ]
    
    export_cols = [c for c in key_columns if c and c in filtered.columns]
    
    return filtered[export_cols].head(5000).to_dict(orient='records')
# ======================================================================
# CLUSTER DASHBOARD - DATA FUNCTIONS
# ======================================================================




def load_cluster_csv():
    """Load, normalize and cache the cluster CSV natively."""
    cache_key = 'cluster_dashboard'
    if cache_key in _cache:
        return _cache[cache_key].copy()

    try:
        try:
            headers = {'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv,*/*'}
            resp = requests.get(CLUSTER_CSV_URL, headers=headers, timeout=60)
            resp.raise_for_status()
            # ── FIX: FORCE dtype=str ──
            raw_df = pd.read_csv(StringIO(resp.text), low_memory=False, dtype=str)
        except Exception:
            raw_df = pd.read_csv(CLUSTER_CSV_URL, low_memory=False, dtype=str)

        if raw_df.empty: return pd.DataFrame()

        raw_df.columns = raw_df.columns.str.strip()
        col_exact = {c: c for c in raw_df.columns}
        col_lower = {c.lower(): c for c in raw_df.columns}
        def _normalize_col_name(s): return ''.join(ch for ch in str(s).lower() if ch.isalnum())
        col_norm  = {_normalize_col_name(c): c for c in raw_df.columns}

        rename_map = {}
        for internal_key, csv_col in CLUSTER_COL_MAP.items():
            if csv_col in col_exact: rename_map[csv_col] = internal_key
            elif csv_col.lower() in col_lower: rename_map[col_lower[csv_col.lower()]] = internal_key
            elif _normalize_col_name(csv_col) in col_norm: rename_map[col_norm[_normalize_col_name(csv_col)]] = internal_key
            elif _normalize_col_name(internal_key) in col_norm: rename_map[col_norm[_normalize_col_name(internal_key)]] = internal_key

        df = raw_df.rename(columns=rename_map)

        for col in CLUSTER_SUM_COLS:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col].astype(str).str.replace(r'[^\d.-]', '', regex=True), errors='coerce').fillna(0)
            else:
                df[col] = 0.0

        string_cols = ['cluster_name', 'cluster_code', 'mis_code','mis_name', 'executive_code', 'executive_name', 'bucket', 'loan_no']
        for col in string_cols:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip().replace(['nan', 'None', ''], 'Unknown')

        if 'ReceiptDate' in df.columns:
            df['ReceiptDate'] = pd.to_datetime(df['ReceiptDate'], errors='coerce')

        _cache[cache_key] = df
        return df.copy()

    except Exception as e:
        return pd.DataFrame()



def safe_float(val):
    """Safely convert any value to float."""
    try:
        v = float(val)
        return 0.0 if (pd.isna(v) or np.isinf(v)) else v
    except Exception:
        return 0.0

def inject_dynamic_cluster_visits(
    bucket_rows, cluster_summary, kpis, totals, df_master, 
    date_from, date_to, show_all, cluster, bucket, mis, executive,
    mis_rows=None, exec_rows=None
):
    """Dynamically applies Date & UI filters to the Visit CSV using NATIVE CSV Data."""
    visit_df = load_data('visit_new')
    if visit_df.empty: return

    v_date_col = _find_ReceiptDate_col(visit_df)
    if not show_all and (date_from or date_to):
        v_filtered_tmp, _ = _apply_date_filter(visit_df, v_date_col, date_from, date_to)
        v_filtered = v_filtered_tmp.copy()
    else:
        v_filtered = visit_df.copy()

    if v_filtered.empty:
        if kpis is not None: kpis['total_visits'] = 0
        if totals is not None: totals['no_of_visit'] = 0
        for r in (bucket_rows or []): r['no_of_visit'] = 0
        for r in (cluster_summary or []): r['no_of_visit'] = 0
        for r in (mis_rows or []): r['no_of_visit'] = 0
        for r in (exec_rows or []): r['no_of_visit'] = 0
        return

    import re
    v_col_norm = {re.sub(r'[^a-z0-9]', '', str(c).lower()): c for c in v_filtered.columns}
    v_visit_col = next((v_col_norm[c] for c in ['noofvisit', 'noofvisitcount', 'visits', 'totalvisit', 'visit'] if c in v_col_norm), None)

    if v_visit_col and v_visit_col in v_filtered.columns:
        v_filtered['_v_val'] = pd.to_numeric(v_filtered[v_visit_col], errors='coerce').fillna(0)
    else:
        v_filtered['_v_val'] = 1

    def get_native(candidates):
        col = next((v_col_norm[c] for c in candidates if c in v_col_norm), None)
        if col and col in v_filtered.columns:
            return v_filtered[col].replace(['', 'nan', 'NaN', 'None', 'null'], 'Unknown').fillna('Unknown').astype(str).str.strip()
        return pd.Series(['Unknown'] * len(v_filtered), index=v_filtered.index)

    v_filtered['_cluster'] = get_native(['clusterdisplayname', 'clustername', 'cluster']).str.lower()
    v_filtered['_bucket']  = get_native(['buckets', 'bucket', 'bucketname']).str.lower()
    v_filtered['_mis']     = get_native(['miscode', 'misusername', 'missrfccode']).str.lower()
    v_filtered['_exec']    = get_native(['executivecode', 'empcode', 'executivesrfccode']).str.lower()
    v_filtered['_mis_n']   = get_native(['misdisplayname', 'misname'])
    v_filtered['_exec_n']  = get_native(['sname', 'executivename', 'executive'])

    def ui_filt(df, col, val):
        if val and str(val).strip().lower() != 'all' and col in df.columns:
            return df[df[col].astype(str).str.lower() == str(val).strip().lower()]
        return df

    v_filtered = ui_filt(v_filtered, '_mis', mis)
    v_filtered = ui_filt(v_filtered, '_exec', executive)
    v_filtered = ui_filt(v_filtered, '_cluster', cluster)
    v_filtered = ui_filt(v_filtered, '_bucket', bucket)

    true_total = int(v_filtered['_v_val'].sum())
    if kpis is not None: kpis['total_visits'] = true_total
    if totals is not None: totals['no_of_visit'] = true_total

    # ── SAFE MAPPING LOGIC ──

    # A. MULTI-KEY MAPPING FOR BUCKET ROWS (cluster_name x bucket)
    if bucket_rows is not None:
        bkt_agg = v_filtered.groupby(['_cluster', '_bucket'])['_v_val'].sum().to_dict()
        orig_cases = v_filtered.groupby(['_cluster', '_bucket'])[['_cluster', '_bucket']].first().to_dict('index')

        existing_bkt = set()
        for row in bucket_rows:
            c = str(row.get('cluster_name', '')).strip().lower()
            b = str(row.get('bucket', '')).strip().lower()
            existing_bkt.add((c, b))
            row['no_of_visit'] = bkt_agg.get((c, b), 0)

        for (c, b), val in bkt_agg.items():
            if (c, b) not in existing_bkt and val > 0:
                new_row = {col: 0.0 for col in CLUSTER_SUM_COLS}
                
                # Fetch original exact casing for UI display
                c_disp = orig_cases.get((c,b), {}).get('_cluster', c.title())
                b_disp = orig_cases.get((c,b), {}).get('_bucket', b.title())
                
                # Assign BOTH the Cluster and the Bucket to prevent drill-down bug!
                new_row['cluster_name'] = 'Unknown' if c in ['unknown', 'nan', 'none', ''] else c_disp
                new_row['bucket'] = 'Unknown' if b in ['unknown', 'nan', 'none', ''] else b_disp
                new_row['no_of_visit'] = val
                bucket_rows.append(new_row)

    # B. SINGLE-KEY MAPPING FOR EVERYTHING ELSE
    def map_visits(group_col, target_rows, row_key, name_col=None, display_key=None, format_func=str.title):
        if target_rows is None: return
        
        v_filtered['_temp_key'] = v_filtered[group_col].astype(str).str.lower()
        agg = v_filtered.groupby('_temp_key')['_v_val'].sum().to_dict()
        
        name_map = {}
        if name_col:
            name_map = v_filtered.groupby('_temp_key')[name_col].first().to_dict()
        
        existing = set()
        for row in target_rows:
            k = str(row.get(row_key, '')).strip().lower()
            existing.add(k)
            row['no_of_visit'] = agg.get(k, 0)
            
        for k, val in agg.items():
            if k not in existing and val > 0:
                new_row = {col: 0.0 for col in CLUSTER_SUM_COLS}
                
                orig_vals = v_filtered[v_filtered['_temp_key'] == k][group_col]
                disp_val = orig_vals.iloc[0] if not orig_vals.empty else format_func(k)
                if k in ['unknown', 'nan', 'none', '']: disp_val = 'Unknown'
                
                new_row[row_key] = disp_val
                
                if display_key:
                    mapped_name = name_map.get(k, disp_val)
                    if str(mapped_name).lower() in ['unknown', 'nan', 'none', '']: mapped_name = disp_val
                    new_row[display_key] = mapped_name
                
                new_row['no_of_visit'] = val
                target_rows.append(new_row)

    map_visits('_cluster', cluster_summary, 'cluster_name', format_func=str.title)
    map_visits('_mis', mis_rows, 'mis_code', name_col='_mis_n', display_key='mis_name', format_func=str.upper)
    map_visits('_exec', exec_rows, 'executive_code', name_col='_exec_n', display_key='executive_name', format_func=str.title)

# def inject_dynamic_cluster_visits(
#     bucket_rows, cluster_summary, kpis, totals, df_master, 
#     date_from, date_to, show_all, cluster, bucket, mis, executive,
#     mis_rows=None, exec_rows=None
# ):
#     """Dynamically applies Date & UI filters to the Visit CSV using NATIVE CSV Data."""
#     visit_df = load_data('visit_new')
#     if visit_df.empty: return

#     # 1. Apply Date Filter exactly like AH Report does
#     v_date_col = _find_ReceiptDate_col(visit_df)
#     if not show_all and (date_from or date_to):
#         v_filtered_tmp, _ = _apply_date_filter(visit_df, v_date_col, date_from, date_to)
#         v_filtered = v_filtered_tmp.copy()
#     else:
#         v_filtered = visit_df.copy()

#     # If date filter results in 0 rows, zero out everything
#     if v_filtered.empty:
#         if kpis is not None: kpis['total_visits'] = 0
#         if totals is not None: totals['no_of_visit'] = 0
#         for r in (bucket_rows or []): r['no_of_visit'] = 0
#         for r in (cluster_summary or []): r['no_of_visit'] = 0
#         for r in (mis_rows or []): r['no_of_visit'] = 0
#         for r in (exec_rows or []): r['no_of_visit'] = 0
#         return

#     import re
#     # Normalize column names (removes spaces, underscores, and makes lowercase)
#     v_col_norm = {re.sub(r'[^a-z0-9]', '', str(c).lower()): c for c in v_filtered.columns}
#     v_visit_col = next((v_col_norm[c] for c in ['noofvisit', 'noofvisitcount', 'visits', 'totalvisit', 'visit'] if c in v_col_norm), None)

#     if v_visit_col and v_visit_col in v_filtered.columns:
#         v_filtered['_v_val'] = pd.to_numeric(v_filtered[v_visit_col], errors='coerce').fillna(0)
#     else:
#         v_filtered['_v_val'] = 1

#     # ── THE GENIUS FIX: READ DIRECTLY FROM YOUR UPDATED SQL/CSV ──
#     # Because you added the codes in SQL, we just grab them directly!
#     def get_native(candidates):
#         col = next((v_col_norm[c] for c in candidates if c in v_col_norm), None)
#         if col and col in v_filtered.columns:
#             return v_filtered[col].replace(['', 'nan', 'NaN', 'None', 'null'], 'Unknown').fillna('Unknown').astype(str).str.strip()
#         return pd.Series(['Unknown'] * len(v_filtered), index=v_filtered.index)

#     # Grabbing exact aliases from your SQL
#     v_filtered['_cluster'] = get_native(['clusterdisplayname', 'clustername', 'cluster']).str.lower()
#     v_filtered['_bucket']  = get_native(['buckets', 'bucket', 'bucketname']).str.lower()
    
#     # Grab the exact Codes you added
#     v_filtered['_mis']     = get_native(['miscode', 'misusername', 'missrfccode']).str.lower()
#     v_filtered['_exec']    = get_native(['executivecode', 'empcode', 'executivesrfccode']).str.lower()
    
#     # Grab the Names for the UI
#     v_filtered['_mis_n']   = get_native(['misdisplayname', 'misname'])
#     v_filtered['_exec_n']  = get_native(['sname', 'executivename', 'executive'])

#     # 3. Apply standard UI filters
#     def ui_filt(df, col, val):
#         if val and str(val).strip().lower() != 'all' and col in df.columns:
#             return df[df[col].astype(str).str.lower() == str(val).strip().lower()]
#         return df

#     v_filtered = ui_filt(v_filtered, '_mis', mis)
#     v_filtered = ui_filt(v_filtered, '_exec', executive)
#     v_filtered = ui_filt(v_filtered, '_cluster', cluster)
#     v_filtered = ui_filt(v_filtered, '_bucket', bucket)

#     # 4. Calculate True Sub-Totals 
#     true_total = int(v_filtered['_v_val'].sum())
#     if kpis is not None: kpis['total_visits'] = true_total
#     if totals is not None: totals['no_of_visit'] = true_total

#     # 5. SAFE MAPPING LOGIC
#     def map_visits(group_col, target_rows, row_key, name_col=None, display_key=None, format_func=str.title):
#         if target_rows is None: return
        
#         v_filtered['_temp_key'] = v_filtered[group_col].astype(str).str.lower()
#         agg = v_filtered.groupby('_temp_key')['_v_val'].sum().to_dict()
        
#         name_map = {}
#         if name_col:
#             name_map = v_filtered.groupby('_temp_key')[name_col].first().to_dict()
        
#         existing = set()
#         for row in target_rows:
#             k = str(row.get(row_key, '')).strip().lower()
#             existing.add(k)
#             row['no_of_visit'] = agg.get(k, 0)
            
#         for k, val in agg.items():
#             if k not in existing and val > 0:
#                 new_row = {c: 0.0 for c in CLUSTER_SUM_COLS}
                
#                 orig_vals = v_filtered[v_filtered['_temp_key'] == k][group_col]
#                 disp_val = orig_vals.iloc[0] if not orig_vals.empty else format_func(k)
#                 if k in ['unknown', 'nan', 'none', '']: disp_val = 'Unknown'
                
#                 new_row[row_key] = disp_val
                
#                 if display_key:
#                     mapped_name = name_map.get(k, disp_val)
#                     if str(mapped_name).lower() in ['unknown', 'nan', 'none', '']: mapped_name = disp_val
#                     new_row[display_key] = mapped_name
                
#                 new_row['no_of_visit'] = val
#                 target_rows.append(new_row)

#     map_visits('_bucket', bucket_rows, 'bucket', format_func=str.title)
#     map_visits('_cluster', cluster_summary, 'cluster_name', format_func=str.title)
#     map_visits('_mis', mis_rows, 'mis_code', name_col='_mis_n', display_key='mis_name', format_func=str.upper)
#     map_visits('_exec', exec_rows, 'executive_code', name_col='_exec_n', display_key='executive_name', format_func=str.title)

 
def filter_cluster_df(df, date_from=None, date_to=None, show_all=False, cluster=None, bucket=None, mis=None, executive=None):
    if df.empty: return df
    dff = df.copy()
    
    # ── 1. DATE FILTER ──
    if not show_all and (date_from or date_to) and 'ReceiptDate' in dff.columns:
        try:
            date_series = pd.to_datetime(dff['ReceiptDate'], errors='coerce')
            if date_from:
                df_from = pd.to_datetime(date_from, errors='coerce')
                if pd.notna(df_from):
                    dff = dff[date_series >= df_from]
                    date_series = pd.to_datetime(dff['ReceiptDate'], errors='coerce')
            if date_to:
                df_to = pd.to_datetime(date_to, errors='coerce')
                if pd.notna(df_to):
                    df_to_end = df_to + timedelta(days=1)
                    dff = dff[date_series < df_to_end]
        except Exception:
            pass

    # ── 2. UI FILTERS (CASE INSENSITIVE MATCHING) ──
    if cluster and str(cluster).strip().lower() != 'all' and 'cluster_name' in dff.columns:
        dff = dff[dff['cluster_name'].astype(str).str.strip().str.lower() == str(cluster).strip().lower()]
        
    if bucket and str(bucket).strip().lower() != 'all' and 'bucket' in dff.columns:
        dff = dff[dff['bucket'].astype(str).str.strip().str.lower() == str(bucket).strip().lower()]
        
    if mis and str(mis).strip().lower() != 'all' and 'mis_code' in dff.columns:
        dff = dff[dff['mis_code'].astype(str).str.strip().str.lower() == str(mis).strip().lower()]
        
    if executive and str(executive).strip().lower() != 'all' and 'executive_code' in dff.columns:
        dff = dff[dff['executive_code'].astype(str).str.strip().str.lower() == str(executive).strip().lower()]

    return dff

def agg_cluster(dff, *group_keys):
    """Aggregate numeric columns grouped by group_keys."""
    if dff is None or dff.empty:
        logger.warning(f"[AGG] Empty DataFrame passed")
        return []

    keys = [k for k in group_keys if k and k in dff.columns]
    if not keys:
        logger.error(f"[AGG] ❌ None of {group_keys} found in columns!")
        logger.error(f"[AGG] Available: {dff.columns.tolist()}")
        return []

    cols = [c for c in CLUSTER_SUM_COLS if c in dff.columns]
    if not cols:
        logger.warning(f"[AGG] No numeric columns found")
        return []

    try:
        logger.info(f"[AGG] Grouping by {keys} | summing {len(cols)} numeric cols")
        
        agg_df = dff.copy()
        
        # Replace empty strings/NaN with 'Unknown' for grouping
        for k in keys:
            agg_df[k] = agg_df[k].astype(str).str.strip()
            agg_df[k] = agg_df[k].replace(['', 'nan', 'None'], 'Unknown')

        # ✅ CRITICAL: Use as_index=False to keep group keys in result
        g = agg_df.groupby(keys, as_index=False)[cols].sum(numeric_only=True)
        
        logger.info(f"[AGG] Groupby returned: {len(g)} groups with columns: {g.columns.tolist()}")

        rows = []
        for _, r in g.iterrows():
            row = {}
            
            # ✅ ENSURE GROUP KEYS ARE ADDED
            for k in keys:
                val = r.get(k)
                if pd.isna(val):
                    row[k] = 'Unknown'
                else:
                    row[k] = str(val).strip()
                logger.debug(f"[AGG] Added key '{k}': {row[k]}")
            
            # Add numeric columns
            for c in CLUSTER_SUM_COLS:
                row[c] = safe_float(r.get(c, 0))
            
            rows.append(row)

        logger.info(f"[AGG] ✅ Built {len(rows)} rows with keys: {keys}")
        if rows:
            logger.info(f"[AGG] Sample row keys: {list(rows[0].keys())}")
        return rows

    except Exception as e:
        logger.error(f"[AGG] ❌ Error: {e}")
        logger.error(traceback.format_exc())
        return []

def cluster_totals(rows):
    """Sum all numeric columns across all rows."""
    totals = {c: 0.0 for c in CLUSTER_SUM_COLS}
    for r in rows:
        for c in CLUSTER_SUM_COLS:
            totals[c] = totals.get(c, 0.0) + safe_float(r.get(c, 0))
    return totals


def cluster_kpis(rows):
    """Build KPI dict from aggregated rows."""
    t = cluster_totals(rows)
    rb = safe_float(t.get('rollback_count', 0))
    return {
        'total_visits':       safe_float(t.get('no_of_visit', 0)),
        'total_emi_received': safe_float(t.get('no_of_emi_received', 0)),
        'total_pos':          safe_float(t.get('pos', 0)),
        'total_collection':   safe_float(t.get('collection_amount', 0)),
        'total_rollback':     rb,
        'total_roll_back':    rb,
        'total_rollback_pos': safe_float(t.get('rollback_pos', 0)),
        'total_fund_loan':    safe_float(t.get('fund_loan_collection', 0)),
        'total_sme_pl':       safe_float(t.get('sme_pl_collection', 0)),
        # ── NEW: Added SME & PL POS ──
        'total_sme_pl_pos':   safe_float(t.get('sme_pol', 0)),
    }


def get_cluster_request_params():
    """Extract all filter params safely, catching JS nulls/undefined."""
    date_from = request.args.get('date_from', '').strip()
    date_to   = request.args.get('date_to', '').strip()
    
    # Explicit dates OVERRIDE the 'show_all' button
    if date_from or date_to:
        show_all = False
    else:
        show_all_val = request.args.get('show_all')
        show_all = (show_all_val != '0')  # Default to True unless explicitly 0

    # Safely clean out 'null', 'undefined', and 'all' sent from frontend JS
    def clean_param(key):
        val = request.args.get(key, '').strip()
        if not val or val.lower() in ('null', 'none', 'undefined', 'all'):
            return None
        return val

    cluster   = clean_param('cluster')
    bucket    = clean_param('bucket')
    mis       = clean_param('mis')
    executive = clean_param('executive')
    
    return show_all, date_from, date_to, cluster, bucket, mis, executive


#  EMPLOYEE / AUTH HELPERS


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
    """Load CSV with 5-minute cache and FORCE strings to prevent scientific notation."""
    if key in _cache:
        age = (datetime.now() - _cache[key]['time']).seconds
        if age < 300:
            return _cache[key]['df'].copy()

    url = CSV_URLS.get(key)
    if not url: return pd.DataFrame()

    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        
        # ── FIX: FORCE dtype=str TO PREVENT LOAN NUMBER CORRUPTION ──
        df = pd.read_csv(StringIO(response.text), low_memory=False, dtype=str)
        df.columns = df.columns.str.strip()

        for col in df.columns:
            if any(k in col.lower() for k in ['date', 'time']):
                df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d').fillna('')

        df = df.fillna('')
        _cache[key] = {'df': df, 'time': datetime.now()}
        return df.copy()
    except Exception as e:
        logger.error(f"[LOAD] Error loading '{key}': {e}")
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
    priority = ['AmountDepositDate', 'ReceiptDate', 'ActionDate', 'UpdateDate', 'Date']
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


def _find_ReceiptDate_col(df):
    if df.empty:
        return None
    exact_candidates = [
       'ReceiptDate',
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
        
        # ── FIXED: Safely map 'pos' directly to the CSV's 'POS' column ──
        'pos':                  find_col(df, 'pos', 'POS', 'total_pos', 'principal'),
        
        'collection_amount':    find_col(df, 'collection_amount', 'Total_collection'),
        'roll_back_no':         find_col(df, 'RollBack_Count'),
        'roll_back_pos':        find_col(df, 'RollBack_POS'),
        
        # ── FIXED: Map actual_pos to POS_WITH_EMI_RECEIVED so we don't lose that metric! ──
        'actual_pos':           find_col(df, 'actual_pos', 'actual_p', 'POS_WITH_EMI_RECEIVED'),
        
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
        'AmountDepositDate', 'amountdepositdate', 'ReceiptDate',
        'ReceiptDate', 'depositdate', 'deposit_date',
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
    visit_df = load_data('visit_new')
      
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

    date_col = _find_ReceiptDate_col(df)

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

    # ── OVERRIDE VISITS USING THE NEW CSV ──
    if not visit_df.empty:
        v_date_col = _find_ReceiptDate_col(visit_df)
        v_filtered, _ = _apply_date_filter(visit_df, v_date_col, date_from, date_to)
        v_col_map = _build_col_map(v_filtered)
        
        # 1. Calculate TRUE total visits directly from CSV before bucket logic drops them
        visit_col_key = v_col_map.get('no_of_visit')
        if visit_col_key and visit_col_key in v_filtered.columns:
            true_total_visits = int(pd.to_numeric(v_filtered[visit_col_key], errors='coerce').fillna(0).sum())
        else:
            true_total_visits = len(v_filtered)
            
        v_bucket_rows = _extract_bucket_rows(v_filtered, v_col_map)
        
        # 2. Create dictionary to map the visit counts by bucket
        new_visits_map = {r['bucket']: r.get('no_of_visit', 0) for r in v_bucket_rows}
        
        # 3. Calculate how many visits were lost due to missing/empty buckets
        mapped_total = sum(new_visits_map.values())
        lost_visits = max(0, true_total_visits - mapped_total)
        
        # 4. Inject into primary bucket rows and add lost visits to 0-30 bucket
        for row in bucket_rows:
            bkt = row['bucket']
            if bkt in new_visits_map:
                row['no_of_visit'] = new_visits_map[bkt]
            # Ensure the math perfectly matches the Visit CSV total
            if bkt == '0-30' and lost_visits > 0:
                row['no_of_visit'] += lost_visits

    # Re-compute totals so the Total Visit KPI automatically uses the new numbers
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


    date_col = _find_ReceiptDate_col(df)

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

            app.logger.info(f"OTP Generated | Emp Code: {emp_code} | Email: {email} | OTP: {otp}")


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
#  ENHANCED TWO WHEELER ROUTES
# ══════════════════════════════════════════════════════════════════════
# Add these routes to your Flask app after the existing two wheeler routes

# Import the new functions at the top of your main file:
# from enhanced_two_wheeler_module import (
#     detect_employee_columns, get_employees_by_type,
#     build_employee_type_summary, build_employee_detail,
#     create_employee_type_charts, create_employee_detail_charts,
#     extract_employee_loans, build_employee_export_data,
#     EMPLOYEE_TYPES
# )

@app.route('/two-wheeler/enterprise-analytics')
@login_required
@department_required('two_wheeler')
def enterprise_analytics():
    """Main enterprise dashboard with employee filtering."""
    emp = session.get('employee', {})
    df = load_data('two_wheeler_stockk')
    
    if df.empty:
        return render_template('enterprise_analytics.html',
            module_name='🏢 Enterprise Analytics',
            employee_name=emp.get('name', ''),
            employee_types=EMPLOYEE_TYPES,
            employee_summaries={},
            charts={},
            total_employees=0,
            total_disbursement=0,
            avg_performance=0,
            back_url=get_back_url(),
            current_date=datetime.now().strftime('%B %d, %Y'),
        )
    
    detected_cols = detect_employee_columns(df)
    charts = create_employee_type_charts(df, detected_cols)
    
    # Build summaries for each employee type
    employee_summaries = {}
    total_disbursement = 0
    score_values = []
    
    for emp_type in ['RM', 'TL', 'ASM', 'AH']:
        summary = build_employee_type_summary(df, detected_cols, emp_type)
        if summary:
            employee_summaries[emp_type] = summary
            total_disbursement += summary.get('total_disbursement', 0)
            if 'avg_score' in summary and summary['avg_score'] > 0:
                score_values.append(summary['avg_score'])
    
    avg_performance = sum(score_values) / len(score_values) if score_values else 0
    total_employees = sum(s.get('count', 0) for s in employee_summaries.values())
    
    return render_template('enterprise_analytics.html',
        module_name='🏢 Enterprise Analytics Dashboard',
        employee_name=emp.get('name', ''),
        employee_types=EMPLOYEE_TYPES,
        employee_summaries=employee_summaries,
        charts=charts,
        total_employees=total_employees,
        total_disbursement=round(total_disbursement, 2),
        avg_performance=round(avg_performance, 2),
        detected_cols=detected_cols,
        back_url=get_back_url(),
        current_date=datetime.now().strftime('%B %d, %Y'),
        is_admin=emp.get('is_admin', False),
    )


@app.route('/two-wheeler/employee-type/<emp_type>')
@login_required
@department_required('two_wheeler')
def employee_type_view(emp_type):
    """View all employees of a specific type."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return "Invalid employee type", 404
    
    emp = session.get('employee', {})
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return render_template('employee_type_view.html',
            employee_type=emp_type,
            type_info=EMPLOYEE_TYPES.get(emp_type, {}),
            employees=[],
            summary={},
            charts={},
            employee_name=emp.get('name', ''),
            back_url=url_for('enterprise_analytics'),
            current_date=datetime.now().strftime('%B %d, %Y'),
        )
    
    detected_cols = detect_employee_columns(df)
    employees = get_employees_by_type(df, detected_cols, emp_type.upper())
    summary = build_employee_type_summary(df, detected_cols, emp_type.upper())
    
    # Create charts for this employee type
    type_df = df[df[detected_cols.get('employee_type')].astype(str).str.strip().str.upper() == emp_type.upper()] \
              if detected_cols.get('employee_type') and detected_cols.get('employee_type') in df.columns \
              else pd.DataFrame()
    
    charts = {}
    cfg = dict(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font_family='DM Sans',
        font_color='#e8edf5',
        margin=dict(t=30, b=40, l=50, r=20),
    )
    
    # Top performers by disbursement
    disb_col = detected_cols.get('disbursement')
    name_col = detected_cols.get('employee_name')
    if disb_col and disb_col in type_df.columns and name_col and name_col in type_df.columns:
        type_df_copy = type_df.copy()
        type_df_copy[disb_col] = pd.to_numeric(type_df_copy[disb_col], errors='coerce')
        top_performers = type_df_copy.nlargest(15, disb_col)[[name_col, disb_col]]
        
        if not top_performers.empty:
            fig = px.bar(
                top_performers,
                y=name_col,
                x=disb_col,
                orientation='h',
                color=disb_col,
                color_continuous_scale=['#06b6d4', '#22c55e'],
                title=f'Top 15 {emp_type}s by Disbursement',
                labels={disb_col: 'Disbursement (₹)', name_col: 'Employee'},
            )
            fig.update_layout(**cfg, coloraxis_showscale=False, yaxis=dict(autorange='reversed'))
            charts['top_performers'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Performance score distribution
    score_col = detected_cols.get('performance_score')
    if score_col and score_col in type_df.columns and name_col and name_col in type_df.columns:
        type_df_copy = type_df.copy()
        type_df_copy[score_col] = pd.to_numeric(type_df_copy[score_col], errors='coerce')
        top_scores = type_df_copy.nlargest(15, score_col)[[name_col, score_col]]
        
        if not top_scores.empty:
            fig = px.bar(
                top_scores,
                y=name_col,
                x=score_col,
                orientation='h',
                color=score_col,
                color_continuous_scale=['#f59e0b', '#22c55e'],
                title=f'Top 15 {emp_type}s by Performance Score',
                labels={score_col: 'Score', name_col: 'Employee'},
            )
            fig.update_layout(**cfg, coloraxis_showscale=False, yaxis=dict(autorange='reversed'))
            charts['top_performers_score'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    
    return render_template('employee_type_view.html',
        employee_type=emp_type.upper(),
        type_info=EMPLOYEE_TYPES.get(emp_type.upper(), {}),
        employees=employees,
        summary=summary,
        charts=charts,
        total_count=len(employees),
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=url_for('enterprise_analytics'),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


@app.route('/two-wheeler/employee/<emp_type>/<emp_name>')
@login_required
@department_required('two_wheeler')
def employee_detail(emp_type, emp_name):
    """Detailed view for a specific employee."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return "Invalid employee type", 404
    
    emp = session.get('employee', {})
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return "No employee data available", 404
    
    detected_cols = detect_employee_columns(df)
    detail = build_employee_detail(df, detected_cols, emp_name, emp_type.upper())
    
    if not detail:
        return "Employee not found", 404
    
    charts = create_employee_detail_charts(detail)
    
    # Try to load loan details if available
    loan_df = load_data('two_wheeler_customer')  # or your loans CSV
    loans, loan_count = extract_employee_loans(loan_df, emp_name, detected_cols=detected_cols)
    
    return render_template('employee_detail.html',
        employee_detail=detail,
        charts=charts,
        loans=loans,
        loan_count=loan_count,
        employee_name=emp.get('name', ''),
        is_admin=emp.get('is_admin', False),
        back_url=url_for('employee_type_view', emp_type=emp_type.upper()),
        current_date=datetime.now().strftime('%B %d, %Y'),
    )


@app.route('/api/two-wheeler/employee-type-summary/<emp_type>')
@login_required
@department_required('two_wheeler')
def api_employee_type_summary(emp_type):
    """JSON API: Employee type summary."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return jsonify({'error': 'Invalid employee type'}), 400
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return jsonify({'error': 'No data available'}), 404
    
    detected_cols = detect_employee_columns(df)
    employees = get_employees_by_type(df, detected_cols, emp_type.upper())
    summary = build_employee_type_summary(df, detected_cols, emp_type.upper())
    
    return jsonify({
        'success': True,
        'employee_type': emp_type.upper(),
        'summary': summary,
        'employees': employees,
        'count': len(employees),
    })


@app.route('/api/two-wheeler/employee-detail/<emp_type>/<emp_name>')
@login_required
@department_required('two_wheeler')
def api_employee_detail(emp_type, emp_name):
    """JSON API: Detailed employee metrics."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return jsonify({'error': 'Invalid employee type'}), 400
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return jsonify({'error': 'No data available'}), 404
    
    detected_cols = detect_employee_columns(df)
    detail = build_employee_detail(df, detected_cols, emp_name, emp_type.upper())
    
    if not detail:
        return jsonify({'error': 'Employee not found'}), 404
    
    return jsonify({
        'success': True,
        'detail': detail,
    })


@app.route('/api/two-wheeler/employee-search')
@login_required
@department_required('two_wheeler')
def api_employee_search():
    """JSON API: Search employees."""
    query = request.args.get('q', '').strip().lower()
    emp_type = request.args.get('type', '').upper()
    
    if not query or len(query) < 2:
        return jsonify({'results': [], 'count': 0})
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return jsonify({'results': [], 'count': 0})
    
    detected_cols = detect_employee_columns(df)
    name_col = detected_cols.get('employee_name')
    type_col = detected_cols.get('employee_type')
    
    if not name_col:
        return jsonify({'results': [], 'count': 0})
    
    # Filter by query
    mask = df[name_col].astype(str).str.lower().str.contains(query, na=False, regex=False)
    
    # Filter by type if provided
    if emp_type in ['RM', 'TL', 'ASM', 'AH'] and type_col and type_col in df.columns:
        mask &= df[type_col].astype(str).str.strip().str.upper() == emp_type
    
    results_df = df[mask].head(20)
    
    results = []
    for _, row in results_df.iterrows():
        results.append({
            'name': str(row.get(name_col, '')).strip(),
            'type': str(row.get(type_col, '')).strip().upper() if type_col else 'Unknown',
            'branch': str(row.get(detected_cols.get('branch'), '')) if detected_cols.get('branch') else '',
        })
    
    return jsonify({
        'results': results,
        'count': len(results),
        'query': query,
    })


@app.route('/api/two-wheeler/employee-comparison')
@login_required
@department_required('two_wheeler')
def api_employee_comparison():
    """JSON API: Compare multiple employees."""
    emp_names = request.args.getlist('employees')
    emp_type = request.args.get('type', '').upper()
    
    if not emp_names or emp_type not in ['RM', 'TL', 'ASM', 'AH']:
        return jsonify({'error': 'Invalid parameters'}), 400
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return jsonify({'error': 'No data available'}), 404
    
    detected_cols = detect_employee_columns(df)
    
    comparison_data = []
    for emp_name in emp_names[:10]:  # Limit to 10 employees
        detail = build_employee_detail(df, detected_cols, emp_name, emp_type)
        if detail:
            comparison_data.append(detail)
    
    return jsonify({
        'success': True,
        'employees': comparison_data,
        'count': len(comparison_data),
        'employee_type': emp_type,
    })


@app.route('/download/employee-analytics/<emp_type>')
@login_required
@department_required('two_wheeler')
def download_employee_analytics(emp_type):
    """Download employee analytics for a specific type."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return "Invalid employee type", 404
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return "No data available", 404
    
    detected_cols = detect_employee_columns(df)
    export_data = build_employee_export_data(df, detected_cols, emp_type.upper())
    
    if not export_data:
        return "No data for this employee type", 404
    
    out = BytesIO()
    export_df = pd.DataFrame(export_data)
    
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        export_df.to_excel(writer, sheet_name='Employees', index=False)
        
        # Summary sheet
        summary = build_employee_type_summary(df, detected_cols, emp_type.upper())
        pd.DataFrame([summary]).to_excel(writer, sheet_name='Summary', index=False)
    
    out.seek(0)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    fname = f"employee_analytics_{emp_type.lower()}_{ts}.xlsx"
    
    return send_file(
        out, download_name=fname, as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


@app.route('/download/employee-detail/<emp_type>/<emp_name>')
@login_required
@department_required('two_wheeler')
def download_employee_detail(emp_type, emp_name):
    """Download detailed report for a specific employee."""
    if emp_type.upper() not in ['RM', 'TL', 'ASM', 'AH']:
        return "Invalid employee type", 404
    
    df = load_data('two_wheeler_stock')
    
    if df.empty:
        return "No data available", 404
    
    detected_cols = detect_employee_columns(df)
    detail = build_employee_detail(df, detected_cols, emp_name, emp_type.upper())
    
    if not detail:
        return "Employee not found", 404
    
    out = BytesIO()
    
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        # Employee details
        detail_df = pd.DataFrame(detail['metrics'])
        detail_df.to_excel(writer, sheet_name='Employee Detail', index=False)
        
        # Raw data
        type_col = detected_cols.get('employee_type')
        name_col = detected_cols.get('employee_name')
        
        if type_col and name_col:
            emp_df = df[
                (df[type_col].astype(str).str.strip().str.upper() == emp_type.upper()) &
                (df[name_col].astype(str).str.strip() == emp_name.strip())
            ]
            
            if not emp_df.empty:
                emp_df.to_excel(writer, sheet_name='Raw Data', index=False)
    
    out.seek(0)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    safe_name = emp_name.replace(' ', '_').lower()
    fname = f"employee_detail_{emp_type.lower()}_{safe_name}_{ts}.xlsx"
    
    return send_file(
        out, download_name=fname, as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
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
    date_from = request.args.get('date_from', '').strip()
    date_to   = request.args.get('date_to', '').strip()
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    if date_from or date_to:
        show_all = False
    else:
        show_all = request.args.get('show_all', '1') == '1'

    if show_all:
        date_from = date_to = ''
    elif not date_from and not date_to:
        date_from = date_to = yesterday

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
    date_from = request.args.get('date_from', '').strip()
    date_to   = request.args.get('date_to', '').strip()
    
    if date_from or date_to:
        show_all = False
    else:
        show_all = request.args.get('show_all', '1') == '1'
        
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



@app.route('/api/ah-report/hourly')
@login_required
@department_required('collection')
def api_ah_hourly():

    print("\n" + "="*100)
    print("HOURLY API STARTED")

    try:
        date_from = request.args.get('date_from')

        print("Received date_from:", date_from)

        df = load_data('hour_visit')  # your csv key

        print("CSV Loaded Successfully")
        print("Total Rows:", len(df))
        print("Columns:", list(df.columns))

        print("\nFirst 10 Rows:")
        print(df.head(10).to_string())

        if df.empty:
            print("ERROR: DataFrame is Empty")
            return jsonify([])

        print("\nDepositDate dtype BEFORE:")
        print(df['DepositDate'].dtype)

        df['DepositDate'] = pd.to_datetime(
            df['DepositDate'],
            errors='coerce'
        )

        print("\nDepositDate dtype AFTER:")
        print(df['DepositDate'].dtype)

        print("\nDate Range:")
        print("Min:", df['DepositDate'].min())
        print("Max:", df['DepositDate'].max())

        target_date = pd.to_datetime(date_from).date()

        print("\nTarget Date:", target_date)

        df['DateOnly'] = df['DepositDate'].dt.date

        print("\nUnique Dates Found:")
        print(sorted(df['DateOnly'].dropna().unique())[:20])

        result = df[df['DateOnly'] == target_date]

        print("\nMatching Rows:", len(result))

        if not result.empty:
            print("\nMatching Data:")
            print(result.head(20).to_string())
        else:
            print("\nNO DATA FOUND FOR DATE:", target_date)

        response = result[
            ['Hour', 'TotalRecords']
        ].sort_values('Hour')

        print("\nFinal Response:")
        print(response.to_string())

        print("Returning Rows:", len(response))
        print("="*100)

        return jsonify(response.to_dict('records'))

    except Exception as e:

        import traceback

        print("\n" + "="*100)
        print("ERROR OCCURRED")
        print("Exception:", str(e))
        traceback.print_exc()
        print("="*100)

        return jsonify({
            "error": str(e)
        }), 500

@app.route('/api/ah-report/hourly-compare')
@login_required
@department_required('collection')
def api_ah_hourly_compare():

    date_str = request.args.get('date')
    hour = int(request.args.get('hour'))

    df = load_data('hour_visit')

    if df.empty:
        return jsonify([])

    df['DepositDate'] = pd.to_datetime(
        df['DepositDate'],
        errors='coerce'
    )

    selected = pd.to_datetime(date_str)

    start = selected - pd.Timedelta(days=3)

    result = df[
        (df['DepositDate'] >= start) &
        (df['DepositDate'] <= selected) &
        (df['Hour'] == hour)
    ][['DepositDate', 'Hour', 'TotalRecords']]

    return jsonify(
        result.sort_values('DepositDate')
              .to_dict('records')
    )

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
#  CLUSTER DASHBOARD — ROUTES
# ══════════════════════════════════════════════════════════════════════

# ======================================================================
# CLUSTER DASHBOARD - ROUTES
# ======================================================================

@app.route('/cluster-dashboard')
@login_required
@department_required('collection')
def cluster_dashboard():
    emp = session.get('employee', {})
    show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()

    df = load_cluster_csv()
    original_rows = len(df)

    # ── SECURITY LOCK (Translates Emp Code to Cluster Name) ──
    is_admin = emp.get('is_admin', False)
    emp_code = str(emp.get('code', '')).strip().upper()
    enforced_cluster = None
    
    if not is_admin and emp_code:
        if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
            match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
            if not match.empty:
                enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
        if not enforced_cluster:
            enforced_cluster = emp_code 

    if enforced_cluster:
        cluster = enforced_cluster  
    # ─────────────────────────────────────────────────────────

    if df.empty:
        return render_template('cluster_dashboard.html',
            module_name='Cluster Dashboard', current_date=datetime.now().strftime('%d %b %Y'),
            date_from='', date_to='', yesterday='', clusters=[], buckets=[],
            cluster_summary=[], bucket_rows=[], totals={c: 0 for c in CLUSTER_SUM_COLS},
            kpis={'total_visits': 0, 'total_collection': 0}, back_url=get_back_url(),
            employee_name=emp.get('name', ''), is_admin=is_admin,
            filter_info={'filtered_rows': 0, 'original_rows': 0}, enumerate=enumerate,
            enforced_cluster=enforced_cluster, 
            mis_summary=[] # <-- Safely defaults to empty
        )

    dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

    bucket_rows = agg_cluster(dff, 'cluster_name', 'bucket')
    cluster_summary = agg_cluster(dff, 'cluster_name')
    
    # ── CALCULATE MIS CARDS FOR THE LOCKED/SELECTED CLUSTER ──
    mis_summary = agg_cluster(dff, 'mis_code')
    if 'mis_name' in dff.columns and mis_summary:
        name_map = dff[dff['mis_name'] != ''].groupby('mis_code')['mis_name'].first().to_dict()
        for r in mis_summary:
            r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))
    # ─────────────────────────────────────────────────────────

    totals = cluster_totals(bucket_rows)
    kpis = cluster_kpis(bucket_rows)
    
    inject_dynamic_cluster_visits(
        bucket_rows, cluster_summary, kpis, totals, df, 
        date_from, date_to, show_all, cluster, bucket, mis, executive,
        mis_rows=mis_summary 
    )

    clusters = sorted([str(c) for c in df['cluster_name'].dropna().unique() if str(c).strip() not in ('', 'nan', 'Unknown')]) if 'cluster_name' in df.columns else []
    buckets = sorted([str(b) for b in df['bucket'].dropna().unique() if str(b).strip() not in ('', 'nan', 'Unknown')]) if 'bucket' in df.columns else []

    return render_template('cluster_dashboard.html',
        module_name='Cluster Dashboard',
        current_date=datetime.now().strftime('%d %b %Y'),
        date_from=date_from, date_to=date_to,
        yesterday=(datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'),
        show_all=show_all, clusters=clusters, buckets=buckets,
        cluster_summary=cluster_summary, 
        mis_summary=mis_summary, # <-- Passed to UI
        bucket_rows=bucket_rows,
        totals=totals, kpis=kpis, back_url=get_back_url(),
        employee_name=emp.get('name', ''), is_admin=is_admin,
        filter_info={'filtered_rows': len(dff), 'original_rows': original_rows},
        enumerate=enumerate,
        enforced_cluster=enforced_cluster
    )

@app.route('/api/cluster-dashboard/filter')
@login_required
@department_required('collection')
def api_cluster_filter():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()
        
        df = load_cluster_csv()
        original_rows = len(df)

        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        emp_code = str(emp.get('code', '')).strip().upper()
        enforced_cluster = None
        if not is_admin and emp_code:
            if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
                match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
                if not match.empty: enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
            if not enforced_cluster: enforced_cluster = emp_code 
        if enforced_cluster: cluster = enforced_cluster

        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        bucket_rows = agg_cluster(dff, 'cluster_name', 'bucket')
        cluster_summary = agg_cluster(dff, 'cluster_name')
        
        # ── CALCULATE MIS CARDS ──
        mis_summary = agg_cluster(dff, 'mis_code')
        if 'mis_name' in dff.columns and mis_summary:
            name_map = dff[dff['mis_name'] != ''].groupby('mis_code')['mis_name'].first().to_dict()
            for r in mis_summary:
                r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

        totals = cluster_totals(bucket_rows)
        kpis = cluster_kpis(bucket_rows)
        
        inject_dynamic_cluster_visits(
            bucket_rows, cluster_summary, kpis, totals, df, 
            date_from, date_to, show_all, cluster, bucket, mis, executive,
            mis_rows=mis_summary
        )

        return jsonify({
            'success': True, 'bucket_rows': bucket_rows, 'cluster_summary': cluster_summary,
            'mis_summary': mis_summary, # <-- Sent back to UI
            'totals': totals, 'kpis': kpis,
            'filter_info': {'filtered_rows': len(dff), 'original_rows': original_rows},
            'enforced_cluster': enforced_cluster
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# @app.route('/cluster-dashboard')
# @login_required
# @department_required('collection')
# def cluster_dashboard():
#     emp = session.get('employee', {})
#     show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()

#     df = load_cluster_csv()
#     original_rows = len(df)

#     # ── SECURITY LOCK (Translates Emp Code to Cluster Name) ──
#     is_admin = emp.get('is_admin', False)
#     emp_code = str(emp.get('code', '')).strip().upper()
#     enforced_cluster = None
    
#     if not is_admin and emp_code:
#         # Scan the DataFrame to find their assigned Cluster Name
#         if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
#             match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
#             if not match.empty:
#                 enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
#         # Fallback if no exact match found
#         if not enforced_cluster:
#             enforced_cluster = emp_code 

#     if enforced_cluster:
#         cluster = enforced_cluster  # Forcefully overwrite any requested Cluster
#     # ─────────────────────────────────────────────────────────

#     if df.empty:
#         return render_template('cluster_dashboard.html',
#             module_name='Cluster Dashboard', current_date=datetime.now().strftime('%d %b %Y'),
#             date_from='', date_to='', yesterday='', clusters=[], buckets=[],
#             cluster_summary=[], bucket_rows=[], totals={c: 0 for c in CLUSTER_SUM_COLS},
#             kpis={'total_visits': 0, 'total_collection': 0}, back_url=get_back_url(),
#             employee_name=emp.get('name', ''), is_admin=is_admin,
#             filter_info={'filtered_rows': 0, 'original_rows': 0}, enumerate=enumerate,
#             enforced_cluster=enforced_cluster
#         )

#     dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

#     bucket_rows = agg_cluster(dff, 'cluster_name', 'bucket')
#     cluster_summary = agg_cluster(dff, 'cluster_name')
#     totals = cluster_totals(bucket_rows)
#     kpis = cluster_kpis(bucket_rows)
    
#     inject_dynamic_cluster_visits(bucket_rows, cluster_summary, kpis, totals, df, date_from, date_to, show_all, cluster, bucket, mis, executive)

#     clusters = sorted([str(c) for c in df['cluster_name'].dropna().unique() if str(c).strip() not in ('', 'nan', 'Unknown')]) if 'cluster_name' in df.columns else []
#     buckets = sorted([str(b) for b in df['bucket'].dropna().unique() if str(b).strip() not in ('', 'nan', 'Unknown')]) if 'bucket' in df.columns else []

#     return render_template('cluster_dashboard.html',
#         module_name='Cluster Dashboard',
#         current_date=datetime.now().strftime('%d %b %Y'),
#         date_from=date_from, date_to=date_to,
#         yesterday=(datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'),
#         show_all=show_all, clusters=clusters, buckets=buckets,
#         cluster_summary=cluster_summary, bucket_rows=bucket_rows,
#         totals=totals, kpis=kpis, back_url=get_back_url(),
#         employee_name=emp.get('name', ''), is_admin=is_admin,
#         filter_info={'filtered_rows': len(dff), 'original_rows': original_rows},
#         enumerate=enumerate,
#         enforced_cluster=enforced_cluster  # Pass to HTML
#     )

# @app.route('/api/cluster-dashboard/filter')
# @login_required
# @department_required('collection')
# def api_cluster_filter():
#     try:
#         emp = session.get('employee', {})
#         show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()
        
#         df = load_cluster_csv()
#         original_rows = len(df)

#         # ── SECURITY LOCK ──
#         is_admin = emp.get('is_admin', False)
#         emp_code = str(emp.get('code', '')).strip().upper()
#         enforced_cluster = None
#         if not is_admin and emp_code:
#             if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
#                 match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
#                 if not match.empty: enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
#             if not enforced_cluster: enforced_cluster = emp_code 
#         if enforced_cluster: cluster = enforced_cluster

#         dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

#         bucket_rows = agg_cluster(dff, 'cluster_name', 'bucket')
#         cluster_summary = agg_cluster(dff, 'cluster_name')
#         totals = cluster_totals(bucket_rows)
#         kpis = cluster_kpis(bucket_rows)
        
#         inject_dynamic_cluster_visits(bucket_rows, cluster_summary, kpis, totals, df, date_from, date_to, show_all, cluster, bucket, mis, executive)

#         return jsonify({
#             'success': True, 'bucket_rows': bucket_rows, 'cluster_summary': cluster_summary,
#             'totals': totals, 'kpis': kpis,
#             'filter_info': {'filtered_rows': len(dff), 'original_rows': original_rows},
#             'enforced_cluster': enforced_cluster
#         })
#     except Exception as e:
#         return jsonify({'success': False, 'error': str(e)})


@app.route('/api/cluster-dashboard/mis')
@login_required
@department_required('collection')
def api_cluster_mis():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, _, _ = get_cluster_request_params()
        
        df = load_cluster_csv()

        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        emp_code = str(emp.get('code', '')).strip().upper()
        enforced_cluster = None
        if not is_admin and emp_code:
            if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
                match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
                if not match.empty: enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
            if not enforced_cluster: enforced_cluster = emp_code 
        if enforced_cluster: cluster = enforced_cluster

        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket)

        mis_rows = agg_cluster(dff, 'mis_code')
        if 'mis_name' in dff.columns and mis_rows:
            name_map = dff[dff['mis_name'] != ''].groupby('mis_code')['mis_name'].first().to_dict()
            for r in mis_rows: r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

        totals = cluster_totals(mis_rows)
        inject_dynamic_cluster_visits(None, None, None, totals, df, date_from, date_to, show_all, cluster, bucket, None, None, mis_rows=mis_rows)
        mis_rows.sort(key=lambda x: x.get('collection_amount', 0), reverse=True)

        return jsonify({'success': True, 'mis_rows': mis_rows, 'totals': totals, 'count': len(mis_rows)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    

@app.route('/api/cluster-dashboard/executive')
@login_required
@department_required('collection')
def api_cluster_executive():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, _ = get_cluster_request_params()
        
        df = load_cluster_csv()

        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        emp_code = str(emp.get('code', '')).strip().upper()
        enforced_cluster = None
        if not is_admin and emp_code:
            if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
                match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
                if not match.empty: enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
            if not enforced_cluster: enforced_cluster = emp_code 
        if enforced_cluster: cluster = enforced_cluster

        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis)

        exec_rows = agg_cluster(dff, 'executive_code')
        if 'executive_name' in dff.columns and exec_rows:
            name_map = dff[dff['executive_name'] != ''].groupby('executive_code')['executive_name'].first().to_dict()
            for r in exec_rows: r['executive_name'] = name_map.get(r.get('executive_code', ''), r.get('executive_code', ''))

        totals = cluster_totals(exec_rows)
        inject_dynamic_cluster_visits(None, None, None, totals, df, date_from, date_to, show_all, cluster, bucket, mis, None, exec_rows=exec_rows)
        exec_rows.sort(key=lambda x: x.get('executive_name', ''))

        return jsonify({'success': True, 'exec_rows': exec_rows, 'totals': totals, 'count': len(exec_rows)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    

@app.route('/api/cluster-dashboard/loan-detail')
@login_required
@department_required('collection')
def api_cluster_loan_detail():
    try:
        show_all, date_from, date_to, cluster, bucket, mis, executive = \
            get_cluster_request_params()

        df  = load_cluster_csv()
        original_count = len(df)
        
        logger.info(f"[LOAN-DETAIL] Loaded {original_count} rows from CSV")
        logger.info(f"[LOAN-DETAIL] CSV columns: {df.columns.tolist()}")
        
        dff = filter_cluster_df(
            df, date_from, date_to, show_all, cluster, bucket, mis, executive)
        
        logger.info(f"[LOAN-DETAIL] After filters: {len(dff)} rows")

        # ── Display columns — must match the renamed internal names ──
        display_cols = [
            'loan_no', 'loan_type', 'product_details', 'bucket',
            'pos', 'amount_deposit', 'collection_amount', 'emi',
            'ReceiptDate', 'process_status', 'write_off',
            'rollback_count', 'rollback_pos', 'no_of_visit',
            'no_of_emi_received', 'fund_loan_visit',
            'fund_loan_collection', 'sme_pl_collection',
            'executive_name', 'executive_code',
            'mis_code', 'cluster_name', 'cluster_code',
        ]
        
        # ── Check which columns actually exist ──
        available = [c for c in display_cols if c in dff.columns]
        missing = [c for c in display_cols if c not in dff.columns]
        
        logger.info(f"[LOAN-DETAIL] Available columns: {available}")
        if missing:
            logger.warning(f"[LOAN-DETAIL] Missing columns: {missing}")
        
        if not available:
            logger.error(f"[LOAN-DETAIL] ❌ NO COLUMNS FOUND!")
            logger.info(f"[LOAN-DETAIL] Actual df.columns: {dff.columns.tolist()}")
            return jsonify({
                'success': False,
                'error': 'No data columns found',
                'actual_columns': dff.columns.tolist(),
                'expected_columns': display_cols,
            }), 500

        # ── Build records from filtered data ──
        records = []
        for _, row in dff[available].head(1000).iterrows():
            rec = {}
            for c in available:
                val = row.get(c)
                
                # Handle NaN/None
                try:
                    if pd.isna(val):
                        rec[c] = '—'
                        continue
                except Exception:
                    pass
                
                # Format dates
                if hasattr(val, 'strftime'):
                    rec[c] = val.strftime('%Y-%m-%d')
                # Format numbers
                elif isinstance(val, (int, float)):
                    if pd.isna(val):
                        rec[c] = 0
                    else:
                        rec[c] = round(float(val), 2)
                # Format strings
                else:
                    rec[c] = str(val).strip() if val else '—'
            
            records.append(rec)

        logger.info(f"[LOAN-DETAIL] ✅ Built {len(records)} records with {len(available)} columns")
        
        return jsonify({
            'success': True,
            'records': records,
            'columns': available,
            'count': len(dff),
            'shown': len(records),
        })

    except Exception as e:
        logger.error(f"[LOAN-DETAIL] Exception: {e}")
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': str(e),
        }), 500


@app.route('/_cluster-columns-debug')
@login_required
def cluster_columns_debug():
    """Debug endpoint to verify column renaming."""
    try:
        df = load_cluster_csv()
        
        if df.empty:
            return jsonify({'error': 'CSV failed to load'})
        
        # Check what columns we have
        actual_cols = df.columns.tolist()
        
        # Build reverse lookup for CLUSTER_COL_MAP
        internal_names = list(CLUSTER_COL_MAP.keys())
        
        # Check which internal names exist in df
        found = {ic: ic in df.columns for ic in internal_names}
        
        return jsonify({
            'total_rows': len(df),
            'total_cols': len(actual_cols),
            'actual_columns': actual_cols[:20],  # First 20
            'sample_columns': actual_cols,
            'internal_names_requested': internal_names[:15],
            'internal_names_found': {k: v for k, v in found.items() if v},
            'internal_names_missing': {k: v for k, v in found.items() if not v},
            'sample_data': df[actual_cols[:5]].head(3).to_dict(orient='records'),
        })
    except Exception as e:
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500
    
@app.route('/api/cluster-dashboard/refresh')
@login_required
@department_required('collection')
def api_cluster_refresh():
    """Force reload CSV from Metabase."""
    if 'cluster_dashboard' in _cache:
        del _cache['cluster_dashboard']
        msg = 'Cluster cache cleared - will reload on next request'
    else:
        msg = 'No cluster cache found'
    # Reload immediately
    df = load_cluster_csv()
    return jsonify({
        'success': True,
        'message': msg,
        'rows_loaded': len(df),
    })


@app.route('/download/cluster-dashboard')
@login_required
@department_required('collection')
def download_cluster_dashboard():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()

        df = load_cluster_csv()

        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        emp_code = str(emp.get('code', '')).strip().upper()
        enforced_cluster = None
        if not is_admin and emp_code:
            if 'cluster_code' in df.columns and 'cluster_name' in df.columns:
                match = df[df['cluster_code'].astype(str).str.strip().str.upper() == emp_code]
                if not match.empty: enforced_cluster = str(match['cluster_name'].iloc[0]).strip()
            if not enforced_cluster: enforced_cluster = emp_code 
        if enforced_cluster: cluster = enforced_cluster

        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        out = BytesIO()
        with pd.ExcelWriter(out, engine='openpyxl') as writer:
            brows = agg_cluster(dff, 'cluster_name', 'bucket')
            crows = agg_cluster(dff, 'cluster_name')
            mrows = agg_cluster(dff, 'mis_code') if 'mis_code' in dff.columns else []
            erows = agg_cluster(dff, 'executive_code') if 'executive_code' in dff.columns else []

            inject_dynamic_cluster_visits(brows, crows, None, None, df, date_from, date_to, show_all, cluster, bucket, mis, executive, mrows, erows)

            if brows: pd.DataFrame(brows).to_excel(writer, sheet_name='Cluster Bucket', index=False)
            if crows: pd.DataFrame(crows).to_excel(writer, sheet_name='Cluster Summary', index=False)
            if mrows: pd.DataFrame(mrows).to_excel(writer, sheet_name='MIS Summary', index=False)
            if erows: pd.DataFrame(erows).to_excel(writer, sheet_name='Executive Summary', index=False)

            export_df = dff.rename(columns=CLUSTER_COL_MAP)
            export_df.to_excel(writer, sheet_name='Raw Data', index=False)

        out.seek(0)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        label = (cluster or 'all').replace(' ', '_')
        return send_file(out, download_name=f"cluster_{label}_{ts}.xlsx", as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/favicon.ico')
def favicon():
    return '', 204


@app.route('/_cluster-debug')
@login_required
def cluster_debug():
    """Admin-only: Full X-ray of cluster CSV status."""
    emp = session.get('employee', {})
    if not emp.get('is_admin'):
        return "Admin only", 403

    # Force fresh load
    if 'cluster_dashboard' in _cache:
        del _cache['cluster_dashboard']

    df = load_cluster_csv()

    if df.empty:
        return jsonify({
            'status':  'EMPTY',
            'message': 'CSV loaded 0 rows - check URL or VPN',
            'url':     CLUSTER_CSV_URL,
        })

    date_info = {}
    if 'ReceiptDate' in df.columns:
        valid = df['ReceiptDate'].dropna()
        date_info = {
            'total_rows_with_date': int(valid.count()),
            'rows_with_null_date':  int(df['ReceiptDate'].isna().sum()),
            'min_date': str(valid.min().date()) if not valid.empty else 'N/A',
            'max_date': str(valid.max().date()) if not valid.empty else 'N/A',
        }

    return jsonify({
        'status':        'OK',
        'total_rows':    len(df),
        'total_cols':    len(df.columns),
        'columns':       df.columns.tolist(),
        'date_info':     date_info,
        'cluster_names': df['cluster_name'].dropna().unique().tolist()
                         if 'cluster_name' in df.columns else [],
        'bucket_names':  df['bucket'].dropna().unique().tolist()
                         if 'bucket'       in df.columns else [],
        'mis_codes':     df['mis_code'].dropna().unique()[:20].tolist()
                         if 'mis_code'     in df.columns else [],
        'sample_row':    df.head(1).to_dict(orient='records'),
    })
    
@app.route('/_cluster-fix-test')
@login_required
def cluster_fix_test():
    """Test which CSV columns map to which internal names."""
    df = load_cluster_csv()
    if df.empty:
        return jsonify({'error': 'CSV empty'})

    result = {}
    for internal_name in CLUSTER_COL_MAP.keys():
        if internal_name in df.columns:
            col_data = df[internal_name]
            if pd.api.types.is_numeric_dtype(col_data):
                result[internal_name] = {
                    'status': '✅ MAPPED',
                    'sum': float(col_data.sum()),
                    'nonzero_count': int((col_data != 0).sum()),
                    'sample': col_data.head(3).tolist(),
                }
            else:
                result[internal_name] = {
                    'status': '✅ MAPPED (string)',
                    'unique_count': int(col_data.nunique()),
                    'sample': col_data.head(3).tolist(),
                }
        else:
            result[internal_name] = {
                'status': '❌ MISSING — column not found in CSV',
                'expected_csv_header': CLUSTER_COL_MAP[internal_name],
            }

    return jsonify({
        'total_rows': len(df),
        'actual_csv_columns': df.columns.tolist(),
        'mapping_results': result,
    })    
    

# ══════════════════════════════════════════════════════════════════════
#  ROUTES (UPDATED WITH DATE FILTER)
# ══════════════════════════════════════════════════════════════════════


@app.route('/two-wheeler/new-dashboard')
@login_required
@department_required('two_wheeler')
def tw_new_dashboard():
    """Main Two Wheeler New Dashboard."""
    emp = session.get('employee', {})
    
    df = load_data('two_wheeler_new')
    detected = detect_tw_new_columns(df)
    
    filters = {
        'rm':                request.args.get('rm', 'All'),
        'ah':                request.args.get('ah', 'All'),
        'asm':               request.args.get('asm', 'All'),
        'tl':                request.args.get('tl', 'All'),
        'executive':         request.args.get('executive', 'All'),
        'branch':            request.args.get('branch', 'All'),
        'state':             request.args.get('state', 'All'),
        'professional_type': request.args.get('professional_type', 'All'),
        'date_from':         request.args.get('date_from', ''),
        'date_to':           request.args.get('date_to', ''),
    }
    
    # 1. Base DF with Hierarchy Only (For precise KPI Date mapping)
    hierarchy_df = apply_tw_new_hierarchy_filters(df, detected, filters)
    
    # 2. Build KPIs - internally evaluates independent date logic
    kpis = build_tw_new_kpis(hierarchy_df, detected, filters)
    
    # 3. Apply standard Login Date filter for charts & tables
    filtered_df = apply_tw_new_date_filter(hierarchy_df, detected, filters)
    kpis['total_branches'] = filtered_df[detected.get('branch')].nunique() if detected.get('branch') in filtered_df.columns else 0
    kpis['total_states'] = filtered_df[detected.get('state')].nunique() if detected.get('state') in filtered_df.columns else 0
    
    filter_opts  = get_tw_new_filter_options(df, detected, filters)
    date_trend   = build_tw_new_date_trend(filtered_df, detected)
    charts       = create_tw_new_charts(filtered_df, detected, date_trend)
    branch_data  = build_tw_new_branch_data(filtered_df, detected)
    
    rm_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'rm')
    ah_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'area_head')
    asm_data = build_tw_new_hierarchy_data(filtered_df, detected, 'asm')
    tl_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'tl')
    
    return render_template('tw_new_dashboard.html',
        module_name   = '🏍️ Two Wheeler New Dashboard',
        employee_name = emp.get('name', ''),
        employee_code = emp.get('code', ''),
        designation   = emp.get('designation', ''),
        is_admin      = emp.get('is_admin', False),
        current_date  = datetime.now().strftime('%B %d, %Y'),
        back_url      = get_back_url(),
        kpis          = kpis,
        filters       = filters,
        filter_opts   = filter_opts,
        charts        = charts,
        date_trend    = date_trend,
        branch_data   = branch_data,
        rm_data       = rm_data,
        ah_data       = ah_data,
        asm_data      = asm_data,
        tl_data       = tl_data,
        detected_cols = detected,
        total_rows    = len(filtered_df),
        original_rows = len(df),
    )
# @app.route('/two-wheeler/new-dashboard')
# @login_required
# @department_required('two_wheeler')
# def tw_new_dashboard():
#     """Main Two Wheeler New Dashboard."""
#     emp = session.get('employee', {})
    
#     df = load_data('two_wheeler_new')
#     detected = detect_tw_new_columns(df)
    
#     filters = {
#         'rm':                request.args.get('rm', 'All'),
#         'ah':                request.args.get('ah', 'All'),
#         'asm':               request.args.get('asm', 'All'),
#         'tl':                request.args.get('tl', 'All'),
#         'executive':         request.args.get('executive', 'All'),
#         'branch':            request.args.get('branch', 'All'),
#         'state':             request.args.get('state', 'All'),
#         'professional_type': request.args.get('professional_type', 'All'),  # NEW
#         'date_from':         request.args.get('date_from', ''),
#         'date_to':           request.args.get('date_to', ''),
#     }
    
#     filtered_df = apply_tw_new_filters(df, detected, filters)
    
#     kpis         = build_tw_new_kpis(filtered_df, detected)
#     filter_opts  = get_tw_new_filter_options(df, detected, filters)
#     print(filter_opts)
#     date_trend   = build_tw_new_date_trend(filtered_df, detected)
#     charts       = create_tw_new_charts(filtered_df, detected, date_trend)
#     branch_data  = build_tw_new_branch_data(filtered_df, detected)
    
#     rm_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'rm')
#     ah_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'area_head')
#     asm_data = build_tw_new_hierarchy_data(filtered_df, detected, 'asm')
#     tl_data  = build_tw_new_hierarchy_data(filtered_df, detected, 'tl')
    
#     logger.info(f"[TW-NEW] Detected columns: {detected}")
#     logger.info(f"[TW-NEW] Approval column (sanction): {detected.get('approval_count')}")
#     logger.info(f"[TW-NEW] Date column (created_at): {detected.get('created_at')}")
#     logger.info(f"[TW-NEW] Professional Type column: {detected.get('professional_type')}")
    
#     return render_template('tw_new_dashboard.html',
#         module_name   = '🏍️ Two Wheeler New Dashboard',
#         employee_name = emp.get('name', ''),
#         employee_code = emp.get('code', ''),
#         designation   = emp.get('designation', ''),
#         is_admin      = emp.get('is_admin', False),
#         current_date  = datetime.now().strftime('%B %d, %Y'),
#         back_url      = get_back_url(),
#         kpis          = kpis,
#         filters       = filters,
#         filter_opts   = filter_opts,
#         charts        = charts,
#         date_trend    = date_trend,
#         branch_data   = branch_data,
#         rm_data       = rm_data,
#         ah_data       = ah_data,
#         asm_data      = asm_data,
#         tl_data       = tl_data,
#         detected_cols = detected,
#         total_rows    = len(filtered_df),
#         original_rows = len(df),
#     )

@app.route('/api/tw-new/filter')
@login_required
@department_required('two_wheeler')
def api_tw_new_filter():
    """JSON API: Filter dashboard data."""
    try:
        df = load_data('two_wheeler_new')
        detected = detect_tw_new_columns(df)
        
        filters = {
            'rm':                request.args.get('rm', 'All'),
            'ah':                request.args.get('ah', 'All'),
            'asm':               request.args.get('asm', 'All'),
            'tl':                request.args.get('tl', 'All'),
            'executive':         request.args.get('executive', 'All'),
            'branch':            request.args.get('branch', 'All'),
            'state':             request.args.get('state', 'All'),
            'professional_type': request.args.get('professional_type', 'All'),
            'date_from':         request.args.get('date_from', ''),
            'date_to':           request.args.get('date_to', ''),
        }
        
        # Split filtering logic similar to main route
        hierarchy_df = apply_tw_new_hierarchy_filters(df, detected, filters)
        kpis         = build_tw_new_kpis(hierarchy_df, detected, filters)
        filtered_df  = apply_tw_new_date_filter(hierarchy_df, detected, filters)
        kpis['total_branches'] = filtered_df[detected.get('branch')].nunique() if detected.get('branch') in filtered_df.columns else 0
        kpis['total_states'] = filtered_df[detected.get('state')].nunique() if detected.get('state') in filtered_df.columns else 0
        
        filter_opts = get_tw_new_filter_options(df, detected, filters)
        date_trend  = build_tw_new_date_trend(filtered_df, detected)
        charts      = create_tw_new_charts(filtered_df, detected, date_trend)
        branch_data = build_tw_new_branch_data(filtered_df, detected)
        rm_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'rm')
        ah_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'area_head')
        asm_data    = build_tw_new_hierarchy_data(filtered_df, detected, 'asm')
        tl_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'tl')
        
        return jsonify({
            'success':       True,
            'kpis':          kpis,
            'filter_opts':   filter_opts,
            'charts':        charts,
            'date_trend':    date_trend,
            'branch_data':   branch_data,
            'rm_data':       rm_data,
            'ah_data':       ah_data,
            'asm_data':      asm_data,
            'tl_data':       tl_data,
            'total_rows':    len(filtered_df),
            'original_rows': len(df),
        })
    except Exception as e:
        logger.error(f"[TW-NEW-FILTER] {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': str(e)}), 500

# @app.route('/api/tw-new/filter')
# @login_required
# @department_required('two_wheeler')
# def api_tw_new_filter():
#     """JSON API: Filter dashboard data."""
#     try:
#         df = load_data('two_wheeler_new')
#         detected = detect_tw_new_columns(df)
        
#         filters = {
#             'rm':                request.args.get('rm', 'All'),
#             'ah':                request.args.get('ah', 'All'),
#             'asm':               request.args.get('asm', 'All'),
#             'tl':                request.args.get('tl', 'All'),
#             'executive':         request.args.get('executive', 'All'),
#             'branch':            request.args.get('branch', 'All'),
#             'state':             request.args.get('state', 'All'),
#             'professional_type': request.args.get('professional_type', 'All'),  # NEW
#             'date_from':         request.args.get('date_from', ''),
#             'date_to':           request.args.get('date_to', ''),
#         }
        
#         filtered_df = apply_tw_new_filters(df, detected, filters)
        
#         kpis        = build_tw_new_kpis(filtered_df, detected)
#         filter_opts = get_tw_new_filter_options(df, detected, filters)
#         print(filter_opts)
#         date_trend  = build_tw_new_date_trend(filtered_df, detected)
#         charts      = create_tw_new_charts(filtered_df, detected, date_trend)
#         branch_data = build_tw_new_branch_data(filtered_df, detected)
#         rm_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'rm')
#         ah_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'area_head')
#         asm_data    = build_tw_new_hierarchy_data(filtered_df, detected, 'asm')
#         tl_data     = build_tw_new_hierarchy_data(filtered_df, detected, 'tl')
        
#         return jsonify({
#             'success':       True,
#             'kpis':          kpis,
#             'filter_opts':   filter_opts,
#             'charts':        charts,
#             'date_trend':    date_trend,
#             'branch_data':   branch_data,
#             'rm_data':       rm_data,
#             'ah_data':       ah_data,
#             'asm_data':      asm_data,
#             'tl_data':       tl_data,
#             'total_rows':    len(filtered_df),
#             'original_rows': len(df),
#         })
#     except Exception as e:
#         logger.error(f"[TW-NEW-FILTER] {e}\n{traceback.format_exc()}")
#         return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/tw-new/branch-detail/<branch_name>')
@login_required
@department_required('two_wheeler')
def api_tw_new_branch_detail(branch_name):
    """JSON API: Detail data for a specific branch."""
    try:
        df = load_data('two_wheeler_new')
        detected = detect_tw_new_columns(df)
        branch_col = detected.get('branch')
        
        if not branch_col or branch_col not in df.columns:
            return jsonify({'error': 'Branch column not found'}), 404
        
        branch_df = df[df[branch_col].astype(str).str.strip() == branch_name.strip()]
        
        if branch_df.empty:
            return jsonify({'error': 'Branch not found'}), 404
        
        kpis = build_tw_new_kpis(branch_df, detected)
        
        exec_col = detected.get('executive')
        execs = []
        if exec_col and exec_col in branch_df.columns:
            execs = build_tw_new_hierarchy_data(branch_df, detected, 'executive')
        
        return jsonify({
            'success':    True,
            'branch':     branch_name,
            'kpis':       kpis,
            'executives': execs,
            'total_rows': len(branch_df),
        })
    except Exception as e:
        logger.error(f"[TW-NEW-BRANCH-DETAIL] {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/tw-new/rm-hierarchy/<rm_name>')
@login_required
@department_required('two_wheeler')
def api_tw_new_rm_hierarchy(rm_name):
    """JSON API: Get all data under a specific RM."""
    try:
        df = load_data('two_wheeler_new')
        detected = detect_tw_new_columns(df)
        rm_col = detected.get('rm')
        
        if not rm_col or rm_col not in df.columns:
            return jsonify({'error': 'RM column not found'}), 404
        
        rm_df = df[df[rm_col].astype(str).str.strip() == rm_name.strip()]
        
        kpis      = build_tw_new_kpis(rm_df, detected)
        ah_data   = build_tw_new_hierarchy_data(rm_df, detected, 'area_head')
        asm_data  = build_tw_new_hierarchy_data(rm_df, detected, 'asm')
        tl_data   = build_tw_new_hierarchy_data(rm_df, detected, 'tl')
        branches  = build_tw_new_branch_data(rm_df, detected)
        
        return jsonify({
            'success':    True,
            'rm':         rm_name,
            'kpis':       kpis,
            'ah_data':    ah_data,
            'asm_data':   asm_data,
            'tl_data':    tl_data,
            'branches':   branches,
            'total_rows': len(rm_df),
        })
    except Exception as e:
        logger.error(f"[TW-NEW-RM-HIERARCHY] {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/tw-new/map-data')
@login_required
@department_required('two_wheeler')
def api_tw_new_map_data():
    """JSON API: Branch map data with coordinates."""
    try:
        df = load_data('two_wheeler_new')
        detected = detect_tw_new_columns(df)
        
        filters = {
            'rm':        request.args.get('rm', 'All'),
            'ah':        request.args.get('ah', 'All'),
            'asm':       request.args.get('asm', 'All'),
            'tl':        request.args.get('tl', 'All'),
            'branch':    request.args.get('branch', 'All'),
            'state':     request.args.get('state', 'All'),
            'date_from': request.args.get('date_from', ''),
            'date_to':   request.args.get('date_to', ''),
        }
        
        filtered_df = apply_tw_new_filters(df, detected, filters)
        branch_data = build_tw_new_branch_data(filtered_df, detected)
        
        state_coords = {
            'Maharashtra': [19.7515, 75.7139],
            'Gujarat': [22.2587, 71.1924],
            'Rajasthan': [27.0238, 74.2179],
            'Karnataka': [15.3173, 75.7139],
            'Tamil Nadu': [11.1271, 78.6569],
            'Uttar Pradesh': [26.8467, 80.9462],
            'Madhya Pradesh': [22.9734, 78.6569],
            'Delhi': [28.7041, 77.1025],
            'West Bengal': [22.9868, 87.8550],
            'Andhra Pradesh': [15.9129, 79.7400],
            'Telangana': [18.1124, 79.0193],
            'Kerala': [10.8505, 76.2711],
            'Punjab': [31.1471, 75.3412],
            'Haryana': [29.0588, 76.0856],
            'Bihar': [25.0961, 85.3131],
            'Odisha': [20.9517, 85.0985],
            'Jharkhand': [23.6102, 85.2799],
            'Assam': [26.2006, 92.9376],
            'Chhattisgarh': [21.2787, 81.8661],
            'Goa': [15.2993, 74.1240],
            'Uttarakhand': [30.0668, 79.0193],
            'Default': [20.5937, 78.9629],
        }
        
        map_data = []
        for b in branch_data:
            state = b.get('state', '')
            coords = state_coords.get(state, state_coords['Default'])
            offset = [random.uniform(-1, 1) * 0.3, random.uniform(-1, 1) * 0.3]
            
            map_data.append({
                **b,
                'lat': coords[0] + offset[0],
                'lng': coords[1] + offset[1],
            })
        
        return jsonify({
            'success':  True,
            'map_data': map_data,
            'count':    len(map_data),
        })
    except Exception as e:
        logger.error(f"[TW-NEW-MAP] {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/tw-new/refresh')
@login_required
@department_required('two_wheeler')
def api_tw_new_refresh():
    """Force refresh cache."""
    if 'two_wheeler_new' in _cache:
        del _cache['two_wheeler_new']
    df = load_data('two_wheeler_new')
    return jsonify({
        'success': True,
        'rows': len(df),
        'message': f'Refreshed — {len(df):,} rows loaded',
    })


@app.route('/download/tw-new-dashboard')
@login_required
@department_required('two_wheeler')
def download_tw_new_dashboard():
    """Download filtered dashboard data as Excel."""
    df = load_data('two_wheeler_new')
    detected = detect_tw_new_columns(df)
    
    filters = {
        'rm':        request.args.get('rm', 'All'),
        'ah':        request.args.get('ah', 'All'),
        'asm':       request.args.get('asm', 'All'),
        'tl':        request.args.get('tl', 'All'),
        'branch':    request.args.get('branch', 'All'),
        'state':     request.args.get('state', 'All'),
        'date_from': request.args.get('date_from', ''),
        'date_to':   request.args.get('date_to', ''),
    }
    
    filtered_df = apply_tw_new_filters(df, detected, filters)
    
    if filtered_df.empty:
        return 'No data available', 404
    
    out = BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        filtered_df.to_excel(writer, sheet_name='Raw Data', index=False)
        
        branch_data = build_tw_new_branch_data(filtered_df, detected)
        if branch_data:
            pd.DataFrame(branch_data).to_excel(writer, sheet_name='Branch Summary', index=False)
        
        for level, col_key in [('RM', 'rm'), ('AH', 'area_head'), ('ASM', 'asm'), ('TL', 'tl')]:
            data = build_tw_new_hierarchy_data(filtered_df, detected, col_key)
            if data:
                pd.DataFrame(data).to_excel(writer, sheet_name=f'{level} Summary', index=False)
        
        date_trend = build_tw_new_date_trend(filtered_df, detected)
        if date_trend:
            pd.DataFrame(date_trend).to_excel(writer, sheet_name='Date Trend', index=False)
        
        kpis = build_tw_new_kpis(filtered_df, detected)
        pd.DataFrame([kpis]).to_excel(writer, sheet_name='KPI Summary', index=False)
        
        pd.DataFrame([{k: v if v != 'All' else 'ALL' for k, v in filters.items()}]).to_excel(
            writer, sheet_name='Filters Applied', index=False)
    
    out.seek(0)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    label = filters.get('rm', 'all').replace(' ', '_') if filters.get('rm') != 'All' else 'all'
    fname = f"tw_new_dashboard_{label}_{ts}.xlsx"
    
    return send_file(
        out, download_name=fname, as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


@app.route('/_tw-new-debug')
@login_required
def tw_new_debug():
    """Debug endpoint."""
    df = load_data('two_wheeler_new')
    if df.empty:
        return jsonify({'error': 'CSV empty', 'url_key': 'two_wheeler_new'})
    
    detected = detect_tw_new_columns(df)
    
    # Date info
    date_info = {}
    date_col = detected.get('created_at')
    if date_col and date_col in df.columns:
        try:
            dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
            date_info = {
                'date_column': date_col,
                'min_date': str(dates.min().date()) if not dates.empty else 'N/A',
                'max_date': str(dates.max().date()) if not dates.empty else 'N/A',
                'valid_dates': int(len(dates)),
                'null_dates':  int(df[date_col].isna().sum()),
            }
        except Exception as e:
            date_info = {'error': str(e)}
    
    return jsonify({
        'rows': len(df),
        'columns': df.columns.tolist(),
        'detected': detected,
        'sample': df.head(3).to_dict(orient='records'),
        'kpis': build_tw_new_kpis(df, detected),
        'date_info': date_info,
    })

# ══════════════════════════════════════════════════════════════════════
#  DEALER DASHBOARD - DATA & LOGIC
# ══════════════════════════════════════════════════════════════════════

def detect_dealer_columns(df):
    if df.empty:
        return {}
    
    cols_normalized = {}
    for original_col in df.columns:
        norm = re.sub(r'[^a-z0-9]', '', original_col.lower())
        cols_normalized[norm] = original_col
        
    def find(*names):
        for n in names:
            n_norm = re.sub(r'[^a-z0-9]', '', n.lower())
            if n_norm in cols_normalized: return cols_normalized[n_norm]
        for n in names:
            n_norm = re.sub(r'[^a-z0-9]', '', n.lower())
            for norm_col, original in cols_normalized.items():
                if n_norm in norm_col or norm_col in n_norm: return original
        return None

    return {
        'rm':               find('rmname', 'rm', 'regionalmanager'),
        'ah':               find('areahead', 'ah'),
        'asm':              find('asmname', 'asm'),
        'tl':               find('tlname', 'tl', 'teamleader'),
        'dealer':           find('dealername', 'dealer'),
        'state':            find('state', 'statename'),
        'product':          find('dealertype', 'producttype', 'product', 'type'),
        'loan_created_at':  find('loancreatedat', 'createdat', 'logindate', 'created', 'date'),
        'loan_approval_date': find('loanapprovaldate', 'approvaldate', 'sanctiondate'),
        'sync_date':        find('syncdate', 'sync'),
        'login_status':     find('loginstatus', 'login'),
        'approval_status':  find('approvalstatus', 'sanction'),
        'punch':            find('punch'),
        'non_punch':        find('nonpunch'),
    }

def load_dealer_data():
    """Loads and standardizes the Dealer CSV data with robust date casting."""
    df = load_data('dealer_report')
    if df.empty: return df, {}
    
    df = df.copy()
    # Clean column names (removes double spaces)
    df.rename(columns=lambda x: str(x).strip().replace('  ', ' '), inplace=True)
    
    detected = detect_dealer_columns(df)
    
    # Ensure numeric columns
    for key in ['login_status', 'approval_status', 'punch', 'non_punch']:
        col = detected.get(key)
        if col and col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
    # Aggressively parse date columns into proper DateTime objects
    for key in ['loan_created_at', 'loan_approval_date', 'sync_date']:
        col = detected.get(key)
        if col and col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            
    return df, detected

def get_dealer_kpis_and_charts(df, detected, filters):
    if df.empty: return {}, {}, {}, [], [], [], [], [], 0

    dff = df.copy()

    # Safely extract and clean filter variables
    def get_f(key):
        v = filters.get(key)
        return str(v).strip().lower() if v and str(v).strip().lower() not in ('all', 'none', 'null', 'undefined', '') else None

    rm = get_f('rm')
    ah = get_f('ah')
    asm = get_f('asm')
    tl = get_f('tl')
    dealer = get_f('dealer')
    state = get_f('state')
    product = get_f('product')
    
    col_rm = detected.get('rm')
    col_ah = detected.get('ah')
    col_asm = detected.get('asm')
    col_tl = detected.get('tl')
    col_dealer = detected.get('dealer')
    col_state = detected.get('state')
    col_product = detected.get('product')

    col_login_dt = detected.get('loan_created_at')
    col_appr_dt = detected.get('loan_approval_date')
    col_sync_dt = detected.get('sync_date')
    
    col_login_stat = detected.get('login_status')
    col_appr_stat = detected.get('approval_status')
    col_punch = detected.get('punch')
    col_non_punch = detected.get('non_punch')

    # ── 1. APPLY UI DROPDOWN FILTERS ──
    if rm and col_rm in dff.columns: dff = dff[dff[col_rm].astype(str).str.strip().str.lower() == rm]
    if ah and col_ah in dff.columns: dff = dff[dff[col_ah].astype(str).str.strip().str.lower() == ah]
    if asm and col_asm in dff.columns: dff = dff[dff[col_asm].astype(str).str.strip().str.lower() == asm]
    if tl and col_tl in dff.columns: dff = dff[dff[col_tl].astype(str).str.strip().str.lower() == tl]
    if dealer and col_dealer in dff.columns: dff = dff[dff[col_dealer].astype(str).str.strip().str.lower() == dealer]
    if state and col_state in dff.columns: dff = dff[dff[col_state].astype(str).str.strip().str.lower() == state]
    if product and col_product in dff.columns: dff = dff[dff[col_product].astype(str).str.strip().str.lower() == product]

    # ── 2. INDEPENDENT DATE FILTERING ──
    date_from = filters.get('date_from')
    date_to = filters.get('date_to')

    def filter_by_date(df_in, date_col):
        if not date_col or date_col not in df_in.columns: return df_in
        if not date_from and not date_to: return df_in
        
        temp_date = pd.to_datetime(df_in[date_col], errors='coerce')
        mask = pd.Series(True, index=df_in.index)
        
        if date_from:
            d_from = pd.to_datetime(date_from, errors='coerce')
            if pd.notna(d_from): mask &= (temp_date >= d_from)
        if date_to:
            d_to = pd.to_datetime(date_to, errors='coerce')
            if pd.notna(d_to): mask &= (temp_date < (d_to + timedelta(days=1)))
        return df_in[mask]

    # Split DataFrames securely by their respective Date Columns!
    df_login = filter_by_date(dff, col_login_dt)
    df_appr  = filter_by_date(dff, col_appr_dt)
    df_sync  = filter_by_date(dff, col_sync_dt)

    # ── 3. KPIs ──
    t_login = int(df_login[col_login_stat].sum()) if col_login_stat and col_login_stat in df_login.columns else len(df_login)
    t_appr = int(df_appr[col_appr_stat].sum()) if col_appr_stat and col_appr_stat in df_appr.columns else 0
    t_punch = int(df_sync[col_punch].sum()) if col_punch and col_punch in df_sync.columns else 0
    t_non_punch = int(df_sync[col_non_punch].sum()) if col_non_punch and col_non_punch in df_sync.columns else 0
    
    kpis = {
        'total_logins': t_login,
        'total_approvals': t_appr,
        'punch_count': t_punch,
        'non_punch_count': t_non_punch,
        'approval_rate': round((t_appr / t_login * 100), 1) if t_login > 0 else 0,
        'total_dealers': df_login[col_dealer].nunique() if col_dealer and col_dealer in df_login.columns else 0,
        'total_states': df_login[col_state].nunique() if col_state and col_state in df_login.columns else 0
    }

    # ── 4. CHARTS ──
    charts = {}
    cfg = dict(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_family='DM Sans', font_color='#e8edf5', margin=dict(t=30, b=40, l=40, r=20))

    def safe_group(group_col, top_n=15, ascending=False):
        if not group_col or group_col not in dff.columns: return pd.DataFrame()
        l_grp = df_login.groupby(group_col)[col_login_stat].sum() if col_login_stat and col_login_stat in df_login.columns else df_login.groupby(group_col).size()
        a_grp = df_appr.groupby(group_col)[col_appr_stat].sum() if col_appr_stat and col_appr_stat in df_appr.columns else pd.Series(dtype=float)
        
        res = pd.DataFrame({'logins': l_grp, 'approvals': a_grp}).fillna(0).reset_index()
        res = res[~res[group_col].astype(str).str.strip().str.lower().isin(['', 'nan', 'none', 'null'])]
        res = res.sort_values('logins', ascending=ascending)
        return res.tail(top_n) if ascending else res.head(top_n)

    # Conversion Funnel
    if t_login > 0:
        try:
            fig = go.Figure(go.Funnel(
                y=['Logins', 'Sanctions (Approvals)'], x=[t_login, t_appr],
                textinfo='value+percent initial', marker=dict(color=['#4361ee', '#00e396']),
                textfont=dict(color='white', size=13), connector=dict(line=dict(color='rgba(255,255,255,0.1)', width=1)),
            ))
            fig.update_layout(**cfg, title='Conversion Funnel')
            charts['funnel'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception: pass
        
    # Dealer Bar Chart
    try:
        if col_dealer:
            dealer_grp = safe_group(col_dealer, top_n=15)
            if not dealer_grp.empty:
                fig = go.Figure()
                fig.add_trace(go.Bar(name='Logins', x=dealer_grp[col_dealer], y=dealer_grp['logins'], marker_color='rgba(67,97,238,0.8)'))
                fig.add_trace(go.Bar(name='Sanctions', x=dealer_grp[col_dealer], y=dealer_grp['approvals'], marker_color='rgba(0,227,150,0.8)'))
                fig.update_layout(**cfg, barmode='group', title='Dealer Performance (Top 15)', xaxis=dict(tickangle=-35))
                charts['dealer_bar'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception: pass

    # Daily Trend Chart (Line)
    try:
        if col_login_dt and col_appr_dt:
            v_login = df_login.dropna(subset=[col_login_dt])
            t_log = v_login.groupby(v_login[col_login_dt].dt.date)[col_login_stat].sum() if col_login_stat and col_login_stat in v_login.columns else v_login.groupby(v_login[col_login_dt].dt.date).size()
            
            v_appr = df_appr.dropna(subset=[col_appr_dt])
            t_app = v_appr.groupby(v_appr[col_appr_dt].dt.date)[col_appr_stat].sum() if col_appr_stat and col_appr_stat in v_appr.columns else pd.Series(dtype=float)
            
            trend_df = pd.DataFrame({'Logins': t_log, 'Sanctions': t_app}).fillna(0).reset_index().rename(columns={'index': 'date'})
            trend_df = trend_df.dropna(subset=['date'])
            trend_df['date'] = pd.to_datetime(trend_df['date']).dt.strftime('%Y-%m-%d')
            trend_df = trend_df.sort_values('date')
            
            if not trend_df.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=trend_df['date'], y=trend_df['Logins'], mode='lines+markers', name='Logins', line=dict(color='#4361ee', width=2.5)))
                fig.add_trace(go.Scatter(x=trend_df['date'], y=trend_df['Sanctions'], mode='lines+markers', name='Sanctions', line=dict(color='#00e396', width=2.5)))
                fig.update_layout(**cfg, title='Daily Trend', xaxis=dict(tickangle=-30), hovermode="x unified")
                charts['date_trend'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception: pass

    # State Pie
    try:
        if col_state and col_state in df_login.columns:
            st_counts = df_login[col_state].value_counts()
            if not st_counts.empty:
                fig = px.pie(names=st_counts.index, values=st_counts.values, hole=0.55, title='State Distribution', color_discrete_sequence=px.colors.qualitative.Set3)
                fig.update_layout(**cfg)
                fig.update_traces(textfont_color='white', textinfo='label+percent')
                charts['state_pie'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception: pass

    # Pipeline Donut
    try:
        if t_login > 0:
            pending = max(0, t_login - t_appr)
            fig = px.pie(names=['Sanctioned', 'Not Sanctioned'], values=[t_appr, pending], hole=0.6, color_discrete_map={'Sanctioned': '#00e396', 'Not Sanctioned': '#ef4444'}, title='Pipeline Status')
            fig.update_layout(**cfg)
            fig.update_traces(textfont_color='white')
            charts['pipeline_donut'] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    except Exception: pass

    # Hierarchy Charts
    for col, key, title in [(col_rm, 'rm_bar', 'RM Performance'), (col_asm, 'asm_bar', 'ASM Performance'), (col_tl, 'tl_bar', 'TL Performance')]:
        try:
            if col:
                grp = safe_group(col, top_n=15, ascending=True if key == 'rm_bar' else False) 
                if not grp.empty:
                    fig = go.Figure()
                    if key == 'rm_bar':
                        fig.add_trace(go.Bar(name='Logins', y=grp[col], x=grp['logins'], orientation='h', marker_color='rgba(67,97,238,0.8)'))
                        fig.add_trace(go.Bar(name='Sanctions', y=grp[col], x=grp['approvals'], orientation='h', marker_color='rgba(0,227,150,0.8)'))
                    else:
                        fig.add_trace(go.Bar(name='Logins', x=grp[col], y=grp['logins'], marker_color='rgba(67,97,238,0.8)'))
                        fig.add_trace(go.Bar(name='Sanctions', x=grp[col], y=grp['approvals'], marker_color='rgba(0,227,150,0.8)'))
                    fig.update_layout(**cfg, barmode='group', title=title)
                    charts[key] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
        except Exception: pass

    # ── 5. HIERARCHY DATA FOR CARDS AND TABLE ──
    def build_hier_data(col):
        if not col: return []
        grp = safe_group(col, top_n=100)
        res = []
        for _, r in grp.iterrows():
            l = int(r['logins'])
            a = int(r['approvals'])
            res.append({'name': str(r[col]), 'logins': l, 'approvals': a, 'conversion': round((a / l * 100), 1) if l > 0 else 0})
        return sorted(res, key=lambda x: x['logins'], reverse=True)

    rm_data = build_hier_data(col_rm)
    ah_data = build_hier_data(col_ah)
    asm_data = build_hier_data(col_asm)
    tl_data = build_hier_data(col_tl)
    dealer_data = build_hier_data(col_dealer) 
    
    if col_dealer and col_state and col_dealer in dff.columns and col_state in dff.columns:
        dealer_state_map = dff.drop_duplicates(col_dealer).set_index(col_dealer)[col_state].to_dict()
        for d in dealer_data: d['state'] = str(dealer_state_map.get(d['name'], ''))

    # ── 6. DROPDOWN OPTIONS (Using Master DF) ──
    def get_opts(df_in, col): return sorted([str(x) for x in df_in[col].dropna().unique() if str(x).strip()]) if col and col in df_in.columns else []

    opts_df = df.copy()
    if rm and col_rm in opts_df.columns: opts_df = opts_df[opts_df[col_rm].astype(str).str.strip().str.lower() == rm]
    
    filter_opts = {
        'rm_list': get_opts(df, col_rm), 
        'ah_list': get_opts(opts_df, col_ah),
        'asm_list': get_opts(opts_df, col_asm), 
        'tl_list': get_opts(opts_df, col_tl),
        'dealer_list': get_opts(opts_df, col_dealer), 
        'state_list': get_opts(opts_df, col_state),
        'product_list': get_opts(opts_df, col_product),
    }

    return kpis, charts, filter_opts, rm_data, ah_data, asm_data, tl_data, dealer_data, len(df_login)

# ════ DEALER DASHBOARD ROUTES ════

@app.route('/dealer-dashboard')
@login_required
def dealer_dashboard():
    df, detected = load_dealer_data()
    original_rows = len(df) if isinstance(df, pd.DataFrame) else 0
    if df.empty:
        return render_template('dealer_dashboard.html', kpis={}, charts={}, filter_opts={}, back_url=get_back_url(), total_rows=0, original_rows=0, filters={})

    filters = {k: request.args.get(k, '').strip() for k in ['date_from', 'date_to', 'rm', 'ah', 'asm', 'tl', 'dealer', 'state', 'product']}
    kpis, charts, filter_opts, rm_data, ah_data, asm_data, tl_data, dealer_data, filtered_rows = get_dealer_kpis_and_charts(df, detected, filters)
    return render_template('dealer_dashboard.html', 
        kpis=kpis, charts=charts, filter_opts=filter_opts, 
        rm_data=rm_data, ah_data=ah_data, asm_data=asm_data, tl_data=tl_data, dealer_data=dealer_data,
        total_rows=filtered_rows, original_rows=original_rows, back_url=get_back_url(), filters=filters
    )

@app.route('/api/dealer/filter')
@login_required
def api_dealer_filter():
    try:
        df, detected = load_dealer_data()
        filters = {k: request.args.get(k, '').strip() for k in ['date_from', 'date_to', 'rm', 'ah', 'asm', 'tl', 'dealer', 'state', 'product']}
        kpis, charts, opts, rm_data, ah_data, asm_data, tl_data, dealer_data, filtered_rows = get_dealer_kpis_and_charts(df, detected, filters)
        return jsonify({
            'success': True, 'kpis': kpis, 'charts': charts, 'filter_opts': opts, 
            'rm_data': rm_data, 'ah_data': ah_data, 'asm_data': asm_data, 'tl_data': tl_data, 'dealer_data': dealer_data,
            'total_rows': filtered_rows
        })
    except Exception as e:
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/dealer/refresh')
@login_required
def api_dealer_refresh():
    if 'dealer_report' in _cache: del _cache['dealer_report']
    df, _ = load_dealer_data()
    return jsonify({'success': True, 'rows': len(df) if isinstance(df, pd.DataFrame) else 0})

@app.route('/download/dealer-dashboard')
@login_required
def download_dealer_dashboard():
    try:
        df, detected = load_dealer_data()
        if df.empty:
            return 'No data available', 404

        filters = {k: request.args.get(k, '').strip() for k in ['date_from', 'date_to', 'rm', 'ah', 'asm', 'tl', 'dealer', 'state', 'product']}
        kpis, charts, opts, rm_data, ah_data, asm_data, tl_data, dealer_data, filtered_rows = get_dealer_kpis_and_charts(df, detected, filters)

        # Apply same filter logic for raw data output
        dff = df.copy()
        def get_f(key):
            v = filters.get(key)
            return str(v).strip().lower() if v and str(v).strip().lower() not in ('all', 'none', 'null', 'undefined', '') else None

        for k, col_key in [('rm', 'rm'), ('ah', 'ah'), ('asm', 'asm'), ('tl', 'tl'), ('dealer', 'dealer'), ('state', 'state'), ('product', 'product')]:
            f_val = get_f(k)
            c = detected.get(col_key)
            if f_val and c and c in dff.columns:
                dff = dff[dff[c].astype(str).str.strip().str.lower() == f_val]

        out = BytesIO()
        with pd.ExcelWriter(out, engine='openpyxl') as writer:
            dff.to_excel(writer, sheet_name='Raw Data', index=False)
            if dealer_data:
                pd.DataFrame(dealer_data).to_excel(writer, sheet_name='Dealer Summary', index=False)
            if rm_data:
                pd.DataFrame(rm_data).to_excel(writer, sheet_name='RM Summary', index=False)
            if ah_data:
                pd.DataFrame(ah_data).to_excel(writer, sheet_name='AH Summary', index=False)
            if asm_data:
                pd.DataFrame(asm_data).to_excel(writer, sheet_name='ASM Summary', index=False)
            if tl_data:
                pd.DataFrame(tl_data).to_excel(writer, sheet_name='TL Summary', index=False)
            pd.DataFrame([kpis]).to_excel(writer, sheet_name='KPI Summary', index=False)
            pd.DataFrame([{k: v if v != 'All' else 'ALL' for k, v in filters.items()}]).to_excel(writer, sheet_name='Filters Applied', index=False)

        out.seek(0)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        label = filters.get('rm', 'all').replace(' ', '_') if filters.get('rm') not in ('', 'All') else 'all'
        fname = f"dealer_dashboard_{label}_{ts}.xlsx"
        
        return send_file(out, download_name=fname, as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    except Exception as e:
        return str(e), 500
    

# ======================================================================
# MIS DASHBOARD - ROUTES & LOGIC
# ======================================================================

def inject_dynamic_mis_visits(
    bucket_rows, mis_summary, kpis, totals, df_master, 
    date_from, date_to, show_all, cluster, bucket, mis, executive
):
    """Dynamically applies Date & UI filters to Visit CSV using NATIVE Data (MIS Dashboard)."""
    visit_df = load_data('visit_new')
    if visit_df.empty: return

    v_date_col = _find_ReceiptDate_col(visit_df)
    if not show_all and (date_from or date_to):
        v_filtered_tmp, _ = _apply_date_filter(visit_df, v_date_col, date_from, date_to)
        v_filtered = v_filtered_tmp.copy()
    else:
        v_filtered = visit_df.copy()

    if v_filtered.empty:
        if kpis is not None: kpis['total_visits'] = 0
        if totals is not None: totals['no_of_visit'] = 0
        for r in (bucket_rows or []): r['no_of_visit'] = 0
        for r in (mis_summary or []): r['no_of_visit'] = 0
        return

    import re
    v_col_norm = {re.sub(r'[^a-z0-9]', '', str(c).lower()): c for c in v_filtered.columns}
    v_visit_col = next((v_col_norm[c] for c in ['noofvisit', 'noofvisitcount', 'visits', 'totalvisit', 'visit'] if c in v_col_norm), None)

    if v_visit_col and v_visit_col in v_filtered.columns:
        v_filtered['_v_val'] = pd.to_numeric(v_filtered[v_visit_col], errors='coerce').fillna(0)
    else:
        v_filtered['_v_val'] = 1

    def get_native(candidates):
        col = next((v_col_norm[c] for c in candidates if c in v_col_norm), None)
        if col and col in v_filtered.columns:
            return v_filtered[col].replace(['', 'nan', 'NaN', 'None', 'null'], 'Unknown').fillna('Unknown').astype(str).str.strip()
        return pd.Series(['Unknown'] * len(v_filtered), index=v_filtered.index)

    v_filtered['_cluster'] = get_native(['clusterdisplayname', 'clustername', 'cluster']).str.lower()
    v_filtered['_bucket']  = get_native(['buckets', 'bucket', 'bucketname']).str.lower()
    v_filtered['_mis']     = get_native(['miscode', 'misusername', 'missrfccode']).str.lower()
    v_filtered['_exec']    = get_native(['executivecode', 'empcode', 'executivesrfccode']).str.lower()
    v_filtered['_mis_n']   = get_native(['misdisplayname', 'misname'])

    def ui_filt(df, col, val):
        if val and str(val).strip().lower() != 'all' and col in df.columns:
            return df[df[col].astype(str).str.lower() == str(val).strip().lower()]
        return df

    v_filtered = ui_filt(v_filtered, '_mis', mis)
    v_filtered = ui_filt(v_filtered, '_exec', executive)
    v_filtered = ui_filt(v_filtered, '_cluster', cluster)
    v_filtered = ui_filt(v_filtered, '_bucket', bucket)

    true_total = int(v_filtered['_v_val'].sum())
    if kpis is not None: kpis['total_visits'] = true_total
    if totals is not None: totals['no_of_visit'] = true_total

    # ── SAFE MAPPING LOGIC ──

    # A. MULTI-KEY MAPPING FOR BUCKET ROWS (mis_code x bucket)
    if bucket_rows is not None:
        bkt_agg = v_filtered.groupby(['_mis', '_bucket'])['_v_val'].sum().to_dict()
        orig_cases = v_filtered.groupby(['_mis', '_bucket'])[['_mis', '_mis_n', '_bucket']].first().to_dict('index')

        existing_bkt = set()
        for row in bucket_rows:
            m = str(row.get('mis_code', '')).strip().lower()
            b = str(row.get('bucket', '')).strip().lower()
            existing_bkt.add((m, b))
            row['no_of_visit'] = bkt_agg.get((m, b), 0)

        for (m, b), val in bkt_agg.items():
            if (m, b) not in existing_bkt and val > 0:
                new_row = {col: 0.0 for col in CLUSTER_SUM_COLS}
                
                m_disp = orig_cases.get((m,b), {}).get('_mis', m.upper())
                n_disp = orig_cases.get((m,b), {}).get('_mis_n', m.upper())
                b_disp = orig_cases.get((m,b), {}).get('_bucket', b.title())
                
                new_row['mis_code'] = 'Unknown' if m in ['unknown', 'nan', 'none', ''] else m_disp
                new_row['mis_name'] = 'Unknown' if n_disp.lower() in ['unknown', 'nan', 'none', ''] else n_disp
                new_row['bucket'] = 'Unknown' if b in ['unknown', 'nan', 'none', ''] else b_disp
                new_row['no_of_visit'] = val
                bucket_rows.append(new_row)

    # B. SINGLE-KEY MAPPING FOR MIS SUMMARY
    if mis_summary is not None:
        agg = v_filtered.groupby('_mis')['_v_val'].sum().to_dict()
        name_map = v_filtered.groupby('_mis')['_mis_n'].first().to_dict()
        orig_cases = v_filtered.groupby('_mis')['_mis'].first().to_dict()
        
        existing = set()
        for row in mis_summary:
            k = str(row.get('mis_code', '')).strip().lower()
            existing.add(k)
            row['no_of_visit'] = agg.get(k, 0)
            
        for k, val in agg.items():
            if k not in existing and val > 0:
                new_row = {col: 0.0 for col in CLUSTER_SUM_COLS}
                
                disp_val = orig_cases.get(k, k.upper())
                if k in ['unknown', 'nan', 'none', '']: disp_val = 'Unknown'
                
                new_row['mis_code'] = disp_val
                
                mapped_name = name_map.get(k, disp_val)
                if str(mapped_name).lower() in ['unknown', 'nan', 'none', '']: mapped_name = disp_val
                new_row['mis_name'] = mapped_name
                
                new_row['no_of_visit'] = val
                mis_summary.append(new_row)


# def inject_dynamic_mis_visits(bucket_rows, mis_summary, kpis, totals, df_master, date_from, date_to, show_all, cluster, bucket, mis, executive):
#     """Dynamically applies Date & UI filters to the Visit CSV for the MIS view."""
#     visit_df = load_data('visit_new')
#     if visit_df.empty: return

#     v_date_col = _find_ReceiptDate_col(visit_df)
#     if not show_all and (date_from or date_to):
#         v_filtered_tmp, _ = _apply_date_filter(visit_df, v_date_col, date_from, date_to)
#         v_filtered = v_filtered_tmp.copy()
#     else:
#         v_filtered = visit_df.copy()

#     if v_filtered.empty: return

#     import re
#     v_col_norm = {re.sub(r'[^a-z0-9]', '', str(c).lower()): c for c in v_filtered.columns}
#     v_loan_col = next((v_col_norm[c] for c in ['loannumber', 'loanno', 'loanid'] if c in v_col_norm), None)
#     v_visit_col = next((v_col_norm[c] for c in ['noofvisit', 'noofvisitcount', 'visits', 'totalvisit', 'visit'] if c in v_col_norm), None)

#     if not v_loan_col: return

#     v_filtered[v_loan_col] = v_filtered[v_loan_col].astype(str).str.strip().str.upper()
#     v_filtered = v_filtered[~v_filtered[v_loan_col].isin(['NAN', 'NONE', 'NULL', ''])]
    
#     if v_visit_col and v_visit_col in v_filtered.columns:
#         v_filtered['_v_val'] = pd.to_numeric(v_filtered[v_visit_col], errors='coerce').fillna(0)
#     else:
#         v_filtered['_v_val'] = 1

#     if 'loan_no' in df_master.columns:
#         master_clean = df_master[['loan_no', 'cluster_name', 'bucket', 'mis_code', 'executive_code']].copy()
#         master_clean['loan_no'] = master_clean['loan_no'].astype(str).str.strip().str.upper()
#         master_lookup = master_clean.drop_duplicates('loan_no').set_index('loan_no')
        
#         v_filtered['_cluster'] = v_filtered[v_loan_col].map(master_lookup['cluster_name']).fillna('Unknown').astype(str).str.strip().str.lower()
#         v_filtered['_bucket']  = v_filtered[v_loan_col].map(master_lookup['bucket']).fillna('Unknown').astype(str).str.strip().str.lower()
#         v_filtered['_mis']     = v_filtered[v_loan_col].map(master_lookup['mis_code']).fillna('Unknown').astype(str).str.strip().str.lower()
#         v_filtered['_exec']    = v_filtered[v_loan_col].map(master_lookup['executive_code']).fillna('Unknown').astype(str).str.strip().str.lower()
#     else:
#         return

#     # UI Filters
#     if mis and str(mis).strip().lower() != 'all':
#         v_filtered = v_filtered[v_filtered['_mis'] == str(mis).strip().lower()]
#     if executive and str(executive).strip().lower() != 'all':
#         v_filtered = v_filtered[v_filtered['_exec'] == str(executive).strip().lower()]
#     if cluster and str(cluster).strip().lower() != 'all': 
#         v_filtered = v_filtered[v_filtered['_cluster'] == str(cluster).strip().lower()]
#     if bucket and str(bucket).strip().lower() != 'all': 
#         v_filtered = v_filtered[v_filtered['_bucket'] == str(bucket).strip().lower()]

#     true_total = int(v_filtered['_v_val'].sum())
#     kpis['total_visits'] = totals['no_of_visit'] = true_total

#     # Map to Bucket Rows
#     bkt_agg = {}
#     for (m, b), val in v_filtered.groupby(['_mis', '_bucket'])['_v_val'].sum().items():
#         bkt_agg[(str(m).strip().lower(), str(b).strip().lower())] = val

#     mapped_bkt = 0
#     for row in bucket_rows:
#         safe_m = str(row.get('mis_code', '')).strip().lower()
#         safe_b = str(row.get('bucket', '')).strip().lower()
#         val = bkt_agg.get((safe_m, safe_b), 0)
#         row['no_of_visit'] = val
#         mapped_bkt += val
        
#     lost_bkt = max(0, true_total - mapped_bkt)
#     if lost_bkt > 0 and bucket_rows: 
#         bucket_rows[0]['no_of_visit'] += lost_bkt

#     # Map to MIS Summary
#     mis_agg = {}
#     for m, val in v_filtered.groupby('_mis')['_v_val'].sum().items():
#         mis_agg[str(m).strip().lower()] = val

#     mapped_mis = 0
#     for row in mis_summary:
#         safe_m = str(row.get('mis_code', '')).strip().lower()
#         val = mis_agg.get(safe_m, 0)
#         row['no_of_visit'] = val
#         mapped_mis += val
        
#     lost_mis = max(0, true_total - mapped_mis)
#     if lost_mis > 0 and mis_summary: 
#         mis_summary[0]['no_of_visit'] += lost_mis


# ======================================================================
# MIS DASHBOARD - ROUTES
# ======================================================================

@app.route('/mis-dashboard')
@login_required
@department_required('collection')
def mis_dashboard():
    emp = session.get('employee', {})
    show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()

    # ── SECURITY LOCK (Fixed typo: 'code' instead of 'emp_code') ──
    is_admin = emp.get('is_admin', False)
    enforced_mis = str(emp.get('code', '')).strip().upper() if not is_admin else None
    
    if enforced_mis:
        mis = enforced_mis  # Forcefully overwrite any requested MIS with their own

    df = load_cluster_csv()
    original_rows = len(df)

    if df.empty:
        return render_template('mis_dashboard.html',
            module_name='MIS Dashboard', current_date=datetime.now().strftime('%d %b %Y'),
            date_from='', date_to='', yesterday='', mis_list=[], buckets=[],
            mis_summary=[], bucket_rows=[], totals={c: 0 for c in CLUSTER_SUM_COLS},
            kpis={'total_visits': 0, 'total_collection': 0}, back_url=get_back_url(),
            employee_name=emp.get('name', ''), is_admin=is_admin,
            filter_info={'filtered_rows': 0, 'original_rows': 0}, enumerate=enumerate,
            enforced_mis=enforced_mis # <-- Pass to UI
        )

    dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

    name_map = {}
    if 'mis_name' in dff.columns and 'mis_code' in dff.columns:
        name_map = dff[dff['mis_name'] != ''].groupby('mis_code')['mis_name'].first().to_dict()

    bucket_rows = agg_cluster(dff, 'mis_code', 'bucket')
    for r in bucket_rows:
        r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

    mis_summary = agg_cluster(dff, 'mis_code')
    for r in mis_summary:
        r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

    totals = cluster_totals(bucket_rows)
    kpis = cluster_kpis(bucket_rows)
    
    inject_dynamic_mis_visits(bucket_rows, mis_summary, kpis, totals, df, date_from, date_to, show_all, cluster, bucket, mis, executive)

    # Build formatted Dropdowns
    mis_list_raw = df[['mis_code', 'mis_name']].dropna().drop_duplicates(subset=['mis_code']) if 'mis_code' in df.columns else pd.DataFrame()
    mis_list = sorted([
        {'code': str(row['mis_code']).strip(), 'name': str(row.get('mis_name', '')).strip()}
        for _, row in mis_list_raw.iterrows()
        if str(row['mis_code']).strip() not in ('', 'nan', 'Unknown')
    ], key=lambda x: x['name'] or x['code'])

    buckets = sorted([
        str(b) for b in df['bucket'].dropna().unique()
        if str(b).strip() not in ('', 'nan', 'Unknown')
    ]) if 'bucket' in df.columns else []

    return render_template('mis_dashboard.html',
        module_name='MIS Dashboard',
        current_date=datetime.now().strftime('%d %b %Y'),
        date_from=date_from,
        date_to=date_to,
        yesterday=(datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'),
        show_all=show_all,
        mis_list=mis_list,
        buckets=buckets,
        mis_summary=mis_summary,
        bucket_rows=bucket_rows,
        totals=totals,
        kpis=kpis,
        back_url=get_back_url(),
        employee_name=emp.get('name', ''),
        is_admin=is_admin,
        filter_info={'filtered_rows': len(dff), 'original_rows': original_rows},
        enforced_mis=enforced_mis, # <-- Pass to UI
        enumerate=enumerate,
    )

@app.route('/api/mis-dashboard/filter')
@login_required
@department_required('collection')
def api_mis_filter():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()
        
        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        enforced_mis = str(emp.get('code', '')).strip().upper() if not is_admin else None
        if enforced_mis: mis = enforced_mis

        df = load_cluster_csv()
        original_rows = len(df)

        if df.empty:
            return jsonify({'success': False, 'error': 'CSV failed to load - check terminal logs'})

        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        name_map = {}
        if 'mis_name' in dff.columns and 'mis_code' in dff.columns:
            name_map = dff[dff['mis_name'] != ''].groupby('mis_code')['mis_name'].first().to_dict()

        bucket_rows = agg_cluster(dff, 'mis_code', 'bucket')
        for r in bucket_rows:
            r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

        mis_summary = agg_cluster(dff, 'mis_code')
        for r in mis_summary:
            r['mis_name'] = name_map.get(r.get('mis_code', ''), r.get('mis_code', ''))

        totals = cluster_totals(bucket_rows)
        kpis = cluster_kpis(bucket_rows)
        
        inject_dynamic_mis_visits(bucket_rows, mis_summary, kpis, totals, df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        mis_list_raw = dff[['mis_code', 'mis_name']].dropna().drop_duplicates(subset=['mis_code']) if 'mis_code' in dff.columns else pd.DataFrame()
        mis_list = sorted([
            {'code': str(row['mis_code']).strip(), 'name': str(row.get('mis_name', '')).strip()}
            for _, row in mis_list_raw.iterrows()
            if str(row['mis_code']).strip() not in ('', 'nan', 'Unknown')
        ], key=lambda x: x['name'] or x['code'])

        return jsonify({
            'success': True,
            'bucket_rows': bucket_rows,
            'mis_summary': mis_summary,
            'totals': totals,
            'kpis': kpis,
            'mis_list': mis_list,
            'filter_info': {'filtered_rows': len(dff), 'original_rows': original_rows},
            'enforced_mis': enforced_mis
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/mis-dashboard/executive')
@login_required
@department_required('collection')
def api_mis_executive():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, _ = get_cluster_request_params()
        
        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        enforced_mis = str(emp.get('code', '')).strip().upper() if not is_admin else None
        if enforced_mis: mis = enforced_mis

        df = load_cluster_csv()
        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis)

        exec_rows = []
        if 'executive_code' in dff.columns:
            rows = agg_cluster(dff, 'executive_code')
            name_map = {}
            if 'executive_name' in dff.columns:
                name_map = dff[dff['executive_name'] != ''].groupby('executive_code')['executive_name'].first().to_dict()

            for r in rows:
                code = r.get('executive_code', '')
                r['executive_name'] = name_map.get(code, code)
                exec_rows.append(r)
            exec_rows.sort(key=lambda x: x.get('executive_name', ''))

        totals = cluster_totals(exec_rows)
        return jsonify({'success': True, 'exec_rows': exec_rows, 'totals': totals, 'count': len(exec_rows)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/mis-dashboard/loan-detail')
@login_required
@department_required('collection')
def api_mis_loan_detail():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()
        
        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        enforced_mis = str(emp.get('code', '')).strip().upper() if not is_admin else None
        if enforced_mis: mis = enforced_mis

        df = load_cluster_csv()
        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        display_cols = [
            'loan_no', 'loan_type', 'product_details', 'bucket',
            'pos', 'amount_deposit', 'collection_amount', 'emi',
            'ReceiptDate', 'process_status', 'write_off',
            'rollback_count', 'rollback_pos', 'no_of_visit',
            'no_of_emi_received', 'fund_loan_visit',
            'fund_loan_collection', 'sme_pl_collection',
            'executive_name', 'executive_code',
            'mis_code', 'mis_name', 'cluster_name',
        ]
        
        available = [c for c in display_cols if c in dff.columns]
        if not available:
            return jsonify({'success': False, 'error': 'No data columns found'}), 500

        records = []
        for _, row in dff[available].head(1000).iterrows():
            rec = {}
            for c in available:
                val = row.get(c)
                if pd.isna(val):
                    rec[c] = '—'
                elif hasattr(val, 'strftime'):
                    rec[c] = val.strftime('%Y-%m-%d')
                elif isinstance(val, (int, float)):
                    rec[c] = round(float(val), 2)
                else:
                    rec[c] = str(val).strip() if val else '—'
            records.append(rec)
        
        return jsonify({'success': True, 'records': records, 'columns': available, 'count': len(dff), 'shown': len(records)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/download/mis-dashboard')
@login_required
@department_required('collection')
def download_mis_dashboard():
    try:
        emp = session.get('employee', {})
        show_all, date_from, date_to, cluster, bucket, mis, executive = get_cluster_request_params()
        
        # ── SECURITY LOCK ──
        is_admin = emp.get('is_admin', False)
        enforced_mis = str(emp.get('code', '')).strip().upper() if not is_admin else None
        if enforced_mis: mis = enforced_mis

        df = load_cluster_csv()
        dff = filter_cluster_df(df, date_from, date_to, show_all, cluster, bucket, mis, executive)

        out = BytesIO()
        with pd.ExcelWriter(out, engine='openpyxl') as writer:
            # Sheet 1: MIS Bucket
            brows = agg_cluster(dff, 'mis_code', 'bucket')
            if brows: pd.DataFrame(brows).to_excel(writer, sheet_name='MIS Bucket', index=False)

            # Sheet 2: MIS Summary
            mrows = agg_cluster(dff, 'mis_code')
            if mrows: pd.DataFrame(mrows).to_excel(writer, sheet_name='MIS Summary', index=False)

            # Sheet 3: Executive Summary
            if 'executive_code' in dff.columns:
                erows = agg_cluster(dff, 'executive_code')
                if erows: pd.DataFrame(erows).to_excel(writer, sheet_name='Executive Summary', index=False)

            # Sheet 4: Raw Data
            export_df = dff.rename(columns=CLUSTER_COL_MAP)
            export_df.to_excel(writer, sheet_name='Raw Data', index=False)

        out.seek(0)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        label = (mis or 'all').replace(' ', '_')
        fname = f"mis_{label}_{ts}.xlsx"

        return send_file(out, download_name=fname, as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    except Exception as e:
        return jsonify({'error': str(e)}), 500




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