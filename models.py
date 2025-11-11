from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading
from sqlalchemy import event
from sqlalchemy.orm import Session as BaseSession

db = SQLAlchemy()

# --- Fixed mixin with thread-safe change tracking ---
class SearchableMixin(object):
    """
    Thread-safe mixin for tracking model changes across SQLAlchemy commit events.
    
    Uses session.info dictionary (SQLAlchemy's recommended approach) instead of
    attaching attributes directly to the session object. This ensures thread-safe
    isolation when using scoped sessions in Flask-SQLAlchemy.
    """
    
    @classmethod
    def _get_changes_key(cls):
        """Generate a unique key for storing changes in session.info"""
        return f'_searchable_changes_{cls.__name__}'
    
    @classmethod
    def before_commit(cls, session):
        """
        Capture pending changes before commit.
        
        Uses session.info dictionary which is thread-safe and isolated per session.
        Each model class gets its own key to avoid conflicts when multiple models
        use the mixin.
        """
        changes_key = cls._get_changes_key()
        session.info[changes_key] = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }

    @classmethod
    def after_commit(cls, session):
        """
        Process captured changes after successful commit.
        
        Retrieves changes from session.info, processes them, then clears the key.
        This ensures each transaction's changes are processed independently,
        even when commits occur concurrently in different threads.
        """
        changes_key = cls._get_changes_key()
        changes = session.info.pop(changes_key, None)
        
        if changes is None:
            return
        
        # Process updates (adds and deletes would be handled similarly)
        for obj in changes['update']:
            add_to_index(cls.__tablename__, obj)
        
        # Process adds
        for obj in changes['add']:
            add_to_index(cls.__tablename__, obj)
        
        # Process deletes (if remove_from_index existed)
        for obj in changes['delete']:
            remove_from_index(cls.__tablename__, obj)

# Mock index operation for demonstration
INDEX = []
INDEX_LOCK = threading.Lock()  # Thread-safe index operations

def add_to_index(index_name, obj):
    """Add or update an object in the search index"""
    with INDEX_LOCK:
        # Remove existing entry if present (update scenario)
        INDEX[:] = [entry for entry in INDEX if not (entry[0] == index_name and entry[1] == obj.id)]
        INDEX.append((index_name, obj.id, obj.body))

def remove_from_index(index_name, obj):
    """Remove an object from the search index"""
    with INDEX_LOCK:
        INDEX[:] = [entry for entry in INDEX if not (entry[0] == index_name and entry[1] == obj.id)]

class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Register event listeners on the Session class for thread-safe operation
# This works with Flask-SQLAlchemy's scoped sessions
event.listen(BaseSession, 'before_commit', Post.before_commit)
event.listen(BaseSession, 'after_commit', Post.after_commit)

