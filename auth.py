from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from models import User, Institution, Admin
from app import db
import uuid
import re

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type', 'user')
        
        if not email or not password:
            flash('Email and password are required.', 'error')
            return render_template('auth/login.html')
        
        user = None
        
        if user_type == 'user':
            user = User.query.filter_by(email=email).first()
        elif user_type == 'institution':
            user = Institution.query.filter_by(email=email).first()
        elif user_type == 'admin':
            user = Admin.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password_hash, password):
            if hasattr(user, 'is_suspended') and user.is_suspended:
                flash('Your account has been suspended. Please contact support.', 'error')
                return render_template('auth/login.html')
            
            if hasattr(user, 'is_approved') and not user.is_approved:
                flash('Your institution account is pending approval.', 'warning')
                return render_template('auth/login.html')
            
            login_user(user)
            
            # Update last login for admin
            if user_type == 'admin':
                user.last_login = datetime.utcnow()
                db.session.commit()
            
            # Redirect based on user type
            if user_type == 'user':
                return redirect(url_for('user.dashboard'))
            elif user_type == 'institution':
                return redirect(url_for('institution.dashboard'))
            elif user_type == 'admin':
                return redirect(url_for('admin.dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        user_type = request.form.get('user_type', 'user')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Common validation
        if not email or not password:
            flash('Email and password are required.', 'error')
            return render_template('auth/register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('auth/register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('auth/register.html')
        
        # Check if email already exists
        existing_user = User.query.filter_by(email=email).first()
        existing_institution = Institution.query.filter_by(email=email).first()
        existing_admin = Admin.query.filter_by(email=email).first()
        
        if existing_user or existing_institution or existing_admin:
            flash('Email already registered.', 'error')
            return render_template('auth/register.html')
        
        if user_type == 'user':
            full_name = request.form.get('full_name')
            phone = request.form.get('phone')
            device_id = request.form.get('device_id') or str(uuid.uuid4())
            
            if not full_name:
                flash('Full name is required.', 'error')
                return render_template('auth/register.html')
            
            new_user = User(
                email=email,
                full_name=full_name,
                phone=phone,
                device_id=device_id,
                password_hash=generate_password_hash(password)
            )
            
            db.session.add(new_user)
            db.session.commit()
            
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
        
        elif user_type == 'institution':
            return redirect(url_for('institution.register'))
    
    return render_template('auth/register.html')

@auth_bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('public.index'))
