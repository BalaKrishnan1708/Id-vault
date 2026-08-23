import hashlib
import uuid
import qrcode
import os
from io import BytesIO
import base64
from datetime import datetime
from models_mongo import AuditLog, BlockchainLedger
# from extensions import db
from flask import request
from flask_login import current_user
import jwt
import time
import subprocess
from didgiid import get_windows_uuid


JWT_SECRET = os.environ.get('JWT_SECRET', 'your_jwt_secret_key')
JWT_ALGORITHM = 'HS256'

def generate_certificate_code():
    """Generate a unique 16-character code in format XXXX-XXXX-XXXX-XXXX"""
    code = str(uuid.uuid4()).replace('-', '').upper()[:16]
    return f"{code[:4]}-{code[4:8]}-{code[8:12]}-{code[12:16]}"

def validate_certificate_code(code):
    """Validate certificate code format"""
    import re
    pattern = r'^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$'
    return bool(re.match(pattern, code))

def generate_qr_code(data, size=10):
    """Generate QR code and return as base64 string"""
    qr = qrcode.QRCode(version=1, box_size=size, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return f"data:image/png;base64,{img_str}"

def calculate_certificate_hash(certificate_data):
    """Calculate SHA-256 hash of certificate data"""
    data_string = f"{certificate_data['code']}{certificate_data['holder_name']}{certificate_data['certificate_title']}{certificate_data['issuer_name']}{certificate_data['date_of_issue']}"
    return hashlib.sha256(data_string.encode()).hexdigest()

def store_blockchain_hash(certificate_code, data_hash):
    """Simulate storing hash on blockchain"""
    from Crypto.Cipher import AES
    import base64
    import os

    # AES encryption key from env var or default (must be 32 bytes for AES-256)
    AES_KEY = os.environ.get('AES_KEY', 'ThisIsASecretKeyForAES256Encryption!!').encode('utf-8')[:32]

    def pad(s):
        block_size = AES.block_size
        padding = block_size - len(s) % block_size
        return s + (chr(padding) * padding).encode()

    def encrypt(raw):
        raw_padded = pad(raw.encode('utf-8'))
        iv = os.urandom(AES.block_size)
        cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
        encrypted = cipher.encrypt(raw_padded)
        return base64.b64encode(iv + encrypted).decode('utf-8')

    encrypted_data_hash = encrypt(data_hash)

    # In a real implementation, this would interact with a smart contract
    previous_tx = BlockchainLedger.objects.order_by('-id').first()
    prev_hash = previous_tx.transaction_hash if previous_tx else ''
    composite = f"{prev_hash}{certificate_code}{encrypted_data_hash}{datetime.utcnow()}"
    transaction_hash = hashlib.sha256(composite.encode()).hexdigest()
    
    ledger_entry = BlockchainLedger(
        certificate_code=certificate_code,
        data_hash=encrypted_data_hash,
        transaction_hash=transaction_hash,
        status='Confirmed'
    )
    
    ledger_entry.save()
    
    return transaction_hash

def verify_blockchain_hash(certificate_code, data_hash):
    """Verify hash against blockchain record"""
    from Crypto.Cipher import AES
    import base64
    import os

    # AES encryption key from env var or default (must be 32 bytes for AES-256)
    AES_KEY = os.environ.get('AES_KEY', 'ThisIsASecretKeyForAES256Encryption!!').encode('utf-8')[:32]

    def unpad(s):
        padding = s[-1]
        return s[:-padding]

    def decrypt(enc):
        enc = base64.b64decode(enc)
        iv = enc[:AES.block_size]
        cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
        decrypted = cipher.decrypt(enc[AES.block_size:])
        return unpad(decrypted).decode('utf-8')

    ledger_entry = BlockchainLedger.objects.filter(
        certificate_code=certificate_code
    ).first()

    if ledger_entry and ledger_entry.status == 'Confirmed':
        decrypted_hash = decrypt(ledger_entry.data_hash)
        return decrypted_hash == data_hash
    return False
        
def log_audit_action(action, entity_type, entity_id, details=None):
    """Log action to audit trail"""
    if current_user.is_authenticated:
        performed_by_type = current_user.user_type
        performed_by_id = str(current_user.id)
    else:
        performed_by_type = 'anonymous'
        performed_by_id = '0'
    
    audit_log = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        performed_by_type=performed_by_type,
        performed_by_id=performed_by_id,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    
    audit_log.save()

def validate_email_domain(email, allowed_domains=None):
    """Validate email domain for institutions"""
    if not allowed_domains:
        return True
    
    domain = email.split('@')[1] if '@' in email else ''
    return domain in allowed_domains

def format_certificate_data_for_pdf(certificate):
    """Format certificate data for PDF generation"""
    return {
        'code': certificate.code,
        'holder_name': certificate.holder_name,
        'certificate_title': certificate.certificate_title,
        'issuer_name': certificate.issuer.name,
        'date_of_issue': certificate.date_of_issue.strftime('%B %d, %Y'),
        'status': certificate.get_status(),
        'blockchain_hash': certificate.blockchain_hash
    }

def get_verification_url(certificate_code):
    """Get public verification URL for certificate"""
    from flask import url_for
    return url_for('public.verify', code=certificate_code, _external=True)

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

def send_email_alert(to_email, subject, message):
    smtp_server = 'smtp.gmail.com'
    smtp_port = 587
    smtp_user = os.environ.get('SMTP_USER')
    smtp_password = os.environ.get('SMTP_PASSWORD')

    if not smtp_user or not smtp_password:
        print("SMTP credentials not set in environment variables.")
        return False

    msg = MIMEMultipart()
    msg['From'] = smtp_user
    msg['To'] = to_email
    msg['Subject'] = subject

    msg.attach(MIMEText(message, 'plain'))

    try:
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(msg)
        server.quit()
        print(f"Email alert sent to {to_email}")
        return True
    except Exception as e:
        print(f"Failed to send email alert: {e}")
        return False

def send_verification_emails(email_list, verification_link):
    """Send verification emails to a list of email IDs."""
    smtp_server = 'smtp.gmail.com'
    smtp_port = 587
    smtp_user = os.environ.get('SMTP_USER')
    smtp_password = os.environ.get('SMTP_PASSWORD')

    if not smtp_user or not smtp_password:
        print("SMTP credentials not set in environment variables.")
        return False

    for email in email_list:
        msg = MIMEMultipart()
        msg['From'] = smtp_user
        msg['To'] = email
        msg['Subject'] = "Verify Your Identity"

        body = f"""
        Hello,

        Please verify your identity by clicking the link below:
        {verification_link}

        If you did not request this, please ignore this email.
        """
        msg.attach(MIMEText(body, 'plain'))

        try:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
            server.quit()
            print(f"Verification email sent to {email}")
        except Exception as e:
            print(f"Failed to send verification email to {email}: {e}")
            return False

    return True

from twilio.rest import Client

def send_sms_alert(to_phone, message):
    twilio_sid = os.environ.get('TWILIO_SID')
    twilio_token = os.environ.get('TWILIO_TOKEN')
    messaging_service_sid = os.environ.get('TWILIO_MESSAGING_SERVICE_SID')

    if not twilio_sid or not twilio_token or not messaging_service_sid:
        print("Twilio credentials not set in environment variables.")
        return False

    try:
        client = Client(twilio_sid, twilio_token)
        message = client.messages.create(
            messaging_service_sid=messaging_service_sid,
            body=message,
            to=to_phone
        )
        print(f"SMS alert sent to {to_phone}, SID: {message.sid}")
        return True
    except Exception as e:
        print(f"Exception sending SMS alert: {e}")
        return False

def send_whatsapp_alert(to_phone, message):
    # Example using Twilio WhatsApp API
    twilio_sid = os.environ.get('TWILIO_SID')
    twilio_token = os.environ.get('TWILIO_TOKEN')
    twilio_whatsapp_from = os.environ.get('TWILIO_WHATSAPP_FROM')

    if not twilio_sid or not twilio_token or not twilio_whatsapp_from:
        print("Twilio WhatsApp credentials not set in environment variables.")
        return False

    url = f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json"
    data = {
        'From': f'whatsapp:{twilio_whatsapp_from}',
        'To': f'whatsapp:{to_phone}',
        'Body': message
    }
    try:
        response = requests.post(url, data=data, auth=(twilio_sid, twilio_token))
        if response.status_code == 201:
            print(f"WhatsApp alert sent to {to_phone}")
            return True
        else:
            print(f"Failed to send WhatsApp alert: {response.text}")
            return False
    except Exception as e:
        print(f"Exception sending WhatsApp alert: {e}")
        return False


def get_windows_uuid():
    """Returns the Windows machine UUID"""
    try:
        output = subprocess.check_output('wmic csproduct get uuid', shell=True).decode()
        lines = output.strip().split('\n')
        machine_uuid = lines[1].strip() if len(lines) > 1 else str(uuid.uuid4())
        print(f"Fetched UUID: {machine_uuid}")  # Debugging log
        return machine_uuid
    except Exception as e:
        print(f"Error fetching UUID: {e}")
        return str(uuid.uuid4())


