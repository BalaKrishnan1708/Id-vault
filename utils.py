import hashlib
import uuid
import qrcode
import os
from io import BytesIO
import base64
from datetime import datetime
from models import AuditLog, BlockchainLedger
from app import db
from flask import request
from flask_login import current_user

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
    # In a real implementation, this would interact with a smart contract
    transaction_hash = hashlib.sha256(f"{certificate_code}{data_hash}{datetime.utcnow()}".encode()).hexdigest()
    
    ledger_entry = BlockchainLedger(
        certificate_code=certificate_code,
        data_hash=data_hash,
        transaction_hash=transaction_hash,
        status='Confirmed'
    )
    
    db.session.add(ledger_entry)
    db.session.commit()
    
    return transaction_hash

def verify_blockchain_hash(certificate_code, data_hash):
    """Verify hash against blockchain record"""
    ledger_entry = BlockchainLedger.query.filter_by(
        certificate_code=certificate_code,
        data_hash=data_hash
    ).first()
    
    return ledger_entry is not None and ledger_entry.status == 'Confirmed'

def log_audit_action(action, entity_type, entity_id, details=None):
    """Log action to audit trail"""
    if current_user.is_authenticated:
        performed_by_type = current_user.user_type
        performed_by_id = current_user.id
    else:
        performed_by_type = 'anonymous'
        performed_by_id = 0
    
    audit_log = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        performed_by_type=performed_by_type,
        performed_by_id=performed_by_id,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    
    db.session.add(audit_log)
    db.session.commit()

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
