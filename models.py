# The following SQLAlchemy models are retained as is for reference.
# The project is migrating to MongoDB, so these models will be replaced with MongoDB document models.
# Please do not modify these models directly; instead, implement MongoDB models separately.

from extensions import db
from flask_login import UserMixin
from datetime import datetime
import uuid

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    full_name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    device_id = db.Column(db.String(100), nullable=True)
    date_of_birth = db.Column(db.Date, nullable=True)
    national_id = db.Column(db.String(50), nullable=True)
    is_verified = db.Column(db.Boolean, default=False)
    is_suspended = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    certificates = db.relationship('Certificate', backref='holder', lazy=True)
    
    @property
    def user_type(self):
        return 'user'

class Institution(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    domain = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    registration_number = db.Column(db.String(100), nullable=True)
    address = db.Column(db.Text, nullable=True)
    contact_person = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    is_verified = db.Column(db.Boolean, default=False)
    is_approved = db.Column(db.Boolean, default=False)
    issuing_limit = db.Column(db.Integer, default=1000)
    certificates_issued = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    issued_certificates = db.relationship('Certificate', backref='issuer', lazy=True)
    
    @property
    def user_type(self):
        return 'institution'

class Certificate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(19), unique=True, nullable=False)  # XXXX-XXXX-XXXX-XXXX
    holder_name = db.Column(db.String(100), nullable=False)
    holder_email = db.Column(db.String(120), nullable=True)
    certificate_title = db.Column(db.String(200), nullable=False)
    certificate_type = db.Column(db.String(50), nullable=False)
    date_of_issue = db.Column(db.Date, nullable=False)
    date_of_expiry = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), default='Valid')  # Valid, Revoked, Expired
    blockchain_hash = db.Column(db.String(64), nullable=True)
    pdf_path = db.Column(db.String(255), nullable=True)
    qr_code_path = db.Column(db.String(255), nullable=True)
    face_image_path = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    revoked_at = db.Column(db.DateTime, nullable=True)
    revoked_reason = db.Column(db.Text, nullable=True)
    
    # Foreign Keys
    holder_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    issuer_id = db.Column(db.Integer, db.ForeignKey('institution.id'), nullable=False)
    
    def is_expired(self):
        if self.date_of_expiry:
            return datetime.now().date() > self.date_of_expiry
        return False
    
    def get_status(self):
        if self.status == 'Revoked':
            return 'Revoked'
        elif self.is_expired():
            return 'Expired'
        return 'Valid'

class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(100), nullable=True)
    is_super_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    
    @property
    def user_type(self):
        return 'admin'

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)  # certificate, user, institution
    entity_id = db.Column(db.Integer, nullable=False)
    performed_by_type = db.Column(db.String(50), nullable=False)  # admin, institution, user
    performed_by_id = db.Column(db.Integer, nullable=False)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class BlockchainLedger(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    certificate_code = db.Column(db.String(19), nullable=False)
    data_hash = db.Column(db.String(64), nullable=False)
    transaction_hash = db.Column(db.String(64), nullable=True)
    block_number = db.Column(db.Integer, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='Pending')  # Pending, Confirmed, Failed
