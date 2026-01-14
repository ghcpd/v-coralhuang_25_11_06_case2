"""
Direct concurrency test execution without Flask context complications.

Uses standalone SQLAlchemy without Flask-SQLAlchemy for cleaner isolation.
"""

import threading
import time
import json
import uuid
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.event import listen

# === Standalone Database Setup ===
Base = declarative_base()
# Use file-based SQLite with thread support (or disable thread checking)
import tempfile
import os
db_path = os.path.join(tempfile.gettempdir(), 'searchable_mixin_test.db')
engine = create_engine(f'sqlite:///{db_path}', connect_args={'check_same_thread': False})

# === Mock Index Storage ===
INDEX = []
INDEX_LOCK = threading.Lock()


def add_to_index(index_name, obj, operation='add'):
    """Thread-safe mock index operation."""
    with INDEX_LOCK:
        INDEX.append({
            'index': index_name,
            'id': obj.id,
            'body': obj.body,
            'operation': operation,
            'thread': threading.current_thread().name
        })


# === Thread-Safe SearchableMixin ===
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
        # Use session.info as transaction-scoped storage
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


# === Model Definition ===
class Post(SearchableMixin, Base):
    __tablename__ = 'post'
    id = Column(Integer, primary_key=True)
    body = Column(String(140))
    timestamp = Column(DateTime, default=datetime.utcnow)


# === Session Factory ===
Session = sessionmaker(bind=engine)

# Create tables
Base.metadata.create_all(engine)

# Register event listeners
listen(Session, 'before_commit', Post.before_commit)
listen(Session, 'after_commit', Post.after_commit)


# === Test Functions ===

def clear_state():
    """Reset database and index for clean test state."""
    global INDEX
    with INDEX_LOCK:
        INDEX.clear()
    
    # Drop and recreate tables
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def create_post(body='Initial post'):
    """Create and persist a new post."""
    session = Session()
    try:
        post = Post(body=body)
        session.add(post)
        session.commit()
        post_id = post.id
        session.expunge(post)
        # Return a new instance that won't cause detached errors
        result = Post()
        result.id = post_id
        result.body = body
        return result
    finally:
        session.close()


def update_post(post_id, new_body, delay=0):
    """Update post body in a transaction."""
    if delay:
        time.sleep(delay)
    
    session = Session()
    try:
        post = session.query(Post).get(post_id)
        if post:
            post.body = new_body
            session.add(post)
            session.commit()
    finally:
        session.close()


def delete_post(post_id):
    """Delete a post."""
    session = Session()
    try:
        post = session.query(Post).get(post_id)
        if post:
            session.delete(post)
            session.commit()
    finally:
        session.close()


def test_concurrent_updates_same_object():
    """
    Test Case 1: Two threads concurrently update the same object.
    
    Expected: Both updates reflected in index.
    """
    print("\n[TEST 1] Concurrent updates to same object...")
    clear_state()
    
    post = create_post('Initial')
    post_id = post.id
    
    threads = []
    for i in range(2):
        t = threading.Thread(
            target=update_post,
            args=(post_id, f'Update from thread {i}', 0.01)
        )
        threads.append(t)
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    with INDEX_LOCK:
        index_snapshot = [e.copy() for e in INDEX]
    
    update_count = sum(1 for e in index_snapshot if e['operation'] == 'update')
    
    assert update_count == 2, f"Expected 2 updates in index, got {update_count}. Index: {index_snapshot}"
    
    bodies = {e['body'] for e in index_snapshot if e['operation'] == 'update'}
    assert 'Update from thread 0' in bodies, "Thread 0 update missing"
    assert 'Update from thread 1' in bodies, "Thread 1 update missing"
    
    print(f"  [PASS] Both updates recorded in index: {len(index_snapshot)} entries")
    return True


def test_rapid_successive_updates():
    """
    Test Case 2: Rapid successive updates from multiple threads.
    """
    print("\n[TEST 2] Rapid successive updates from 3 threads...")
    clear_state()
    
    post = create_post('Initial')
    post_id = post.id
    
    def update_loop(thread_id):
        for i in range(3):
            update_post(post_id, f'T{thread_id}_U{i}', delay=0.001)
    
    threads = [threading.Thread(target=update_loop, args=(i,)) for i in range(3)]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    with INDEX_LOCK:
        index_snapshot = [e.copy() for e in INDEX]
    
    update_count = sum(1 for e in index_snapshot if e['operation'] == 'update')
    
    assert update_count == 9, f"Expected 9 updates, got {update_count}. Index: {index_snapshot}"
    
    print(f"  [PASS] All 9 updates recorded: {update_count} index entries")
    return True


