"""Application factory for isolated test environment."""

import os
import tempfile
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from models import db, Post

def create_app():
    """Create Flask app with SQLite test database."""
    # Use in-memory SQLite for isolation
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        db.create_all()
    
    return app
