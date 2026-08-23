from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from models_mongo import Certificate, Institution, User
from utils import (generate_certificate_code, generate_qr_code, calculate_certificate_hash, 
                   store_blockchain_hash, log_audit_action, validate_email_domain)
from datetime import datetime, date
import re

from blueprints.institution_extension import institution_extension_bp
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from models_mongo import Certificate, Institution, User
from utils import (generate_certificate_code, generate_qr_code, calculate_certificate_hash, 
                   store_blockchain_hash, log_audit_action, validate_email_domain)

institution_bp = Blueprint('institution', __name__)

institution_bp.register_blueprint(institution_extension_bp)

def institution_required(f):
    """Decorator to ensure only institutions can access"""
    def decorated_function(*args, **kwargs):
        print(f"institution_required: is_authenticated={current_user.is_authenticated}, user_type={getattr(current_user, 'user_type', None)}")
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('auth.login'))
        if current_user.user_type != 'institution':
            flash('Access denied. Institutions only.', 'error')
            return redirect(url_for('public.index'))
        if not current_user.is_approved:
            flash('Your institution account is pending approval.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@institution_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        domain = request.form.get('domain')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        contact_person = request.form.get('contact_person')
        phone = request.form.get('phone')
        registration_number = request.form.get('registration_number')
        address = request.form.get('address')
        
        # Validation
        if not all([name, email, domain, password, contact_person]):
            flash('Please fill all required fields.', 'error')
            return render_template('institution/register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('institution/register.html')
        
        if len(password) < 8:
            flash('Password must be at least 8 characters long.', 'error')
            return render_template('institution/register.html')
        
        # Check if email domain matches provided domain
        email_domain = email.split('@')[1] if '@' in email else ''
        if email_domain != domain:
            flash('Email domain must match the provided institution domain.', 'error')
            return render_template('institution/register.html')
        
        # Check if email or domain already exists
        existing = Institution.objects.filter(
            (Institution.email == email) | (Institution.domain == domain)
        ).first()
        
        if existing:
            flash('Institution with this email or domain already exists.', 'error')
            return render_template('institution/register.html')
        
        # Create new institution
        new_institution = Institution(
            name=name,
            email=email,
            domain=domain,
            password_hash=generate_password_hash(password),
            contact_person=contact_person,
            phone=phone,
            registration_number=registration_number,
            address=address,
            is_verified=False,
            is_approved=False
        )
        
        new_institution.save()
        
        log_audit_action('institution_registered', 'institution', new_institution.id)
        
        flash('Registration submitted successfully! Your account is pending approval.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('institution/register.html')

@institution_bp.route('/dashboard')
@login_required
@institution_required
def dashboard():
    # Get institution's issued certificates
    certificates = Certificate.objects.filter(issuer=current_user.id).order_by('-created_at')
    
    # Statistics
    total_issued = len(certificates)
    valid_certs = len([c for c in certificates if c.get_status() == 'Valid'])
    expired_certs = len([c for c in certificates if c.get_status() == 'Expired'])
    revoked_certs = len([c for c in certificates if c.get_status() == 'Revoked'])
    
    # Recent certificates (last 10)
    recent_certificates = certificates[:10]
    
    stats = {
        'total_issued': total_issued,
        'valid': valid_certs,
        'expired': expired_certs,
        'revoked': revoked_certs,
        'issuing_limit': current_user.issuing_limit,
        'remaining_limit': current_user.issuing_limit - current_user.certificates_issued
    }
    
    return render_template('institution/dashboard.html', 
                         certificates=recent_certificates, 
                         stats=stats)

@institution_bp.route('/issue', methods=['GET', 'POST'])
@login_required
@institution_required
def issue():
    if request.method == 'POST':
        holder_name = request.form.get('holder_name')
        holder_email = request.form.get('holder_email')
        certificate_title = request.form.get('certificate_title')
        certificate_type = request.form.get('certificate_type')
        date_of_issue_str = request.form.get('date_of_issue')
        date_of_expiry_str = request.form.get('date_of_expiry')
        face_image = request.files.get('face_image')
        
        # Validation
        if not all([holder_name, certificate_title, certificate_type, date_of_issue_str]):
            flash('Please fill all required fields.', 'error')
            return render_template('institution/issue.html')
        
        # Check issuing limit
        if current_user.certificates_issued >= current_user.issuing_limit:
            flash('You have reached your certificate issuing limit. Please contact admin.', 'error')
            return render_template('institution/issue.html')
        
        # Parse dates
        try:
            date_of_issue = datetime.strptime(date_of_issue_str, '%Y-%m-%d').date()
            date_of_expiry = None
            if date_of_expiry_str:
                date_of_expiry = datetime.strptime(date_of_expiry_str, '%Y-%m-%d').date()
                if date_of_expiry <= date_of_issue:
                    flash('Expiry date must be after issue date.', 'error')
                    return render_template('institution/issue.html')
        except ValueError:
            flash('Invalid date format.', 'error')
            return render_template('institution/issue.html')
        
        # Generate unique certificate code with retry limit
        max_attempts = 5
        attempts = 0
        code = generate_certificate_code()
        while Certificate.objects.filter(code=code).first():
            attempts += 1
            if attempts >= max_attempts:
                flash('Failed to generate unique certificate code. Please try again.', 'error')
                return render_template('institution/issue.html')
            code = generate_certificate_code()
        
        # Find holder if email provided
        holder = None
        if holder_email:
            holder = User.objects.filter(email=holder_email).first()
        
        # Save face image if provided
        face_image_path = None
        if face_image:
            filename = f"face_{code}_{int(datetime.utcnow().timestamp())}.png"
            save_path = f"static/face_images/{filename}"
            face_image.save(save_path)
            face_image_path = save_path
        
        # Check for existing certificate with same code before creating
        existing_cert = Certificate.objects.filter(code=code).first()
        if existing_cert:
            flash('Certificate with this code already exists. Please try again.', 'error')
            return render_template('institution/issue.html')
        
        # Create certificate
        certificate = Certificate(
            code=code,
            holder_name=holder_name,
            holder_email=holder_email,
            certificate_title=certificate_title,
            certificate_type=certificate_type,
            date_of_issue=date_of_issue,
            date_of_expiry=date_of_expiry,
            holder=holder if holder else None,
            issuer=current_user,
            face_image_path=face_image_path,
            liveness_verified=request.form.get('liveness_verified') == 'true',  # Capture liveness verification
            blockchain_tx_hash=None,  # Set default or update after blockchain interaction
            block_number=None  # Set default or update after blockchain interaction
        )
        
        # Calculate and store blockchain hash
        cert_data = {
            'code': code,
            'holder_name': holder_name,
            'certificate_title': certificate_title,
            'issuer_name': current_user.name,
            'date_of_issue': date_of_issue.isoformat()
        }
        
        data_hash = calculate_certificate_hash(cert_data)
        blockchain_hash = store_blockchain_hash(code, data_hash)
        certificate.blockchain_hash = blockchain_hash
        
        certificate.save()
        
        # Update institution's certificate count
        current_user.certificates_issued += 1
        current_user.save()
        
        log_audit_action('certificate_issued', 'certificate', certificate.id, 
                        f'Code: {code}, Holder: {holder_name}')
        
        flash(f'Certificate issued successfully! Code: {code}', 'success')
        return redirect(url_for('institution.view_certificate', cert_id=certificate.id))
    
    return render_template('institution/issue.html')

@institution_bp.route('/certificates')
@login_required
@institution_required
def certificates():
    from flask_paginate import Pagination, get_page_parameter

    class PaginationWrapper:
        def __init__(self, items, page, per_page, total):
            self.items = items
            self.page = page
            self.per_page = per_page
            self.total = total
            self.pages = (total + per_page - 1) // per_page

        @property
        def has_prev(self):
            return self.page > 1

        @property
        def has_next(self):
            return self.page < self.pages

        @property
        def prev_num(self):
            return self.page - 1 if self.has_prev else None

        @property
        def next_num(self):
            return self.page + 1 if self.has_next else None

        def iter_pages(self, left_edge=2, left_current=2,
                       right_current=5, right_edge=2):
            last = 0
            for num in range(1, self.pages + 1):
                if num <= left_edge or \
                   (num > self.page - left_current - 1 and
                    num < self.page + right_current) or \
                   num > self.pages - right_edge:
                    if last + 1 != num:
                        yield None
                    yield num
                    last = num

    page = request.args.get(get_page_parameter(), type=int, default=1)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')

    query = Certificate.objects.filter(issuer=current_user)

    if search:
        query = query.filter(
            (Certificate.holder_name.contains(search)) |
            (Certificate.certificate_title.contains(search)) |
            (Certificate.code.contains(search))
        )

    if status_filter:
        query = query.filter(status=status_filter)

    total = query.count()
    per_page = 20
    certificates = query.order_by('-created_at').skip((page - 1) * per_page).limit(per_page)

    pagination = PaginationWrapper(certificates, page, per_page, total)

    return render_template('institution/certificates.html',
                           certificates=pagination,
                           pagination=pagination,
                           search=search,
                           status_filter=status_filter)

@institution_bp.route('/certificate/<string:cert_id>')
@login_required
@institution_required
def view_certificate(cert_id):
    certificate = Certificate.objects(id=cert_id, issuer=current_user.id).first()
    
    if not certificate:
        flash('Certificate not found.', 'error')
        return redirect(url_for('institution.certificates'))
    
    # Generate QR code for verification
    verification_url = url_for('public.verify', code=certificate.code, _external=True)
    qr_code = generate_qr_code(verification_url)
    
    return render_template('institution/certificate_detail.html', 
                         certificate=certificate, 
                         qr_code=qr_code)

@institution_bp.route('/revoke/<string:cert_id>', methods=['POST'])
@login_required
@institution_required
def revoke_certificate(cert_id):
    certificate = Certificate.objects(id=cert_id, issuer=current_user.id).first()
    
    if not certificate:
        flash('Certificate not found.', 'error')
        return redirect(url_for('institution.certificates'))
    
    if certificate.status == 'Revoked':
        flash('Certificate is already revoked.', 'warning')
        return redirect(url_for('institution.view_certificate', cert_id=cert_id))
    
    reason = request.form.get('reason', 'No reason provided')
    
    certificate.status = 'Revoked'
    certificate.revoked_at = datetime.utcnow()
    certificate.revoked_reason = reason
    
    certificate.save()
    
    log_audit_action('certificate_revoked', 'certificate', certificate.id, 
                    f'Code: {certificate.code}, Reason: {reason}')
    
    flash('Certificate has been revoked.', 'success')
    return redirect(url_for('institution.view_certificate', cert_id=cert_id))

@institution_bp.route('/users')
@login_required
@institution_required
def users():
    # Get users who have certificates from this institution
    user_ids = Certificate.objects(issuer=current_user.id, holder__ne=None).distinct('holder')
    
    users = User.objects(id__in=user_ids)
    
    return render_template('institution/users.html', users=users)

import io
from flask import send_file, url_for, jsonify
# Removed WeasyPrint import due to system dependency issues
# from weasyprint import HTML
from utils import send_email_alert, format_certificate_data_for_pdf, log_audit_action

@institution_bp.route('/certificate/<string:cert_id>/pdf')
@login_required
@institution_required
def generate_certificate_pdf(cert_id):
    # Deprecated route, use institution_extension blueprint for PDF generation
    return "PDF generation moved to institution_extension blueprint", 410

@institution_bp.route('/certificate/<string:cert_id>/notify', methods=['POST'])
@login_required
@institution_required
def notify_certificate_holder(cert_id):
    certificate = Certificate.objects(id=cert_id, issuer=current_user.id).first()
    if not certificate:
        return jsonify({'success': False, 'message': 'Certificate not found.'}), 404
    if not certificate.holder_email:
        return jsonify({'success': False, 'message': 'Holder email not available.'}), 400

    verification_url = url_for('public.verify', code=certificate.code, _external=True)
    subject = f'Your Certificate {certificate.certificate_title} is Available'
    message = f'Dear {certificate.holder_name},\n\nYour certificate "{certificate.certificate_title}" has been issued. You can verify it here: {verification_url}\n\nBest regards,\nIDVault Team'

    email_sent = send_email_alert(certificate.holder_email, subject, message)
    if email_sent:
        log_audit_action('notify_holder', 'certificate', str(certificate.id), f'Notification sent to {certificate.holder_email}')
        return jsonify({'success': True, 'message': 'Notification sent successfully.'})
    else:
        return jsonify({'success': False, 'message': 'Failed to send notification email.'}), 500
