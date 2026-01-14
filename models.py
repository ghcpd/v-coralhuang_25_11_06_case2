from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading
import uuid

db = SQLAlchemy()

# --- Thread-safe SearchableMixin with isolated per-transaction state ---
class SearchableMixin(object):
    """
    Thread-safe mixin for tracking model changes during SQLAlchemy transactions.
    
    Uses session.info (per-transaction ephemeral dictionary) instead of shared
    mutable session._changes to avoid race conditions under concurrent commits.
    """
    
    @classmethod
    def before_commit(cls, session):
        """
        Capture session changes before commit.
        
        Each transaction gets a unique changes dict stored in session.info,
        which is isolated and not shared across concurrent commits.
        """
        # Use session.info as transaction-scoped storage (not shared across threads)
        # Each call to before_commit gets a unique transaction context
        changes_id = f'_changes_{uuid.uuid4().hex}'
        
        session.info[changes_id] = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }
        
        # Store the key for retrieval in after_commit
        session.info['_current_changes_id'] = changes_id

    @classmethod
    def after_commit(cls, session):
        """
        Process captured changes after successful commit.
        
        Retrieves the transaction-specific changes dict to prevent
        interference from concurrent commits.
        """
        changes_id = session.info.get('_current_changes_id')
        if not changes_id or changes_id not in session.info:
            return
        
        changes = session.info.pop(changes_id)
        session.info.pop('_current_changes_id', None)
        
        if changes is None:
            return
        
        # Process all change types for indexing
        for obj in changes['add']:
            add_to_index(cls.__tablename__, obj, 'add')
        for obj in changes['update']:
            add_to_index(cls.__tablename__, obj, 'update')
        for obj in changes['delete']:
            add_to_index(cls.__tablename__, obj, 'delete')


# Mock index operation for demonstration
INDEX = []
INDEX_LOCK = threading.Lock()  # Protect shared INDEX during concurrent updates


def add_to_index(index_name, obj, operation='add'):
    """
    Thread-safe mock index operation.
    
    Records changes to INDEX with thread-safety.
    """
    with INDEX_LOCK:
        INDEX.append({
            'index': index_name,
            'id': obj.id,
            'body': obj.body,
            'operation': operation,
            'thread': threading.current_thread().name
        })


def remove_from_index(index_name, obj):
    """Remove object from mock index."""
    with INDEX_LOCK:
        INDEX[:] = [
            entry for entry in INDEX 
            if not (entry['index'] == index_name and entry['id'] == obj.id)
        ]


class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# Register event listeners
db.event.listen(db.session, 'before_commit', Post.before_commit)
db.event.listen(db.session, 'after_commit', Post.after_commit)
