from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import User, Institution, Certificate, Admin, AuditLog, BlockchainLedger
from app import db
from utils import log_audit_action
from datetime import datetime, timedelta
from sqlalchemy import func

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator to ensure only admins can access"""
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.user_type != 'admin':
            flash('Access denied. Admins only.', 'error')
            return redirect(url_for('public.index'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    # Statistics
    total_users = User.query.count()
    total_institutions = Institution.query.count()
    total_certificates = Certificate.query.count()
    pending_institutions = Institution.query.filter_by(is_approved=False).count()
    
    # Certificate status breakdown
    valid_certs = Certificate.query.filter_by(status='Valid').count()
    revoked_certs = Certificate.query.filter_by(status='Revoked').count()
    
    # Recent activity
    recent_certificates = Certificate.query.order_by(Certificate.created_at.desc()).limit(10).all()
    recent_registrations = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_institutions = Institution.query.order_by(Institution.created_at.desc()).limit(5).all()
    
    # Analytics data for charts
    # Certificates issued per day (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    daily_certs = db.session.query(
        func.date(Certificate.created_at).label('date'),
        func.count(Certificate.id).label('count')
    ).filter(
        Certificate.created_at >= thirty_days_ago
    ).group_by(func.date(Certificate.created_at)).all()
    
    # Institution distribution by status
    approved_institutions = Institution.query.filter_by(is_approved=True).count()
    pending_institutions_count = Institution.query.filter_by(is_approved=False).count()
    
    stats = {
        'total_users': total_users,
        'total_institutions': total_institutions,
        'total_certificates': total_certificates,
        'pending_institutions': pending_institutions,
        'valid_certificates': valid_certs,
        'revoked_certificates': revoked_certs,
        'approved_institutions': approved_institutions,
        'pending_institutions_count': pending_institutions_count
    }
    
    chart_data = {
        'daily_certificates': [{'date': str(d.date), 'count': d.count} for d in daily_certs],
        'institution_status': {
            'approved': approved_institutions,
            'pending': pending_institutions_count
        }
    }
    
    return render_template('admin/dashboard.html', 
                         stats=stats, 
                         chart_data=chart_data,
                         recent_certificates=recent_certificates,
                         recent_registrations=recent_registrations,
                         recent_institutions=recent_institutions)

@admin_bp.route('/institutions')
@login_required
@admin_required
def institutions():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    
    query = Institution.query
    
    if search:
        query = query.filter(
            (Institution.name.contains(search)) |
            (Institution.email.contains(search)) |
            (Institution.domain.contains(search))
        )
    
    if status_filter == 'approved':
        query = query.filter_by(is_approved=True)
    elif status_filter == 'pending':
        query = query.filter_by(is_approved=False)
    elif status_filter == 'verified':
        query = query.filter_by(is_verified=True)
    
    institutions = query.order_by(Institution.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/institutions.html', 
                         institutions=institutions, 
                         search=search, 
                         status_filter=status_filter)

@admin_bp.route('/institution/<int:inst_id>')
@login_required
@admin_required
def view_institution(inst_id):
    institution = Institution.query.get_or_404(inst_id)
    
    # Get institution's certificates
    certificates = Certificate.query.filter_by(issuer_id=inst_id).order_by(Certificate.created_at.desc()).limit(20).all()
    
    # Statistics
    total_issued = Certificate.query.filter_by(issuer_id=inst_id).count()
    valid_certs = Certificate.query.filter_by(issuer_id=inst_id, status='Valid').count()
    revoked_certs = Certificate.query.filter_by(issuer_id=inst_id, status='Revoked').count()
    
    stats = {
        'total_issued': total_issued,
        'valid': valid_certs,
        'revoked': revoked_certs
    }
    
    return render_template('admin/institution_detail.html', 
                         institution=institution, 
                         certificates=certificates, 
                         stats=stats)

@admin_bp.route('/approve_institution/<int:inst_id>', methods=['POST'])
@login_required
@admin_required
def approve_institution(inst_id):
    institution = Institution.query.get_or_404(inst_id)
    
    action = request.form.get('action')
    
    if action == 'approve':
        institution.is_approved = True
        institution.is_verified = True
        flash(f'Institution {institution.name} has been approved.', 'success')
        log_audit_action('institution_approved', 'institution', inst_id)
    elif action == 'reject':
        # In a real app, you might want to soft delete or mark as rejected
        flash(f'Institution {institution.name} has been rejected.', 'info')
        log_audit_action('institution_rejected', 'institution', inst_id)
    
    db.session.commit()
    return redirect(url_for('admin.view_institution', inst_id=inst_id))

@admin_bp.route('/set_institution_limit/<int:inst_id>', methods=['POST'])
@login_required
@admin_required
def set_institution_limit(inst_id):
    institution = Institution.query.get_or_404(inst_id)
    
    try:
        new_limit = int(request.form.get('issuing_limit', 0))
        if new_limit < 0:
            flash('Issuing limit cannot be negative.', 'error')
        else:
            old_limit = institution.issuing_limit
            institution.issuing_limit = new_limit
            db.session.commit()
            
            log_audit_action('institution_limit_updated', 'institution', inst_id, 
                           f'From {old_limit} to {new_limit}')
            flash(f'Issuing limit updated to {new_limit}.', 'success')
    except ValueError:
        flash('Invalid limit value.', 'error')
    
    return redirect(url_for('admin.view_institution', inst_id=inst_id))

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    
    query = User.query
    
    if search:
        query = query.filter(
            (User.full_name.contains(search)) |
            (User.email.contains(search))
        )
    
    if status_filter == 'verified':
        query = query.filter_by(is_verified=True)
    elif status_filter == 'suspended':
        query = query.filter_by(is_suspended=True)
    elif status_filter == 'active':
        query = query.filter_by(is_suspended=False)
    
    users = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/users.html', 
                         users=users, 
                         search=search, 
                         status_filter=status_filter)

@admin_bp.route('/user/<int:user_id>')
@login_required
@admin_required
def view_user(user_id):
    user = User.query.get_or_404(user_id)
    
    # Get user's certificates
    certificates = Certificate.query.filter_by(holder_id=user_id).order_by(Certificate.created_at.desc()).all()
    
    return render_template('admin/user_detail.html', user=user, certificates=certificates)

@admin_bp.route('/suspend_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def suspend_user(user_id):
    user = User.query.get_or_404(user_id)
    
    action = request.form.get('action')
    reason = request.form.get('reason', 'No reason provided')
    
    if action == 'suspend':
        user.is_suspended = True
        flash(f'User {user.full_name} has been suspended.', 'success')
        log_audit_action('user_suspended', 'user', user_id, f'Reason: {reason}')
    elif action == 'unsuspend':
        user.is_suspended = False
        flash(f'User {user.full_name} has been unsuspended.', 'success')
        log_audit_action('user_unsuspended', 'user', user_id)
    
    db.session.commit()
    return redirect(url_for('admin.view_user', user_id=user_id))

@admin_bp.route('/certificates')
@login_required
@admin_required
def certificates():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    issuer_filter = request.args.get('issuer', '')
    
    query = Certificate.query
    
    if search:
        query = query.filter(
            (Certificate.holder_name.contains(search)) |
            (Certificate.certificate_title.contains(search)) |
            (Certificate.code.contains(search))
        )
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    if issuer_filter:
        query = query.filter_by(issuer_id=issuer_filter)
    
    certificates = query.order_by(Certificate.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    # Get institutions for filter dropdown
    institutions = Institution.query.filter_by(is_approved=True).all()
    
    return render_template('admin/certificates.html', 
                         certificates=certificates, 
                         institutions=institutions,
                         search=search, 
                         status_filter=status_filter,
                         issuer_filter=issuer_filter)

@admin_bp.route('/revoke_certificate/<int:cert_id>', methods=['POST'])
@login_required
@admin_required
def revoke_certificate(cert_id):
    certificate = Certificate.query.get_or_404(cert_id)
    
    if certificate.status == 'Revoked':
        flash('Certificate is already revoked.', 'warning')
        return redirect(url_for('admin.certificates'))
    
    reason = request.form.get('reason', 'Revoked by admin')
    
    certificate.status = 'Revoked'
    certificate.revoked_at = datetime.utcnow()
    certificate.revoked_reason = reason
    
    db.session.commit()
    
    log_audit_action('admin_certificate_revoked', 'certificate', cert_id, 
                    f'Code: {certificate.code}, Reason: {reason}')
    
    flash('Certificate has been revoked.', 'success')
    return redirect(url_for('admin.certificates'))

@admin_bp.route('/audit')
@login_required
@admin_required
def audit():
    page = request.args.get('page', 1, type=int)
    action_filter = request.args.get('action', '')
    entity_filter = request.args.get('entity', '')
    
    query = AuditLog.query
    
    if action_filter:
        query = query.filter(AuditLog.action.contains(action_filter))
    
    if entity_filter:
        query = query.filter_by(entity_type=entity_filter)
    
    audit_logs = query.order_by(AuditLog.timestamp.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    
    return render_template('admin/audit.html', 
                         audit_logs=audit_logs, 
                         action_filter=action_filter,
                         entity_filter=entity_filter)

@admin_bp.route('/blockchain')
@login_required
@admin_required
def blockchain():
    page = request.args.get('page', 1, type=int)
    
    ledger_entries = BlockchainLedger.query.order_by(BlockchainLedger.timestamp.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/blockchain.html', ledger_entries=ledger_entries)