def test_concurrent_add_update_delete():
    """
    Test Case 3: Mixed operations (add, update, delete) across threads.
    """
    print("\n[TEST 3] Concurrent mixed operations (add/update/delete)...")
    clear_state()
    
    posts = [create_post(f'Post {i}') for i in range(3)]
    
    def operations(post_id, op):
        if op == 'update':
            update_post(post_id, f'Updated_{post_id}', delay=0.01)
        elif op == 'delete':
            delete_post(post_id)
    
    threads = []
    ops = ['update', 'delete', 'update']
    
    for post, op in zip(posts, ops):
        t = threading.Thread(target=operations, args=(post.id, op))
        threads.append(t)
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    with INDEX_LOCK:
        index_snapshot = [e.copy() for e in INDEX]
    
    updates = sum(1 for e in index_snapshot if e['operation'] == 'update')
    deletes = sum(1 for e in index_snapshot if e['operation'] == 'delete')
    
    assert updates == 2, f"Expected 2 updates, got {updates}"
    assert deletes == 1, f"Expected 1 delete, got {deletes}"
    
    print(f"  [PASS] Mixed operations recorded correctly: {updates} updates, {deletes} deletes")
    return True


def test_concurrent_new_posts_creation():
    """
    Test Case 4: Multiple threads creating new posts concurrently.
    """
    print("\n[TEST 4] Concurrent creation of new posts...")
    clear_state()
    
    def create_multiple(count, prefix):
        for i in range(count):
            create_post(f'{prefix}_Post_{i}')
    
    threads = [
        threading.Thread(target=create_multiple, args=(3, f'T{i}'))
        for i in range(3)
    ]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    with INDEX_LOCK:
        index_snapshot = [e.copy() for e in INDEX]
    
    add_count = sum(1 for e in index_snapshot if e['operation'] == 'add')
    
    assert add_count == 9, f"Expected 9 additions, got {add_count}. Index: {index_snapshot}"
    
    session = Session()
    try:
        db_count = session.query(Post).count()
        assert db_count == 9, f"Expected 9 posts in DB, got {db_count}"
    finally:
        session.close()
    
    print(f"  [PASS] All 9 posts created and indexed: {add_count} index entries, {db_count} DB records")
    return True


def test_isolation_under_load():
    """
    Test Case 5: High concurrency stress test.
    """
    print("\n[TEST 5] Stress test with high concurrency (20 threads)...")
    clear_state()
    
    post = create_post('Stress test post')
    post_id = post.id
    
    def worker(thread_id):
        for i in range(5):
            try:
                update_post(post_id, f'T{thread_id}_I{i}', delay=0.001)
            except Exception as e:
                print(f"  [WARN] Worker {thread_id} error: {e}")
                raise
    
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    
    start = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - start
    
    with INDEX_LOCK:
        index_snapshot = [e.copy() for e in INDEX]
    
    update_count = sum(1 for e in index_snapshot if e['operation'] == 'update')
    
    assert update_count == 100, f"Expected 100 updates, got {update_count}"
    
    print(f"  [PASS] Stress test passed: {update_count} updates in {elapsed:.2f}s")
    return True


def run_all_tests():
    """Execute all concurrency tests and collect results."""
    print("\n" + "="*70)
    print("SEARCHABLEMIXIN CONCURRENCY TEST SUITE")
    print("="*70)
    
    tests = [
        test_concurrent_updates_same_object,
        test_rapid_successive_updates,
        test_concurrent_add_update_delete,
        test_concurrent_new_posts_creation,
        test_isolation_under_load,
    ]
    
    results = {
        'timestamp': datetime.utcnow().isoformat(),
        'total_tests': len(tests),
        'passed': 0,
        'failed': 0,
        'test_results': []
    }
    
    for test_func in tests:
        try:
            test_func()
            results['passed'] += 1
            results['test_results'].append({
                'name': test_func.__name__,
                'status': 'PASSED',
                'error': None
            })
        except AssertionError as e:
            results['failed'] += 1
            results['test_results'].append({
                'name': test_func.__name__,
                'status': 'FAILED',
                'error': str(e)
            })
            print(f"  [FAIL] {e}")
        except Exception as e:
            results['failed'] += 1
            results['test_results'].append({
                'name': test_func.__name__,
                'status': 'ERROR',
                'error': str(e)
            })
            print(f"  [ERROR] {e}")
    
    print("\n" + "="*70)
    print(f"RESULTS: {results['passed']} passed, {results['failed']} failed")
    print("="*70)
    
    return results


if __name__ == '__main__':
    results = run_all_tests()
    
    # Save raw results
    with open('raw_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nResults saved to raw_results.json")
    
    # Exit with appropriate code
    exit(0 if results['failed'] == 0 else 1)
