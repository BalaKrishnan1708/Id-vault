import mongomock
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from mongoengine import connect

db = SQLAlchemy()
login_manager = LoginManager()

def init_mongoengine(app):
    mongo_uri = app.config.get('MONGODB_URI')
    if mongo_uri:
        try:
            connect(host=mongo_uri, serverSelectionTimeoutMS=3000)
        except Exception as e:
            print(f"MongoDB Atlas connection failed ({e}). Falling back to mongomock.")
            connect(db='collection1', mongo_client_class=mongomock.MongoClient)
    else:
        connect(db='collection1', mongo_client_class=mongomock.MongoClient)

