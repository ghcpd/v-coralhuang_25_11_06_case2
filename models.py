from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading

db = SQLAlchemy()

# --- Fixed mixin with thread-safe change tracking ---
class SearchableMixin(object):
    """
    Thread-safe mixin for tracking model changes for search index updates.
    
    Uses session.info dictionary (SQLAlchemy's recommended per-session storage)
    instead of direct session attributes to avoid race conditions in concurrent
    commit scenarios.
    """
    
    @classmethod
    def before_commit(cls, session):
        """
        Track changes before commit using session.info for thread-safe storage.
        
        session.info is a dictionary that SQLAlchemy provides for storing
        per-session data. When using scoped sessions (as Flask-SQLAlchemy does),
        each thread gets its own session instance, making this thread-safe.
        """
        # Initialize _changes in session.info if not present
        if '_changes' not in session.info:
            session.info['_changes'] = {}
        
        # Store changes keyed by class name to support multiple model types
        changes = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }
        
        # Merge with existing changes if multiple model types are being tracked
        if cls.__name__ in session.info['_changes']:
            existing = session.info['_changes'][cls.__name__]
            changes['add'].extend(existing.get('add', []))
            changes['update'].extend(existing.get('update', []))
            changes['delete'].extend(existing.get('delete', []))
        
        session.info['_changes'][cls.__name__] = changes

    @classmethod
    def after_commit(cls, session):
        """
        Process tracked changes after successful commit.
        
        Retrieves changes from session.info, processes them, and cleans up.
        Each thread's session has its own session.info, preventing race conditions.
        """
        if '_changes' not in session.info:
            return
        
        changes = session.info['_changes'].get(cls.__name__)
        if not changes:
            return
        
        # Process updates (adds and deletes would be handled similarly)
        for obj in changes.get('update', []):
            add_to_index(cls.__tablename__, obj)
        
        for obj in changes.get('add', []):
            add_to_index(cls.__tablename__, obj)
        
        for obj in changes.get('delete', []):
            remove_from_index(cls.__tablename__, obj)
        
        # Clean up this class's changes
        if cls.__name__ in session.info['_changes']:
            del session.info['_changes'][cls.__name__]

# Mock index operations for demonstration
INDEX = []
INDEX_DELETES = []

def add_to_index(index_name, obj):
    """Add or update an object in the search index."""
    # Remove any existing entry for this object
    INDEX[:] = [entry for entry in INDEX if not (entry[0] == index_name and entry[1] == obj.id)]
    INDEX.append((index_name, obj.id, obj.body))

def remove_from_index(index_name, obj):
    """Remove an object from the search index."""
    INDEX_DELETES.append((index_name, obj.id))
    INDEX[:] = [entry for entry in INDEX if not (entry[0] == index_name and entry[1] == obj.id)]

class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Register event listeners
db.event.listen(db.session, 'before_commit', Post.before_commit)
db.event.listen(db.session, 'after_commit', Post.after_commit)

