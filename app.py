import os
import logging
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)
login_manager = LoginManager()

# create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///idvault.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# initialize extensions
db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'

# Import models and user loader
from models import User, Institution, Certificate, Admin, AuditLog

@login_manager.user_loader
def load_user(user_id):
    # Check all user types
    user = User.query.get(int(user_id))
    if user:
        return user
    
    institution = Institution.query.get(int(user_id))
    if institution:
        return institution
        
    admin = Admin.query.get(int(user_id))
    if admin:
        return admin
    
    return None

# Register blueprints
from blueprints.public import public_bp
from blueprints.user import user_bp
from blueprints.institution import institution_bp
from blueprints.admin import admin_bp
from auth import auth_bp

app.register_blueprint(public_bp)
app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(user_bp, url_prefix='/user')
app.register_blueprint(institution_bp, url_prefix='/institution')
app.register_blueprint(admin_bp, url_prefix='/admin')

with app.app_context():
    db.create_all()
    
    # Create default admin if none exists
    if not Admin.query.first():
        from werkzeug.security import generate_password_hash
        default_admin = Admin(
            username='admin',
            email='admin@idvault.com',
            password_hash=generate_password_hash('admin123')
        )
        db.session.add(default_admin)
        db.session.commit()
        logging.info("Default admin created: admin@idvault.com / admin123")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
