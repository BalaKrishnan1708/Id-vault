from flask import Blueprint, render_template, request, flash, jsonify, Response, send_file, redirect, url_for
from models_mongo import Certificate, Institution, User
from utils import validate_certificate_code, log_audit_action, send_email_alert
from fpdf import FPDF
import re
import qrcode
from io import BytesIO
import os
import subprocess

public_bp = Blueprint('public', __name__)

# Route to display the current device ID
@public_bp.route('/device_id')
def show_device_id():
    try:
        output = subprocess.check_output('wmic csproduct get uuid', shell=True).decode()
        lines = output.strip().split('\n')
        uuid = lines[1].strip() if len(lines) > 1 else None
    except Exception as e:
        uuid = f"Error: {e}"
    return render_template('device_id.html', device_id=uuid)

# Route to send support message
@public_bp.route('/contact_support', methods=['POST'])
def contact_support():
    email = request.form.get('email')
    message = request.form.get('message')

    if not email or not message:
        flash('Please provide both email and message.', 'danger')
        return redirect(url_for('public.help'))

    subject = "Support Request from IDVault Help Page"
    full_message = f"Support request from: {email}\n\nMessage:\n{message}"

    if send_email_alert('svceinfosys@gmail.com', subject, full_message):
        flash('Your message has been sent successfully. We will get back to you soon.', 'success')
    else:
        flash('Failed to send your message. Please try again later.', 'danger')

    return redirect(url_for('public.help'))

# Route to update device ID after password verification
@public_bp.route('/update_device_id', methods=['GET', 'POST'])
def update_device_id():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        new_device_id = request.form.get('device_id')

        user = User.objects(username=username).first()
        if not user:
            flash('User not found.', 'error')
            return render_template('update_device_id.html')

        if not user.check_password(password):
            flash('Incorrect password.', 'error')
            return render_template('update_device_id.html')

        user.device_id = new_device_id
        user.save()
        flash('Device ID updated successfully. You can now log in from this device.', 'success')
        return redirect(url_for('public.index'))

    return render_template('update_device_id.html')

# Static Pages
@public_bp.route('/terms')
def terms():
    return render_template('terms.html')

@public_bp.route('/privacy')
def privacy():
    return render_template('privacy.html')

@public_bp.route('/')
def index():
    return render_template('index.html')

@public_bp.route('/about')
def about():
    return render_template('about.html')

@public_bp.route('/help')
def help():
    return render_template('help.html')

# FPDF subclass for certificate download
class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, 'Certificate Verification Result', 0, 1, 'C')

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

# Certificate verification route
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

        certificate = Certificate.objects(code=code).first()

        if not certificate:
            flash('Certificate not found. Please check the code and try again.', 'error')
            log_audit_action('certificate_verification_failed', 'certificate', 0, f'Code: {code}')
            return render_template('verify.html')

        log_audit_action('certificate_verified', 'certificate', str(certificate.id), f'Code: {code}')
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
            'blockchain_tx_hash': getattr(certificate, 'blockchain_tx_hash', None),
            'block_number': getattr(certificate, 'block_number', None),
            'revoked_reason': certificate.revoked_reason if certificate.status == 'Revoked' else None
        }

        if request.args.get('download') == 'true':
            pdf = PDF()
            pdf.add_page()
            pdf.set_font('Arial', '', 12)
            for key, value in certificate_data.items():
                label = key.replace('_', ' ').title().replace('Tx', 'TX')
                value = value if value else 'N/A'
                pdf.cell(0, 10, f"{label}: {value}", 0, 1)

            response = Response(pdf.output(dest='S').encode('latin1'), mimetype='application/pdf')
            response.headers['Content-Disposition'] = 'attachment; filename=verification_result.pdf'
            return response

        return render_template('verify.html', certificate=certificate_data)

    code = request.args.get('code')
    if code:
        return render_template('verify.html', prefilled_code=code)

    return render_template('verify.html')

# API endpoint for verification
@public_bp.route('/api/verify/<code>')
def api_verify(code):
    if not validate_certificate_code(code):
        return jsonify({'success': False, 'error': 'Invalid certificate code format'}), 400

    certificate = Certificate.objects(code=code).first()

    if not certificate:
        log_audit_action('api_verification_failed', 'certificate', 0, f'Code: {code}')
        return jsonify({'success': False, 'error': 'Certificate not found'}), 404

    log_audit_action('api_verification_success', 'certificate', str(certificate.id), f'Code: {code}')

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

# QR Code + PDF download
@public_bp.route('/download_qr_pdf/<code>')
def download_qr_pdf(code):
    certificate = Certificate.objects(code=code).first()
    if not certificate:
        return "Certificate not found", 404

    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(code)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img_byte_arr = BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(0, 10, 'Certificate QR Code', ln=True, align='C')
    pdf.ln(10)

    temp_img_path = f"temp_{code}.png"
    with open(temp_img_path, 'wb') as f:
        f.write(img_byte_arr.read())

    pdf.image(temp_img_path, x=60, y=30, w=90, h=90)
    pdf.ln(100)
    pdf.set_font('Arial', '', 12)
    pdf.cell(0, 10, f'Certificate Code: {code}', ln=True, align='C')

    os.remove(temp_img_path)

    pdf_bytes = BytesIO()
    pdf.output(pdf_bytes)
    pdf_bytes.seek(0)

    return send_file(pdf_bytes, as_attachment=True, download_name=f'{code}_qr.pdf', mimetype='application/pdf')
