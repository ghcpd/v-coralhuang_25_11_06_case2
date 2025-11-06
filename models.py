from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading
import uuid

# Flask-SQLAlchemy db object
db = SQLAlchemy()

# Thread-safe global mapping of pending change sets keyed by transaction UUID
_searchable_lock = threading.Lock()
_searchable_pending = {}

# --- Revised SearchableMixin (thread-safe) ---
class SearchableMixin(object):
    @classmethod
    def before_commit(cls, session):
        """
        Collect changes for the given session and isolate them per-transaction by
        generating a UUID for this commit. This avoids using a shared attribute on
        Session like `session._changes` and prevents concurrent commits from
        overwriting one another's pending changes.
        """
        # Gather objects of this class that were added/updated/deleted
        changes = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }

        # Use a UUID (unique per commit) to store these changes in a shared map.
        tx_uuid = uuid.uuid4().hex

        # Save the UUID onto the session so after_commit knows which changeset to pop.
        session.info.setdefault('_searchable_tx_uuids', []).append(tx_uuid)

        with _searchable_lock:
            _searchable_pending[tx_uuid] = changes

    @classmethod
    def after_commit(cls, session):
        """
        Read the per-transaction change sets, index them, and delete them from the
        global pending map. Because each commit used a unique UUID key, multiple
        concurrent commits cannot clobber each other.
        """
        tx_uuids = session.info.pop('_searchable_tx_uuids', [])
        for tx_uuid in tx_uuids:
            with _searchable_lock:
                changes = _searchable_pending.pop(tx_uuid, None)

            if not changes:
                continue

            # Index additions and updates
            for obj in changes['add'] + changes['update']:
                add_to_index(cls.__tablename__, obj)

            # Remove deletions from index
            for obj in changes['delete']:
                remove_from_index(cls.__tablename__, obj)

    @classmethod
    def after_rollback(cls, session):
        """
        Clean up pending change set if the transaction is rolled back.
        """
        tx_uuids = session.info.pop('_searchable_tx_uuids', [])
        with _searchable_lock:
            for tx_uuid in tx_uuids:
                _searchable_pending.pop(tx_uuid, None)

# Mock index operations for tests
INDEX = []

def add_to_index(index_name, obj):
    # Record the index operation with object id and current body value
    INDEX.append((index_name, obj.id, obj.body))

def remove_from_index(index_name, obj):
    # Remove all entries for this object id from the INDEX
    global INDEX
    INDEX = [entry for entry in INDEX if not (entry[0] == index_name and entry[1] == obj.id)]

# Example model
class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Register event listeners (unchanged external API)
db.event.listen(db.session, 'before_commit', Post.before_commit)
db.event.listen(db.session, 'after_commit', Post.after_commit)
db.event.listen(db.session, 'after_rollback', Post.after_rollback)
