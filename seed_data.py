from models_mongo import User, Institution, Admin
from werkzeug.security import generate_password_hash
from datetime import datetime
from extensions import init_mongoengine
from flask import Flask, send_file
import logging
from utils import get_windows_uuid

logging.getLogger("pymongo").setLevel(logging.WARNING)

app = Flask(__name__)
app.config["MONGODB_URI"] = "mongodb+srv://svceinfosys:vEGJB7tNuBYYhFSE@cluster0.zllqqkq.mongodb.net/collection1"

init_mongoengine(app)

def create_seed_data():
    # Create default admin
    if not Admin.objects(username='admin').first():
        admin = Admin(
            username='admin',
            email='admin@idvault.com',
            password_hash=generate_password_hash('admin123'),
            full_name='Default Admin',
            is_super_admin=True,
            created_at=datetime.utcnow()
        )
        admin.save()
        print("Default admin created.")

    # Create sample institution
    if not Institution.objects(email='institution@example.com').first():
        institution = Institution(
            name='Sample Institution',
            email='institution@example.com',
            domain='sample.edu',
            password_hash=generate_password_hash('instpass'),
            contact_person='John Doe',
            is_verified=True,
            is_approved=True,
            created_at=datetime.utcnow()
        )
        institution.save()
        print("Sample institution created.")

    # Create sample user
    if not User.objects(email='user@example.com').first():
        user = User(
            email='user@example.com',
            full_name='Sample User',
            password_hash=generate_password_hash('userpass'),
            device_id=get_windows_uuid(),  # Automatically fetch device ID
            backup_email='user_backup@example.com',
            date_of_birth=datetime(2000, 1, 1).date(),
            birth_place='City',
            first_pet='Fluffy',
            school_name='High School',
            is_verified=True,
            created_at=datetime.utcnow()
        )
        user.save()
        print("Sample user created with device ID.")



if __name__ == '__main__':
    create_seed_data()



