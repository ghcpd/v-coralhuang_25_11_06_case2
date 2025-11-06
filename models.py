from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading

db = SQLAlchemy()

# --- Thread-safe SearchableMixin ---
class SearchableMixin(object):
    @classmethod
    def before_commit(cls, session):
        """
        Collect changes for this model before the transaction commits.

        Instead of attaching a single shared `_changes` attribute on the session,
        we push the change set onto a per-thread stack stored inside
        `session.info['_searchable_changes']`. Access to that structure is
        protected by a lock stored in `session.info['_searchable_lock']` so
        concurrent commits (even if they share the same Session object)
        won't step on each other.
        """
        changes = {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }

        # Ensure session.info has a lock and a per-thread stack container
        lock = session.info.setdefault('_searchable_lock', threading.Lock())
        tid = threading.get_ident()
        with lock:
            container = session.info.setdefault('_searchable_changes', {})
            stack = container.setdefault(tid, [])
            stack.append(changes)

    @classmethod
    def after_commit(cls, session):
        """
        After commit, pop the matching change set for this thread and process it.

        Using the per-thread stack ensures that concurrent commits from other
        threads (or interleaving commits) do not overwrite or steal this
        transaction's changes. The lock makes access thread-safe even when the
        Session object itself is shared.
        """
        lock = session.info.get('_searchable_lock')
        if lock is None:
            return
        tid = threading.get_ident()
        with lock:
            container = session.info.get('_searchable_changes', {})
            stack = container.get(tid)
            if not stack:
                return
            changes = stack.pop()
            if not stack:
                # clean up empty per-thread stack
                container.pop(tid, None)

        for obj in changes.get('update', []):
            add_to_index(cls.__tablename__, obj)


# Mock index operation for demonstration / deterministic testing
INDEX = []

def add_to_index(index_name, obj):
    INDEX.append((index_name, obj.id, obj.body))


class Post(SearchableMixin, db.Model):
    __tablename__ = 'post'
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(140))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# Register listeners on the Session-class level so apps using the mixin
# continue to work with the same registration pattern. Using the
# scoped-session object from Flask-SQLAlchemy is fine; we register listeners
# against that object so existing code remains compatible.
db.event.listen(db.session, 'before_commit', Post.before_commit)
db.event.listen(db.session, 'after_commit', Post.after_commit)
