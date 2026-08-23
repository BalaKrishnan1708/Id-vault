import sys
import os
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app, db
from models import User, Institution, Admin
from werkzeug.security import generate_password_hash

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            # Create test users with unique usernames/emails to avoid conflicts
            admin = Admin(username='admin1', email='admin1@test.com', password_hash=generate_password_hash('admin123'))
            user = User(email='user1@test.com', full_name='Test User', password_hash=generate_password_hash('user123'))
            institution = Institution(name='Test Institution', email='inst1@test.com', domain='test.com', password_hash=generate_password_hash('inst123'), contact_person='Contact')
            db.session.add_all([admin, user, institution])
            db.session.commit()
        yield client
        with app.app_context():
            db.drop_all()

def test_homepage(client):
    rv = client.get('/')
    assert rv.status_code == 200
    assert b'IDSecureVault' in rv.data or b'index' in rv.data

def test_login_logout(client):
    # Test login page loads
    rv = client.get('/auth/login')
    assert rv.status_code == 200

    # Test login with valid user
    rv = client.post('/auth/login', data=dict(email='user@test.com', password='user123', user_type='user'), follow_redirects=True)
    assert b'Dashboard' in rv.data or b'dashboard' in rv.data.lower()

    # Test logout
    rv = client.get('/auth/logout', follow_redirects=True)
    assert b'logged out' in rv.data.lower()

def test_invalid_login_alert(client):
    # Test invalid login triggers alert (flash message)
    rv = client.post('/auth/login', data=dict(email='user@test.com', password='wrongpass', user_type='user'), follow_redirects=True)
    assert b'Invalid email or password' in rv.data

import datetime
from unittest.mock import patch

def test_certificate_verification_api(client):
    # Add a certificate for testing
    with app.app_context():
        from models import Certificate
        cert = Certificate(
            code='ABCD-1234-EFGH-5678',
            holder_name='Test User',
            certificate_title='Test Cert',
            certificate_type='Type A',
            date_of_issue=datetime.date(2023, 1, 1),
            issuer_id=1
        )
        db.session.add(cert)
        db.session.commit()

    rv = client.get('/api/verify/ABCD-1234-EFGH-5678')
    assert rv.status_code == 200
    json_data = rv.get_json()
    assert json_data['success'] is True
    assert json_data['data']['code'] == 'ABCD-1234-EFGH-5678'

@patch('utils.send_email_alert')
@patch('utils.send_sms_alert')
@patch('utils.send_whatsapp_alert')
def test_login_logout(mock_whatsapp, mock_sms, mock_email, client):
    # Mock alert sending to avoid SMTP errors
    mock_email.return_value = True
    mock_sms.return_value = True
    mock_whatsapp.return_value = True

    # Test login page loads
    rv = client.get('/auth/login')
    assert rv.status_code == 200

    # Test login with valid user
    rv = client.post('/auth/login', data=dict(email='user1@test.com', password='user123', user_type='user'), follow_redirects=True)
    assert b'Dashboard' in rv.data or b'dashboard' in rv.data.lower()

    # Test logout
    rv = client.get('/auth/logout', follow_redirects=True)
    assert b'logged out' in rv.data.lower()

def test_user_dashboard_access(client):
    # Login as user and access dashboard
    client.post('/auth/login', data=dict(email='user@test.com', password='user123', user_type='user'), follow_redirects=True)
    rv = client.get('/user/dashboard')
    assert rv.status_code == 200
    assert b'Certificates' in rv.data or b'certificates' in rv.data.lower()

def test_admin_dashboard_access(client):
    # Login as admin and access dashboard
    client.post('/auth/login', data=dict(email='admin@test.com', password='admin123', user_type='admin'), follow_redirects=True)
    rv = client.get('/admin/dashboard')
    assert rv.status_code == 200
    assert b'Users' in rv.data or b'users' in rv.data.lower()

def test_institution_dashboard_access(client):
    # Login as institution and access dashboard
    client.post('/auth/login', data=dict(email='inst@test.com', password='inst123', user_type='institution'), follow_redirects=True)
    rv = client.get('/institution/dashboard')
    assert rv.status_code == 200
    assert b'Certificates' in rv.data or b'certificates' in rv.data.lower()
