from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from models import Certificate, Institution, User
from app import db
from utils import (generate_certificate_code, generate_qr_code, calculate_certificate_hash, 
                   store_blockchain_hash, log_audit_action, validate_email_domain)
from datetime import datetime, date
import re

institution_bp = Blueprint('institution', __name__)

def institution_required(f):
    """Decorator to ensure only institutions can access"""
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.user_type != 'institution':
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
        existing = Institution.query.filter(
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
        
        db.session.add(new_institution)
        db.session.commit()
        
        log_audit_action('institution_registered', 'institution', new_institution.id)
        
        flash('Registration submitted successfully! Your account is pending approval.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('institution/register.html')

@institution_bp.route('/dashboard')
@login_required
@institution_required
def dashboard():
    # Get institution's issued certificates
    certificates = Certificate.query.filter_by(issuer_id=current_user.id).order_by(Certificate.created_at.desc()).all()
    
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
        
        # Generate unique certificate code
        code = generate_certificate_code()
        while Certificate.query.filter_by(code=code).first():
            code = generate_certificate_code()
        
        # Find holder if email provided
        holder = None
        if holder_email:
            holder = User.query.filter_by(email=holder_email).first()
        
        # Create certificate
        certificate = Certificate(
            code=code,
            holder_name=holder_name,
            holder_email=holder_email,
            certificate_title=certificate_title,
            certificate_type=certificate_type,
            date_of_issue=date_of_issue,
            date_of_expiry=date_of_expiry,
            holder_id=holder.id if holder else None,
            issuer_id=current_user.id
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
        
        db.session.add(certificate)
        
        # Update institution's certificate count
        current_user.certificates_issued += 1
        
        db.session.commit()
        
        log_audit_action('certificate_issued', 'certificate', certificate.id, 
                        f'Code: {code}, Holder: {holder_name}')
        
        flash(f'Certificate issued successfully! Code: {code}', 'success')
        return redirect(url_for('institution.view_certificate', cert_id=certificate.id))
    
    return render_template('institution/issue.html')

@institution_bp.route('/certificates')
@login_required
@institution_required
def certificates():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    
    query = Certificate.query.filter_by(issuer_id=current_user.id)
    
    if search:
        query = query.filter(
            (Certificate.holder_name.contains(search)) |
            (Certificate.certificate_title.contains(search)) |
            (Certificate.code.contains(search))
        )
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    certificates = query.order_by(Certificate.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('institution/certificates.html', 
                         certificates=certificates, 
                         search=search, 
                         status_filter=status_filter)

@institution_bp.route('/certificate/<int:cert_id>')
@login_required
@institution_required
def view_certificate(cert_id):
    certificate = Certificate.query.filter_by(id=cert_id, issuer_id=current_user.id).first()
    
    if not certificate:
        flash('Certificate not found.', 'error')
        return redirect(url_for('institution.certificates'))
    
    # Generate QR code for verification
    verification_url = url_for('public.verify', code=certificate.code, _external=True)
    qr_code = generate_qr_code(verification_url)
    
    return render_template('institution/certificate_detail.html', 
                         certificate=certificate, 
                         qr_code=qr_code)

@institution_bp.route('/revoke/<int:cert_id>', methods=['POST'])
@login_required
@institution_required
def revoke_certificate(cert_id):
    certificate = Certificate.query.filter_by(id=cert_id, issuer_id=current_user.id).first()
    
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
    
    db.session.commit()
    
    log_audit_action('certificate_revoked', 'certificate', certificate.id, 
                    f'Code: {certificate.code}, Reason: {reason}')
    
    flash('Certificate has been revoked.', 'success')
    return redirect(url_for('institution.view_certificate', cert_id=cert_id))

@institution_bp.route('/users')
@login_required
@institution_required
def users():
    # Get users who have certificates from this institution
    user_ids = db.session.query(Certificate.holder_id).filter(
        Certificate.issuer_id == current_user.id,
        Certificate.holder_id.isnot(None)
    ).distinct().all()
    
    users = User.query.filter(User.id.in_([uid[0] for uid in user_ids])).all()
    
    return render_template('institution/users.html', users=users)
