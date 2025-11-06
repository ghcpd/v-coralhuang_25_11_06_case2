from sqlalchemy import create_engine, Column, Integer, String, DateTime, event
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from datetime import datetime
import threading
from weakref import WeakKeyDictionary

Base = declarative_base()

# Simple in-memory INDEX for mock search operations
INDEX = []
INDEX_LOCK = threading.Lock()

# Module-level mapping: transaction -> per-class change set
_TX_CHANGES = WeakKeyDictionary()
_COMMITTED_TXS = WeakKeyDictionary()  # used as a set; map tx -> True
_STRUCTURE_LOCK = threading.Lock()

# --- Searchable mixin with thread-safe, per-transaction tracking ---
class SearchableMixin(object):
    @classmethod
    def _collect_changes(cls, session):
        return {
            'add': [obj for obj in session.new if isinstance(obj, cls)],
            'update': [obj for obj in session.dirty if isinstance(obj, cls)],
            'delete': [obj for obj in session.deleted if isinstance(obj, cls)]
        }

    @classmethod
    def before_commit(cls, session):
        # Associate the collected changes with the current session transaction
        tx = session.get_transaction() or session.transaction
        if tx is None:
            return
        changes = cls._collect_changes(session)
        if not any(changes.values()):
            return
        with _STRUCTURE_LOCK:
            # Map transaction -> {cls -> changes}
            entry = _TX_CHANGES.get(tx)
            if entry is None:
                entry = {}
                _TX_CHANGES[tx] = entry
            entry[cls] = changes

    @classmethod
    def after_commit(cls, session):
        # Nothing here; we rely on after_transaction_end which receives the transaction object
        pass

    @classmethod
    def after_transaction_end(cls, session, transaction):
        # Only act on top-level transactions
        if transaction is None or getattr(transaction, "_parent", None) is not None:
            return
        # See if this transaction has change sets recorded
        with _STRUCTURE_LOCK:
            entry = _TX_CHANGES.pop(transaction, None)
        if not entry:
            return
        # If we reach here, the transaction ended. We only want to index on commit.
        # The commit path in SQLAlchemy triggers both after_commit and then after_transaction_end.
        # Since after_commit doesn't provide a transaction object, we conservatively treat
        # the presence of an entry and the execution of after_transaction_end following a commit
        # as a signal to index. We cannot index on rollback (no entry recorded on rollback path
        # because before_commit would not have been called for a rolled-back transaction).
        for cls_, changes in entry.items():
            # preserve original behavior: only index updates (not adds) on commit
            for obj in changes.get('update', []):
                add_to_index(cls_.__tablename__, obj)
            for obj in changes.get('delete', []):
                remove_from_index(cls_.__tablename__, obj)


# Mock index operation for demonstration

def add_to_index(index_name, obj):
    with INDEX_LOCK:
        INDEX.append((index_name, obj.id, obj.body))


def remove_from_index(index_name, obj):
    with INDEX_LOCK:
        # remove any existing entries for this id
        INDEX[:] = [e for e in INDEX if not (e[0] == index_name and e[1] == obj.id)]


class Post(SearchableMixin, Base):
    __tablename__ = 'post'
    id = Column(Integer, primary_key=True)
    body = Column(String(140))
    timestamp = Column(DateTime, default=datetime.utcnow)

# Engine / Session setup (SQLite file with check_same_thread=False for multi-threaded test)
engine = create_engine('sqlite:///test.db', connect_args={'check_same_thread': False})
SessionLocal = sessionmaker(bind=engine)

# Register listeners for all sessions produced by this sessionmaker

def _register_listeners(session_factory):
    # Listen on the Session class produced by sessionmaker
    event.listen(session_factory, 'before_commit', Post.before_commit)
    event.listen(session_factory, 'after_commit', Post.after_commit)
    event.listen(session_factory, 'after_transaction_end', Post.after_transaction_end)

_register_listeners(Session)

# Helper to create DB and tables

def init_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


# Backwards compatible convenience variables
Session = SessionLocal


# For manual quick debugging
if __name__ == '__main__':
    init_db()
    s = Session()
    p = Post(body='hello')
    s.add(p)
    s.commit()
    print(INDEX)
