import os
import base64
import pickle
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import pandas as pd
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

PDF_FOLDER      = "/Users/path/to/your/pdfs/"         
EMAIL_SHEET     = "/Users/path/to/your/emails.xlsx"
SENDER_EMAIL    = "youremail@gmail.com"                        

EMAIL_SUBJECT   = "Letter - 2026"
EMAIL_BODY      = """Dear Student,

Please find your endorsement letter attached. You can now begin your application process to attend the meetings.

If you have any questions, please email example@gmail.com. 

Best regards,
John Smith
Program Coordinator"""

SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]


def get_gmail_service():
    creds = None
    if os.path.exists("token.pickle"):
        with open("token.pickle", "rb") as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open("token.pickle", "wb") as token:
            pickle.dump(creds, token)

    return build("gmail", "v1", credentials=creds)


def build_email(sender, recipient_email, recipient_name, pdf_path):
    msg = MIMEMultipart()
    msg["From"]    = sender
    msg["To"]      = recipient_email
    msg["Subject"] = EMAIL_SUBJECT.format(name=recipient_name)

    msg.attach(MIMEText(EMAIL_BODY.format(name=recipient_name), "plain"))

    with open(pdf_path, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f'attachment; filename="{os.path.basename(pdf_path)}"'
    )
    msg.attach(part)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    return {"message": {"raw": raw}}


def create_draft(service, email_data):
    draft = service.users().drafts().create(
        userId="me",
        body=email_data
    ).execute()
    return draft


def main():
    # Load email lookup from spreadsheet
    df = pd.read_excel(EMAIL_SHEET)
    df = df.iloc[:, [1, 2]]  # column B and C (0-indexed)
    df.columns = ["name", "email"]
    df["name"] = df["name"].str.strip()
    email_lookup = dict(zip(df["name"], df["email"]))

    # Authenticate with Gmail
    service = get_gmail_service()

    # Loop through PDFs
    pdf_files = [f for f in os.listdir(PDF_FOLDER) if f.endswith(".pdf")]

    success = 0
    skipped = 0

    for pdf_file in pdf_files:
        recipient_name = os.path.splitext(pdf_file)[0]
        pdf_path = os.path.join(PDF_FOLDER, pdf_file)

        if recipient_name not in email_lookup:
            print(f"⚠️  No email found for '{recipient_name}' — skipping")
            skipped += 1
            continue

        recipient_email = email_lookup[recipient_name]

        email_data = build_email(
            sender=SENDER_EMAIL,
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            pdf_path=pdf_path
        )

        create_draft(service, email_data)
        print(f"✅  Draft created for {recipient_name} ({recipient_email})")
        success += 1

    print(f"\nDone! {success} drafts created, {skipped} skipped.")


if __name__ == "__main__":
    main()