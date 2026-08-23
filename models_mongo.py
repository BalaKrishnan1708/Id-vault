from datetime import datetime
from mongoengine import Document, StringField, EmailField, BooleanField, DateTimeField, DateField, IntField, ReferenceField, ListField

class User(Document):
    email = EmailField(required=True, unique=True)
    email_verified = BooleanField(default=False)
    backup_email = EmailField(required=True)  # Backup email for recovery
    phone = StringField()
    full_name = StringField(required=True)
    password_hash = StringField(required=True)
    device_id = StringField()
    date_of_birth = DateField(required=True)
    birth_place = StringField(required=True)  # Security question 1
    first_pet = StringField(required=True)    # Security question 2
    school_name = StringField(required=True)  # Security question 3
    national_id = StringField()
    is_verified = BooleanField(default=False)
    is_suspended = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.utcnow)
    certificates = ListField(ReferenceField('Certificate'))

    meta = {'collection': 'user'}

    @property
    def user_type(self):
        return 'user'

    @property
    def is_authenticated(self):
        return True

    @property
    def is_active(self):
        return not self.is_suspended

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

class Institution(Document):
    name = StringField(required=True)
    email = EmailField(required=True, unique=True)
    domain = StringField(required=True)
    password_hash = StringField(required=True)
    registration_number = StringField()
    address = StringField()
    contact_person = StringField(required=True)
    phone = StringField()
    is_verified = BooleanField(default=False)
    is_approved = BooleanField(default=False)
    issuing_limit = IntField(default=1000)
    certificates_issued = IntField(default=0)
    created_at = DateTimeField(default=datetime.utcnow)
    issued_certificates = ListField(ReferenceField('Certificate'))

    meta = {'collection': 'institution'}

    @property
    def user_type(self):
        return 'institution'

    @property
    def is_authenticated(self):
        return True

    @property
    def is_active(self):
        return self.is_approved

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

class Certificate(Document):
    code = StringField(required=True, unique=True)
    holder_name = StringField(required=True)
    holder_email = EmailField()
    certificate_title = StringField(required=True)
    certificate_type = StringField(required=True)
    date_of_issue = DateField(required=True)
    date_of_expiry = DateField()
    status = StringField(default='Valid')
    blockchain_hash = StringField()
    blockchain_tx_hash = StringField()
    block_number = IntField()
    pdf_path = StringField()
    qr_code_path = StringField()
    face_image_path = StringField()
    liveness_verified = BooleanField(default=False)  # New field for liveness detection
    created_at = DateTimeField(default=datetime.utcnow)
    revoked_at = DateTimeField()
    revoked_reason = StringField()
    holder = ReferenceField(User)
    issuer = ReferenceField(Institution)

    meta = {'collection': 'certificate'}

    def is_expired(self):
        if self.date_of_expiry:
            return datetime.utcnow().date() > self.date_of_expiry
        return False

    def get_status(self):
        if self.status == 'Revoked':
            return 'Revoked'
        elif self.is_expired():
            return 'Expired'
        return 'Valid'

class Admin(Document):
    username = StringField(required=True, unique=True)
    email = EmailField(required=True, unique=True)
    password_hash = StringField(required=True)
    full_name = StringField()
    is_super_admin = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.utcnow)
    last_login = DateTimeField()

    meta = {'collection': 'admin'}

    @property
    def user_type(self):
        return 'admin'

    @property
    def is_authenticated(self):
        return True

    @property
    def is_active(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

class AuditLog(Document):
    action = StringField(required=True)
    entity_type = StringField(required=True)
    entity_id = StringField(required=True)
    performed_by_type = StringField(required=True)
    performed_by_id = StringField(required=True)
    details = StringField()
    ip_address = StringField()
    user_agent = StringField()
    timestamp = DateTimeField(default=datetime.utcnow)

    meta = {'collection': 'audit_log'}

class BlockchainLedger(Document):
    certificate_code = StringField(required=True)
    data_hash = StringField(required=True)
    transaction_hash = StringField()
    block_number = IntField()
    timestamp = DateTimeField(default=datetime.utcnow)
    status = StringField(default='Pending')

    meta = {'collection': 'blockchain_ledger'}
