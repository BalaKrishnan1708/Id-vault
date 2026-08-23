from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import login_user, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from models_mongo import User, Institution, Admin
from utils import send_email_alert, send_sms_alert, send_whatsapp_alert
from didgiid import get_windows_uuid
from datetime import datetime, timedelta

auth_bp = Blueprint('auth', __name__)

# ---------------------------
# ✅ Device ID Cleaner
# ---------------------------
def clean_device_id(device_id):
    if not device_id:
        return None
    return device_id.strip().upper().replace('-', '').replace(' ', '')

# ---------------------------
# ✅ LOGIN
# ---------------------------
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_mode = request.form.get('login_mode', 'standard')
        user_type = request.form.get('user_type', 'user')
        device_id = clean_device_id(request.form.get('device_id') or get_windows_uuid())
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        user = None

        try:
            actual_device_id = get_windows_uuid()

            if login_mode == 'device':
                if device_id != actual_device_id:
                    flash('Login denied: Device ID mismatch. Please use the correct device.', 'error')
                    return render_template('auth/login.html')

                if user_type == 'user':
                    user = User.objects(device_id=device_id).first()
                elif user_type == 'institution':
                    user = Institution.objects(device_id=device_id).first()
                elif user_type == 'admin':
                    user = Admin.objects(device_id=device_id).first()

                if user:
                    if getattr(user, 'is_suspended', False):
                        flash('Your account has been suspended. Please contact support.', 'error')
                        return render_template('auth/login.html')

                    if user_type == 'institution' and not getattr(user, 'is_approved', True):
                        flash('Your institution account is pending approval. Please wait for admin approval.', 'warning')
                        return render_template('auth/login.html')

                    login_user(user)
                    session['user_type'] = user_type

                    if user_type == 'admin':
                        user.last_login = datetime.utcnow()
                        user.save()

                    flash('Successfully logged in using your registered device ID.', 'success')
                    return redirect(url_for(f'{user_type}.dashboard'))

                flash('Login denied: Your device ID is not recognized for the selected domain.', 'error')
                return render_template('auth/login.html')

            # Email/password login fallback
            if user_type == 'user':
                user = User.objects(email=email).first()
            elif user_type == 'institution':
                user = Institution.objects(email=email).first()
            elif user_type == 'admin':
                user = Admin.objects(email=email).first()

            if not user or not check_password_hash(user.password_hash, password):
                flash('Login denied: Invalid credentials.', 'error')
                alert_message = f"\U0001F6A8 Security Alert: Failed login attempt on your IDVault account ({email})."
                if email:
                    send_email_alert(email, "Security Alert: Failed Login", alert_message)
                if getattr(user, 'phone', None):
                    send_sms_alert(user.phone, alert_message)
                    send_whatsapp_alert(user.phone, alert_message)
                return render_template('auth/login.html')

            if getattr(user, 'is_suspended', False):
                flash('Your account has been suspended.', 'error')
                return render_template('auth/login.html')

            if user_type == 'institution' and not getattr(user, 'is_approved', True):
                flash('Your institution account is pending approval.', 'warning')
                return render_template('auth/login.html')

            login_user(user)
            session['user_type'] = user_type

            if user_type == 'admin':
                user.last_login = datetime.utcnow()
                user.save()

            return redirect(url_for(f"{user_type}.dashboard"))

        except Exception as e:
            print(f"[ERROR] Login exception: {e}")
            flash("An error occurred during login. Please try again.", 'error')

    return render_template('auth/login.html')

