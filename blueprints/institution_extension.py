import io
from flask import Blueprint, send_file, url_for, jsonify, render_template
from flask_login import login_required, current_user
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from models_mongo import Certificate
from utils import send_email_alert, format_certificate_data_for_pdf, log_audit_action, send_sms_alert, send_whatsapp_alert

institution_extension_bp = Blueprint('institution_extension', __name__)

@institution_extension_bp.route('/certificate/<string:cert_id>/pdf')
@login_required
def generate_certificate_pdf(cert_id):
    print(f"DEBUG: generate_certificate_pdf called with cert_id={cert_id}, current_user={current_user}")
    certificate = Certificate.objects(id=cert_id, issuer=current_user.id).first()
    if not certificate:
        print("DEBUG: Certificate not found")
        return "Certificate not found", 404
    pdf_buffer = io.BytesIO()
    p = canvas.Canvas(pdf_buffer, pagesize=letter)
    width, height = letter

    # Simple PDF content - customize as needed
    p.setFont("Helvetica-Bold", 16)
    p.drawString(72, height - 72, f"Certificate: {certificate.certificate_title}")
    p.setFont("Helvetica", 12)
    p.drawString(72, height - 100, f"Code: {certificate.code}")
    p.drawString(72, height - 120, f"Holder: {certificate.holder_name}")
    p.drawString(72, height - 140, f"Issuer: {certificate.issuer.name}")
    p.drawString(72, height - 160, f"Issue Date: {certificate.date_of_issue.strftime('%B %d, %Y')}")
    expiry = certificate.date_of_expiry.strftime('%B %d, %Y') if certificate.date_of_expiry else "No expiry date"
    p.drawString(72, height - 180, f"Expiry Date: {expiry}")
    p.drawString(72, height - 200, f"Status: {certificate.get_status()}")

    p.showPage()
    p.save()
    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'Certificate_{certificate.code}.pdf'
    )

@institution_extension_bp.route('/certificate/<string:cert_id>/notify', methods=['POST'])
@login_required
def notify_certificate_holder(cert_id):
    print(f"DEBUG: notify_certificate_holder called with cert_id={cert_id}, current_user={current_user}")
    certificate = Certificate.objects(id=cert_id, issuer=current_user.id).first()
    if not certificate:
        print("DEBUG: Certificate not found")
        return jsonify({'success': False, 'message': 'Certificate not found.'}), 404
    if not certificate.holder_email:
        print("DEBUG: Holder email not available")
        return jsonify({'success': False, 'message': 'Holder email not available.'}), 400

    verification_url = url_for('public.verify', code=certificate.code, _external=True)
    subject = f'Your Certificate {certificate.certificate_title} is Available'
    message = f'Dear {certificate.holder_name},\n\nYour certificate "{certificate.certificate_title}" has been issued. You can verify it here: {verification_url}\n\nBest regards,\nIDVault Team'

    email_sent = send_email_alert(certificate.holder_email, subject, message)
    sms_sent = False
    whatsapp_sent = False
    if getattr(certificate, 'holder_phone', None):
        sms_sent = send_sms_alert(certificate.holder_phone, message)
        whatsapp_sent = send_whatsapp_alert(certificate.holder_phone, message)
    if email_sent or sms_sent or whatsapp_sent:
        log_audit_action('notify_holder', 'certificate', str(certificate.id), f'Notification sent to {certificate.holder_email}')
        return jsonify({'success': True, 'message': 'Notification sent successfully.'})
    else:
        print("DEBUG: Failed to send notification email or message")
        return jsonify({'success': False, 'message': 'Failed to send notification.'}), 500
