from flask import Blueprint, render_template, request, flash, jsonify
from models import Certificate, Institution
from utils import validate_certificate_code, log_audit_action
import re

public_bp = Blueprint('public', __name__)

@public_bp.route('/')
def index():
    return render_template('index.html')

@public_bp.route('/verify', methods=['GET', 'POST'])
def verify():
    if request.method == 'POST':
        code = request.form.get('code', '').strip().upper()
        
        if not code:
            flash('Please enter a certificate code.', 'error')
            return render_template('verify.html')
        
        if not validate_certificate_code(code):
            flash('Invalid certificate code format. Please use XXXX-XXXX-XXXX-XXXX format.', 'error')
            return render_template('verify.html')
        
        certificate = Certificate.query.filter_by(code=code).first()
        
        if not certificate:
            flash('Certificate not found. Please check the code and try again.', 'error')
            log_audit_action('certificate_verification_failed', 'certificate', 0, f'Code: {code}')
            return render_template('verify.html')
        
        # Log successful verification
        log_audit_action('certificate_verified', 'certificate', certificate.id, f'Code: {code}')
        
        # Get current status
        current_status = certificate.get_status()
        
        certificate_data = {
            'code': certificate.code,
            'holder_name': certificate.holder_name,
            'certificate_title': certificate.certificate_title,
            'certificate_type': certificate.certificate_type,
            'issuer_name': certificate.issuer.name,
            'date_of_issue': certificate.date_of_issue.strftime('%B %d, %Y'),
            'date_of_expiry': certificate.date_of_expiry.strftime('%B %d, %Y') if certificate.date_of_expiry else 'No expiry',
            'status': current_status,
            'blockchain_hash': certificate.blockchain_hash,
            'revoked_reason': certificate.revoked_reason if certificate.status == 'Revoked' else None
        }
        
        return render_template('verify.html', certificate=certificate_data)
    
    # Handle GET request with code parameter
    code = request.args.get('code')
    if code:
        return render_template('verify.html', prefilled_code=code)
    
    return render_template('verify.html')

@public_bp.route('/help')
def help():
    return render_template('help.html')

@public_bp.route('/api/verify/<code>')
def api_verify(code):
    """API endpoint for certificate verification"""
    if not validate_certificate_code(code):
        return jsonify({
            'success': False,
            'error': 'Invalid certificate code format'
        }), 400
    
    certificate = Certificate.query.filter_by(code=code).first()
    
    if not certificate:
        log_audit_action('api_verification_failed', 'certificate', 0, f'Code: {code}')
        return jsonify({
            'success': False,
            'error': 'Certificate not found'
        }), 404
    
    log_audit_action('api_verification_success', 'certificate', certificate.id, f'Code: {code}')
    
    return jsonify({
        'success': True,
        'data': {
            'code': certificate.code,
            'holder_name': certificate.holder_name,
            'certificate_title': certificate.certificate_title,
            'certificate_type': certificate.certificate_type,
            'issuer_name': certificate.issuer.name,
            'date_of_issue': certificate.date_of_issue.isoformat(),
            'date_of_expiry': certificate.date_of_expiry.isoformat() if certificate.date_of_expiry else None,
            'status': certificate.get_status(),
            'blockchain_verified': bool(certificate.blockchain_hash)
        }
    })
