"""
Test setup and configuration for Flask-SQLAlchemy application.
Creates an isolated test environment with SQLite database.
"""
import os
import tempfile
from flask import Flask
from models import db, Post

def create_test_app():
    """Create a Flask app configured for testing"""
    app = Flask(__name__)
    
    # Use temporary SQLite database for isolation
    db_fd, db_path = tempfile.mkstemp(suffix='.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['TESTING'] = True
    
    db.init_app(app)
    
    # Ensure event listeners are registered (they're registered in models.py)
    # Flask-SQLAlchemy's db.event.listen works with scoped sessions
    with app.app_context():
        db.create_all()
    
    # Store db_path for cleanup
    app.config['_test_db_path'] = db_path
    app.config['_test_db_fd'] = db_fd
    
    return app

def cleanup_test_app(app):
    """Clean up test database"""
    with app.app_context():
        db.session.remove()
        db.drop_all()
    
    if '_test_db_fd' in app.config:
        os.close(app.config['_test_db_fd'])
    if '_test_db_path' in app.config:
        try:
            os.unlink(app.config['_test_db_path'])
        except:
            pass

