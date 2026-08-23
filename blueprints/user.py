from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models_mongo import Certificate, User
from utils import log_audit_action, validate_certificate_code

user_bp = Blueprint('user', __name__)

def user_required(f):
    """Decorator to ensure only users can access"""
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.user_type != 'user':
            flash('Access denied. Users only.', 'error')
            return redirect(url_for('public.index'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@user_bp.route('/dashboard')
@login_required
@user_required
def dashboard():
    # Get user's certificates as list to avoid QuerySet serialization issues
    certificates = list(Certificate.objects.filter(holder=current_user.id).order_by('-date_of_issue'))
    
    # Statistics
    total_certs = len(certificates)
    valid_certs = len([c for c in certificates if c.get_status() == 'Valid'])
    expired_certs = len([c for c in certificates if c.get_status() == 'Expired'])
    revoked_certs = len([c for c in certificates if c.get_status() == 'Revoked'])
    
    stats = {
        'total': total_certs,
        'valid': valid_certs,
        'expired': expired_certs,
        'revoked': revoked_certs
    }
    
    return render_template('user/dashboard.html', certificates=certificates, stats=stats)

@user_bp.route('/wallet')
@login_required
@user_required
def wallet():
    return render_template('user/wallet.html', user=current_user)

@user_bp.route('/scanner')
@login_required
@user_required
def scanner():
    return render_template('user/scanner.html')

@user_bp.route('/verify-code', methods=['POST'])
@login_required
@user_required
def verify_code():
    code = request.form.get('code', '').strip().upper()
    
    if not code:
        flash('Please enter a certificate code.', 'error')
        return redirect(url_for('user.scanner'))
    
    if not validate_certificate_code(code):
        flash('Invalid certificate code format.', 'error')
        return redirect(url_for('user.scanner'))
    
    certificate = Certificate.objects.filter(code=code).first()
    
    if certificate is None:
        flash('Certificate not found.', 'error')
        log_audit_action('user_verification_failed', 'certificate', 0, f'Code: {code}')
        return redirect(url_for('user.scanner'))
    
    log_audit_action('user_verification_success', 'certificate', certificate.id, f'Code: {code}')
    
    flash('Certificate verified successfully!', 'success')
    return render_template('user/scanner.html', verified_certificate=certificate)

@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@user_required
def profile():
    if request.method == 'POST':
        current_user.full_name = request.form.get('full_name', current_user.full_name)
        current_user.phone = request.form.get('phone', current_user.phone)
        current_user.national_id = request.form.get('national_id', current_user.national_id)
        
        # Parse date of birth
        dob_str = request.form.get('date_of_birth')
        if dob_str:
            try:
                from datetime import datetime
                current_user.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid date format.', 'error')
                return render_template('user/profile.html')
        
        current_user.save()
        log_audit_action('profile_updated', 'user', current_user.id)
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/profile.html')

@user_bp.route('/certificate/<string:cert_id>')
@login_required
@user_required
def view_certificate(cert_id):
    certificate = Certificate.objects.filter(id=cert_id, holder=current_user).first()
    
    if not certificate:
        flash('Certificate not found.', 'error')
        return redirect(url_for('user.dashboard'))
    
    return render_template('user/certificate_detail.html', certificate=certificate)