# ---------------------------
# ✅ REGISTER
# ---------------------------
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        backup_email = request.form.get('backup_email')
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        device_id = clean_device_id(get_windows_uuid())

        if not all([email, backup_email, full_name, password, confirm_password]):
            flash('All fields are required.', 'error')
            return redirect(url_for('auth.register'))

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('auth.register'))

        if User.objects(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('auth.register'))

        try:
            date_of_birth = datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date()
            birth_place = request.form.get('birth_place')
            first_pet = request.form.get('first_pet')
            school_name = request.form.get('school_name')

            new_user = User(
                email=email,
                backup_email=backup_email,
                full_name=full_name,
                phone=phone,
                device_id=device_id,
                password_hash=generate_password_hash(password),
                date_of_birth=date_of_birth,
                birth_place=birth_place,
                first_pet=first_pet,
                school_name=school_name
            )
            new_user.save()

            welcome_msg = f"""Welcome to IDSecureVault, {full_name}!

Your account has been created.
- Email: {email}
- Backup Email: {backup_email}
- Device ID: {device_id}
"""
            send_email_alert(email, "Welcome to IDSecureVault", welcome_msg)
            if phone:
                msg = f"Welcome to IDSecureVault, {full_name}! Your account is ready."
                send_sms_alert(phone, msg)
                send_whatsapp_alert(phone, msg)

            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))

        except Exception as e:
            flash(f'Error during registration: {e}', 'error')

    return render_template('auth/register.html')

# ---------------------------
# ✅ GET DEVICE ID API
# ---------------------------
@auth_bp.route('/get_device_id', methods=['GET'])
def get_device_id():
    return jsonify({'device_id': get_windows_uuid()})

# ---------------------------
# ✅ FORGOT PASSWORD
# ---------------------------
@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        emails = [request.form.get(f'email{i}') for i in range(1, 6)]
        user_type = request.form.get('user_type', 'user')
        dob = request.form.get('date_of_birth')
        birth_place = request.form.get('birth_place')
        first_pet = request.form.get('first_pet')
        school_name = request.form.get('school_name')

        if not all(emails) or len(set(emails)) != 1:
            flash('All 5 emails must be filled and match.', 'error')
            return render_template('auth/forgot_password.html')

        email = emails[0]
        user = None
        if user_type == 'user':
            user = User.objects(email=email).first()
        elif user_type == 'institution':
            user = Institution.objects(email=email).first()
        elif user_type == 'admin':
            user = Admin.objects(email=email).first()

        if not user or not (
            str(user.date_of_birth) == dob and 
            user.birth_place == birth_place and 
            user.first_pet == first_pet and 
            user.school_name == school_name
        ):
            flash('Security answers mismatch or account not found.', 'error')
            return render_template('auth/forgot_password.html')

        reset_token = generate_password_hash(str(datetime.utcnow()))[:32]
        user.reset_token = reset_token
        user.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
        user.save()

        reset_link = url_for('auth.reset_password', token=reset_token, _external=True)
        email_body = f"""Hello,

A password reset was requested and verified.
Click below to reset your password (valid for 1 hour):

{reset_link}

If you did not request this, contact support immediately.

- IDVault Security Team
"""
        send_email_alert(email, "Verified Password Reset Request", email_body)
        flash('Reset instructions sent to your email.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html')

# ---------------------------
# ✅ RESET PASSWORD
# ---------------------------
@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not password or not confirm_password:
            flash('Please fill in both fields.', 'error')
            return render_template('auth/reset_password.html', token=token)

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('auth/reset_password.html', token=token)

        if len(password) < 6:
            flash('Password too short.', 'error')
            return render_template('auth/reset_password.html', token=token)

        user = None
        for Model in [User, Institution, Admin]:
            user = Model.objects(reset_token=token).first()
            if user:
                break

        if not user or user.reset_token_expiry < datetime.utcnow():
            flash('Invalid or expired reset link.', 'error')
            return redirect(url_for('auth.forgot_password'))

        user.password_hash = generate_password_hash(password)
        user.reset_token = None
        user.reset_token_expiry = None
        user.save()

        flash('Password reset successfully. Please log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html', token=token)

# ---------------------------
# ✅ LOGOUT
# ---------------------------
@auth_bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('public.index'))

# ---------------------------
# ✅ CHECK DEVICE CONNECTION
# ---------------------------
@auth_bp.route('/check_device_connection', methods=['POST'])
def check_device_connection():
    device_id = request.form.get('device_id')

    if not device_id:
        return jsonify({"status": "error", "message": "Device ID is required."}), 400

    user = User.objects(device_id=device_id).first()

    if user:
        return jsonify({"status": "success", "message": "Device ID is connected.", "user": user.full_name}), 200
    else:
        return jsonify({"status": "error", "message": "Device ID is not connected."}), 404
