V5.1 based on V4.8. Select workspace in sidebar. Retain works without macro upload. Google Sheets persistence requires a private spreadsheet and a Google Cloud service account with Sheets API enabled. Share spreadsheet with service account email as Editor. Configure Streamlit secrets (never commit credentials):
[retain]
spreadsheet_id = "YOUR_ID"
worksheet = "Retain"
[google_service_account]
# Paste service account JSON fields as TOML, including private_key and client_email.
Create empty worksheet Retain. App creates header. Use private authenticated hosting for real QC records; public app exposes records to visitors. No Google OAuth login or Minitab integration. Demo records session-only. Retain export tables only. Existing macro export remains. Syntax checked only.
