from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading

# Initialize SQLAlchemy for Flask app
db = SQLAlchemy()

# Mock index operation for demonstration
INDEX = []

def add_to_index(index_name, obj):
    INDEX.append((index_name, obj.id, obj.body))

def remove_from_index(index_name, obj):
    try:
        INDEX.remove((index_name, obj.id, obj.body))
    except ValueError:
        pass

# --- Fixed mixin: per-thread change tracking to avoid race conditions ---
class SearchableMixin(object):
    @classmethod
    def _get_thread_changes(cls, session, create=False):
        """
        Store changes per-thread inside the SQLAlchemy session.info mapping.
        This avoids attaching a single shared attribute to the Session object
        which could be overwritten by concurrent commits from other threads.
        """
        key = 'searchable_changes'
        tid = threading.get_ident()
        if key not in session.info:
            if not create:
                return None
            session.info[key] = {}
        changes_by_thread = session.info[key]
        if tid not in changes_by_thread:
            if not create:
                return None
            changes_by_thread[tid] = None
        return changes_by_thread

    @classmethod
    def before_commit(cls, session):
        """
        Collect the pending model changes for this transaction and store them
        under a thread-specific sub-key in session.info so concurrent
        transactions don't clobber each other's payload.
        """
        changes = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }
        changes_by_thread = cls._get_thread_changes(session, create=True)
        changes_by_thread[threading.get_ident()] = changes

    @classmethod
    def after_commit(cls, session):
        """
        After the transaction commits, apply the index changes that were
        recorded for this thread's transaction and then clear only that
        thread's entry. This avoids races when two threads commit around
        the same time and use the same Session object.
        """
        changes_by_thread = cls._get_thread_changes(session, create=False)
        if not changes_by_thread:
            return
        tid = threading.get_ident()
        tx_changes = changes_by_thread.pop(tid, None)
        if not tx_changes:
            return
        for obj in tx_changes['add'] + tx_changes['update']:
            add_to_index(cls.__tablename__, obj)
        for obj in tx_changes['delete']:
            remove_from_index(cls.__tablename__, obj)

class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Register event listeners on the Session class provided by Flask-SQLAlchemy
# Using the session factory ensures events are attached to the correct Session
# object in both simple and threaded environments.
db.event.listen(db.session, 'before_commit', Post.before_commit)
db.event.listen(db.session, 'after_commit', Post.after_commit)
