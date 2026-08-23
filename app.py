import os
import logging
import base64  # ✅ Added here
from flask import Flask, send_from_directory
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix
from extensions import init_mongoengine

# Configure logging
logging.basicConfig(level=logging.INFO)

# Suppress pymongo debug logs
logging.getLogger("pymongo").setLevel(logging.WARNING)

login_manager = LoginManager()

# create the app
app = Flask(__name__)
import base64

# Custom Jinja2 filter to base64 encode strings
@app.template_filter('b64encode')
def b64encode_filter(s):
    if isinstance(s, str):
        s = s.encode('utf-8')
    return base64.b64encode(s).decode('utf-8')


app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# configure MongoDB URI for MongoEngine with specific database and collection
app.config["MONGODB_URI"] = os.environ.get("MONGODB_URI", "mongodb+srv://svceinfosys:vEGJB7tNuBYYhFSE@cluster0.zllqqkq.mongodb.net/collection1")

# initialize extensions
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'

# initialize MongoEngine
init_mongoengine(app)
try:
    from seed_data import create_seed_data
    create_seed_data()
except Exception as e:
    print(f"Seed data warning: {e}")


# Optional: Base64 helper
def encode_base64(data: str) -> str:
    return base64.b64encode(data.encode("utf-8")).decode("utf-8")

# Import models and user loader
from models_mongo import User, Institution, Certificate, Admin, AuditLog

@login_manager.user_loader
def load_user(user_id):
    # Check all user types
    user = User.objects(id=user_id).first()
    if user:
        return user
    
    institution = Institution.objects(id=user_id).first()
    if institution:
        return institution
        
    admin = Admin.objects(id=user_id).first()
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
# Image download route
@app.route('/download/image/<filename>')
def download_image(filename):
    # Serve image from the static directory
    static_dir = os.path.join(app.root_path, 'static')
    return send_from_directory(static_dir, filename, as_attachment=True)
app.register_blueprint(user_bp, url_prefix='/user')
app.register_blueprint(institution_bp, url_prefix='/institution')
app.register_blueprint(admin_bp, url_prefix='/admin')

#if __name__ == '__main__':
#    import threading
#    import uvicorn
#    from main import app as fastapi_app
#
#    def run_fastapi():
#        uvicorn.run(fastapi_app, host="0.0.0.0", port=8000)
#
#    fastapi_thread = threading.Thread(target=run_fastapi, daemon=True)
#    fastapi_thread.start()
#    app.run(host='0.0.0.0', port=5000, debug=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
