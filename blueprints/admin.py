from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models_mongo import User, Institution, Certificate, Admin, AuditLog, BlockchainLedger
from utils import log_audit_action
from datetime import datetime, timedelta
from functools import wraps
from mongoengine import Q

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator to ensure only admins can access"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Debug logging for user authentication and type
        print(f"admin_required: is_authenticated={current_user.is_authenticated}, user_type={getattr(current_user, 'user_type', None)}")
        if not current_user.is_authenticated or current_user.user_type != 'admin':
            flash('Access denied. Admins only.', 'error')
            return redirect(url_for('public.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    # Statistics
    total_users = User.objects.count()
    total_institutions = Institution.objects.count()
    total_certificates = Certificate.objects.count()
    pending_institutions = Institution.objects(is_approved=False).count()
    
    # Certificate status breakdown
    valid_certs = Certificate.objects(status='Valid').count()
    revoked_certs = Certificate.objects(status='Revoked').count()
    
    # Recent activity
    recent_certificates = Certificate.objects.order_by('-created_at').limit(10)
    recent_registrations = User.objects.order_by('-created_at').limit(5)
    recent_institutions = Institution.objects.order_by('-created_at').limit(5)
    
    # Analytics data for charts
    # Certificates issued per day (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    # MongoEngine aggregation for daily certificates count
    pipeline = [
        {"$match": {"created_at": {"$gte": thirty_days_ago}}},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
            "count": {"$sum": 1}
        }},
        {"$sort": {"_id": 1}}
    ]
    daily_certs = list(Certificate.objects.aggregate(*pipeline))
    
    # Institution distribution by status
    approved_institutions = Institution.objects(is_approved=True).count()
    pending_institutions_count = Institution.objects(is_approved=False).count()
    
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
        'daily_certificates': [{'date': d['_id'], 'count': d['count']} for d in daily_certs],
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

    query = Institution.objects

    if search:
        from mongoengine import Q
        query = query.filter(
            Q(name__icontains=search) |
            Q(email__icontains=search) |
            Q(domain__icontains=search)
        )

    if status_filter == 'approved':
        query = query.filter(is_approved=True)
    elif status_filter == 'pending':
        query = query.filter(is_approved=False)
    elif status_filter == 'verified':
        query = query.filter(is_verified=True)

    total = query.count()
    per_page = 20
    institutions = query.order_by('-created_at').skip((page - 1) * per_page).limit(per_page)

    pagination = PaginationWrapper(institutions, page, per_page, total)

    return render_template('admin/institutions.html',
                           institutions=pagination,
                           pagination=pagination,
                           search=search,
                           status_filter=status_filter)

@admin_bp.route('/institution/<string:inst_id>')
@login_required
@admin_required
def view_institution(inst_id):
    institution = Institution.objects(id=inst_id).first()
    if not institution:
        from flask import abort
        abort(404)
    
    # Get institution's certificates
    certificates = Certificate.objects(issuer=institution).order_by('-created_at').limit(20)
    
    # Statistics
    total_issued = Certificate.objects(issuer=institution).count()
    valid_certs = Certificate.objects(issuer=institution, status='Valid').count()
    revoked_certs = Certificate.objects(issuer=institution, status='Revoked').count()
    
    stats = {
        'total_issued': total_issued,
        'valid': valid_certs,
        'revoked': revoked_certs
    }
    
    return render_template('admin/institution_detail.html', 
                         institution=institution, 
                         certificates=certificates, 
                         stats=stats)

@admin_bp.route('/approve_institution/<string:inst_id>', methods=['POST'])
@login_required
@admin_required
def approve_institution(inst_id):
    institution = Institution.objects(id=inst_id).first()
    if not institution:
        from flask import abort
        abort(404)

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

    institution.save()
    return redirect(url_for('admin.view_institution', inst_id=inst_id))

