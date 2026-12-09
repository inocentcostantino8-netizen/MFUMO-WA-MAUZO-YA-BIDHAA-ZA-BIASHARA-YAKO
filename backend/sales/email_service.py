import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "inocentcostantino8@gmail.com").strip()

def send_end_of_day_report(sales_total, profit_total, expenses_total, low_stock_count, receiver_email):
    """Inatuma ripoti ya funga duka kwa mtumiaji yeyote aliyelogin kupitia Brevo API."""
    if not BREVO_API_KEY:
        print("❌ [EMAIL ERROR]: BREVO_API_KEY haipo kwenye Environment Variables za Render!")
        return

    # Saa za Afrika Mashariki (Tanzania EAT = UTC + 3)
    eat_tz = timezone(timedelta(hours=3))
    tarehe_ya_leo = datetime.now(eat_tz).strftime('%d/%m/%Y %H:%M')

    subject = "📊 Ripoti ya SmartBiz Pro - Muhtasari wa Funga Duka Live"

    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1e293b; background: #f8fafc; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: #fff; padding: 25px; border-radius: 12px; border: 1px solid #e2e8f0;">
            <div style="text-align: center; border-bottom: 2px dashed #0d9488; padding-bottom: 15px; margin-bottom: 20px;">
                <h1 style="color: #0d9488; margin: 0;">SmartBiz Pro</h1>
                <p style="color: #64748b; margin: 5px 0 0 0;">Muhtasari wa Funga Duka</p>
            </div>
            <p>Habari <strong>{receiver_email}</strong>,</p>
            <p>Duka limefungwa rasmi. Hapa chini ni mahesabu ya leo kutoka kwenye hifadhidata ya MySQL:</p>
            <div style="margin: 20px 0; padding: 15px; background: #fafaf9; border-radius: 8px; border-left: 4px solid #0284c7;">
                <p style="margin: 5px 0;">💰 <strong>Jumla ya Mauzo ya Leo:</strong> <span style="color: #0284c7; font-weight: bold;">TSH {sales_total:,.2f}</span></p>
                <p style="margin: 5px 0;">💸 <strong>Matumizi ya Uendeshaji:</strong> <span style="color: #ef4444; font-weight: bold;">TSH {expenses_total:,.2f}</span></p>
                <hr style="border: 0; border-top: 1px dashed #e2e8f0; margin: 10px 0;">
                <p style="margin: 5px 0; font-size: 18px;">📈 <strong>FAIDA HALISI (Net Profit):</strong> <span style="color: #0d9488; font-weight: bold;">TSH {profit_total:,.2f}</span></p>
            </div>
            <div style="margin: 20px 0; padding: 15px; background: #fffbeb; border-radius: 8px; border-left: 4px solid #f97316;">
                <p style="margin: 0; color: #c2410c;">⚠️ <strong>Tahadhari ya Ghala:</strong> Bidhaa <strong>{low_stock_count}</strong> zimepungua stoki.</p>
            </div>
            <p style="font-style: italic; font-size: 13px; color: #64748b; text-align: center;">
                Imetolewa kiotomatiki na SmartBiz Pro tarehe {tarehe_ya_leo} (EAT).
            </p>
        </div>
    </body>
    </html>
    """

    payload = json.dumps({
        "sender": {"name": "SmartBiz Pro", "email": SENDER_EMAIL},
        "to": [{"email": receiver_email}],
        "subject": subject,
        "htmlContent": html_content
    }).encode("utf-8")

        brevo_endpoint = "https://api." + "brevo.com" + "/v3/smtp/email"

    req = urllib.request.Request(
        brevo_endpoint,
        data=payload,
        headers={
            "accept": "application/json",
            "api-key": BREVO_API_KEY,
            "content-type": "application/json",
            "User-Agent": "SmartBiz-Pro/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"🚀 [EMAIL SUCCESS]: Ripoti imetumwa kwa {receiver_email} (Status: {resp.status})")
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        print(f"❌ [BREVO API ERROR {e.code}]: {error_body}")
    except Exception as e:
        print(f"❌ [EMAIL ERROR]: {e}")
