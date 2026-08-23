# IDSecureVault

## Setup
1. Install requirements: `pip install -r requirements.txt`
2. Set up MongoDB Atlas and update your connection string in `seed_data.py` and your Flask config.
3. Run `python seed_data.py` to seed test data.
4. Start the app: `python app.py`

## Troubleshooting
- If you see SSL handshake errors, update `certifi` and check your MongoDB Atlas IP whitelist.
- For UI issues, ensure your browser supports `backdrop-filter` and use the provided `static/style.css`.

## Features
- Secure registration and login
- Device ID authentication
- Password reset with multi-factor verification
- Modern UI with blur effects

## Folder Structure
- `auth.py` - Authentication routes
- `templates/auth/` - HTML templates
- `static/` - CSS and images
- `models_mongo.py` - Database models
- `seed_data.py` - Seed test data

## Contact
For help, contact your project admin.