@admin_bp.route('/set_institution_limit/<string:inst_id>', methods=['POST'])
@login_required
@admin_required
def set_institution_limit(inst_id):
    institution = Institution.objects(id=inst_id).first_or_404()
    
    try:
        new_limit = int(request.form.get('issuing_limit', 0))
        if new_limit < 0:
            flash('Issuing limit cannot be negative.', 'error')
        else:
            old_limit = institution.issuing_limit
            institution.issuing_limit = new_limit
            institution.save()
            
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

    query = User.objects

    if search:
        from mongoengine import Q
        query = query.filter(
            Q(full_name__icontains=search) |
            Q(email__icontains=search)
        )

    if status_filter == 'verified':
        query = query.filter(is_verified=True)
    elif status_filter == 'suspended':
        query = query.filter(is_suspended=True)
    elif status_filter == 'active':
        query = query.filter(is_suspended=False)

    total = query.count()
    per_page = 20
    users = query.order_by('-created_at').skip((page - 1) * per_page).limit(per_page)

    pagination = PaginationWrapper(users, page, per_page, total)

    return render_template('admin/users.html',
                           users=pagination,
                           pagination=pagination,
                           search=search,
                           status_filter=status_filter)

@admin_bp.route('/user/<string:user_id>')
@login_required
@admin_required
def view_user(user_id):
    user = User.objects(id=user_id).first()
    if not user:
        from flask import abort
        abort(404)
    
    # Get user's certificates
    certificates = Certificate.objects(holder=user).order_by('-created_at')
    
    return render_template('admin/user_detail.html', user=user, certificates=certificates)

@admin_bp.route('/suspend_user/<string:user_id>', methods=['POST'])
@login_required
@admin_required
def suspend_user(user_id):
    user = User.objects(id=user_id).first_or_404()
    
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
    
    user.save()
    return redirect(url_for('admin.view_user', user_id=user_id))

@admin_bp.route('/certificates')
@login_required
@admin_required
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
    issuer_filter = request.args.get('issuer', '')

    query = Certificate.objects

    if search:
        from mongoengine import Q
        query = query.filter(
            Q(holder_name__icontains=search) |
            Q(certificate_title__icontains=search) |
            Q(code__icontains=search)
        )

    if status_filter:
        query = query.filter(status=status_filter)

    if issuer_filter:
        query = query.filter(issuer=issuer_filter)

    total = query.count()
    per_page = 20
    certificates = query.order_by('-created_at').skip((page - 1) * per_page).limit(per_page)

    institutions = Institution.objects(is_approved=True)

    pagination = PaginationWrapper(certificates, page, per_page, total)

    return render_template('admin/certificates.html',
                           certificates=pagination,
                           institutions=institutions,
                           search=search,
                           status_filter=status_filter,
                           issuer_filter=issuer_filter)

@admin_bp.route('/revoke_certificate/<string:cert_id>', methods=['POST'])
@login_required
@admin_required
def revoke_certificate(cert_id):
    certificate = Certificate.objects(id=cert_id).first()
    if not certificate:
        from flask import abort
        abort(404)
    
    if certificate.status == 'Revoked':
        flash('Certificate is already revoked.', 'warning')
        return redirect(url_for('admin.certificates'))
    
    reason = request.form.get('reason', 'Revoked by admin')
    
    certificate.status = 'Revoked'
    certificate.revoked_at = datetime.utcnow()
    certificate.revoked_reason = reason
    
    certificate.save()
    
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
    
    query = AuditLog.objects
    
    if action_filter:
        query = query.filter(action__icontains=action_filter)
    
    if entity_filter:
        query = query.filter(entity_type=entity_filter)
    
    audit_logs = query.order_by('-timestamp').skip((page - 1) * 50).limit(50)
    
    return render_template('admin/audit.html', 
                         audit_logs=audit_logs, 
                         action_filter=action_filter,
                         entity_filter=entity_filter)

@admin_bp.route('/blockchain')
@login_required
@admin_required
def blockchain():
    page = request.args.get('page', 1, type=int)
    
    ledger_entries = BlockchainLedger.objects.order_by('-timestamp').skip((page - 1) * 20).limit(20)
    
    return render_template('admin/blockchain.html', ledger_entries=ledger_entries)