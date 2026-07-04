SendGrid / Mailgun setup

SendGrid (recommended for simplicity):
- Signup: https://sendgrid.com/
- Create an API Key: Settings → API Keys → Create API Key
  - Give it a name (e.g. "notificador_empleos") and the minimum permission: "Mail Send" (or Full Access for testing).
- Store the key in your environment as `SENDGRID_API_KEY` and set `EMAIL_PROVIDER=sendgrid` in your `.env` file.

Mailgun (requires domain verification):
- Signup: https://www.mailgun.com/
- Add and verify a sending domain (you may use Mailgun sandbox for testing)
- Obtain the API key in the Domain settings
- Set `MAILGUN_API_KEY` and `MAILGUN_DOMAIN` in your `.env`, and `EMAIL_PROVIDER=mailgun`.

.env example entries (do not commit real secrets):

EMAIL_PROVIDER=sendgrid
SENDGRID_API_KEY=SG.xxxxxx

# or for Mailgun
EMAIL_PROVIDER=mailgun
MAILGUN_API_KEY=key-xxxxxxxx
MAILGUN_DOMAIN=mg.example.com

Notes:
- For SendGrid the script uses the HTTP API v3 and `SENDGRID_API_KEY`.
- For Mailgun the script uses the Domain HTTP API and requires a verified domain.
- If you prefer SMTP leave `EMAIL_PROVIDER` unset or set to `smtp` and provide `EMAIL_SENDER` and `EMAIL_PASSWORD`.
