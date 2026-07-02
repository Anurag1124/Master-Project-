import requests
import pandas as pd
from io import StringIO
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

# =====================================
# EMAIL CONFIG
# =====================================
SMTP_SERVER = "mail.multifysolutions.com"
SMTP_PORT = 587

SENDER_EMAIL = "noreply@multifysolutions.com"
SENDER_PASSWORD = "4_hCa18n1"

# ✅ TWO EMAILS ADDED HERE
FINAL_RECEIVERS = [
    "aditya.verma@srfcnbfc.in"
]

# =====================================
# CSV LINKS
# =====================================
CONNECT_APP_CSV = "https://metabase.srfc.tech/public/question/cb062bca-08cc-49d1-88f0-b9b068db85f1.csv"
MAIN_FILE_CSV = " https://metabase.srfc.tech/public/question/c48a16c2-93bc-466d-b815-dd08ed88959f.csv"
OFFICIAL_MAIL_CSV = "https://metabase.srfc.tech/public/question/56cdf453-ebf7-4a8e-a74e-345269097c8f.csv"

# =====================================
# CLEAN FUNCTION
# =====================================
def clean_code(col):
    return (
        col.astype(str)
        .str.strip()
        .str.upper()
        .str.replace(r"\s+", "", regex=True)
    )

# =====================================
# LOAD CSV
# =====================================
def load_csv(url, name):

    print(f"📥 Loading {name}...")

    response = requests.get(url)

    if response.status_code != 200:
        print(f"❌ Failed loading {name}")
        exit()

    df = pd.read_csv(StringIO(response.text))

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    if name == "Official Mail File":
        df.rename(columns={
            "employeecode": "srfc_code",
            "officialemailid": "official_email"
        }, inplace=True)

    print(f"✅ {name} Loaded ({len(df)} rows)")
    return df

# =====================================
# LOAD DATA
# =====================================
connect_df = load_csv(CONNECT_APP_CSV, "Connect App")
main_df = load_csv(MAIN_FILE_CSV, "Main File")
official_df = load_csv(OFFICIAL_MAIL_CSV, "Official Mail File")

# =====================================
# VALIDATE
# =====================================
if "regno" not in connect_df.columns:
    print("❌ regno missing")
    exit()

if "srfc_code" not in main_df.columns:
    print("❌ srfc_code missing")
    exit()

# =====================================
# CLEAN KEYS
# =====================================
connect_df["regno"] = clean_code(connect_df["regno"])
main_df["srfc_code"] = clean_code(main_df["srfc_code"])
official_df["srfc_code"] = clean_code(official_df["srfc_code"])

# =====================================
# MERGE
# =====================================
print("🔗 Merging Data...")

merged = pd.merge(
    connect_df,
    main_df,
    left_on="regno",
    right_on="srfc_code",
    how="inner"
)

merged = pd.merge(
    merged,
    official_df[["srfc_code", "official_email"]],
    on="srfc_code",
    how="left"
)

print(f"✅ Merge Completed ({len(merged)} records)")

# =====================================
# CREATE EXCEL
# =====================================
def create_excel_file(df):

    file_name = "employee_performance_report.xlsx"

    df = df.fillna("")

    df.to_excel(file_name, index=False)

    return file_name

# =====================================
# SEND EMAIL WITH ATTACHMENT
# =====================================
def send_email_with_attachment(receivers, file_path):

    try:
        msg = MIMEMultipart()
        msg["Subject"] = "Employee Performance Report (All Employees)"
        msg["From"] = SENDER_EMAIL

        # ✅ multiple emails
        msg["To"] = ", ".join(receivers)

        body = "Please find attached the Employee Performance Report."
        msg.attach(MIMEText(body, "plain"))

        # Attach file
        with open(file_path, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())

        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename={file_path}"
        )

        msg.attach(part)

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)

        # ✅ send to both
        server.sendmail(SENDER_EMAIL, receivers, msg.as_string())
        server.quit()

        print("✅ Email Sent to both recipients")

    except Exception as e:
        print("❌ Email Failed:", e)

# =====================================
# MAIN EXECUTION
# =====================================
print("\n📊 Creating Excel Report...")

excel_file = create_excel_file(merged)

print("📧 Sending Email...")

send_email_with_attachment(FINAL_RECEIVERS, excel_file)

print("\n✅ PROCESS COMPLETED")