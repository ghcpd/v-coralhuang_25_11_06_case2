"""
Comprehensive concurrency test suite for SearchableMixin.

Tests validate thread-safe tracking of session changes under:
- Concurrent commits to the same session
- Multiple threads updating the same object
- Rapid successive commits
- Mixed add/update/delete operations
"""

import threading
import time
import json
from datetime import datetime
from models import db, Post, INDEX, INDEX_LOCK


def clear_state():
    """Reset database and index for clean test state."""
    global INDEX
    with INDEX_LOCK:
        INDEX.clear()
    
    # Reset database
    db.drop_all()
    db.create_all()


def create_post(body='Initial post'):
    """Create and persist a new post."""
    post = Post(body=body)
    db.session.add(post)
    db.session.commit()
    return post


def update_post(post_id, new_body, delay=0):
    """Update post body in a transaction."""
    if delay:
        time.sleep(delay)
    
    post = Post.query.get(post_id)
    if post:
        post.body = new_body
        db.session.add(post)
        db.session.commit()


def delete_post(post_id):
    """Delete a post."""
    post = Post.query.get(post_id)
    if post:
        db.session.delete(post)
        db.session.commit()


def test_concurrent_updates_same_object():
    """
    Test Case 1: Two threads concurrently update the same object.
    
    Expected: Both updates reflected in index.
    Previous bug: Only one update persisted due to shared _changes.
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
    
    # Verify both updates recorded
    assert update_count == 2, f"Expected 2 updates in index, got {update_count}. Index: {index_snapshot}"
    
    bodies = {e['body'] for e in index_snapshot if e['operation'] == 'update'}
    assert 'Update from thread 0' in bodies, "Thread 0 update missing"
    assert 'Update from thread 1' in bodies, "Thread 1 update missing"
    
    print(f"  ✓ Both updates recorded in index: {len(index_snapshot)} entries")
    return True


def test_rapid_successive_updates():
    """
    Test Case 2: Rapid successive updates from multiple threads.
    
    Expected: All updates captured without loss.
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
    
    # Expect 9 updates total (3 threads × 3 updates each)
    assert update_count == 9, f"Expected 9 updates, got {update_count}. Index: {index_snapshot}"
    
    print(f"  ✓ All 9 updates recorded: {update_count} index entries")
    return True


def test_concurrent_add_update_delete():
    """
    Test Case 3: Mixed operations (add, update, delete) across threads.
    
    Expected: All operations recorded with correct operation types.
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
    
    print(f"  ✓ Mixed operations recorded correctly: {updates} updates, {deletes} deletes")
    return True


def test_concurrent_new_posts_creation():
    """
    Test Case 4: Multiple threads creating new posts concurrently.
    
    Expected: All posts created and indexed.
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
    
    # Expect 9 additions (3 threads × 3 posts each)
    assert add_count == 9, f"Expected 9 additions, got {add_count}. Index: {index_snapshot}"
    
    db_count = Post.query.count()
    assert db_count == 9, f"Expected 9 posts in DB, got {db_count}"
    
    print(f"  ✓ All 9 posts created and indexed: {add_count} index entries, {db_count} DB records")
    return True


def test_isolation_under_load():
    """
    Test Case 5: High concurrency stress test.
    
    Expected: No data loss or corruption under heavy concurrent load.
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
                print(f"  ⚠ Worker {thread_id} error: {e}")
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
    
    # Expect 100 updates (20 threads × 5 updates each)
    assert update_count == 100, f"Expected 100 updates, got {update_count}"
    
    print(f"  ✓ Stress test passed: {update_count} updates in {elapsed:.2f}s")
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
            print(f"  ✗ FAILED: {e}")
        except Exception as e:
            results['failed'] += 1
            results['test_results'].append({
                'name': test_func.__name__,
                'status': 'ERROR',
                'error': str(e)
            })
            print(f"  ✗ ERROR: {e}")
    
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
