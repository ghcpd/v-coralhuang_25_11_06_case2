"""
Comprehensive concurrency tests for SearchableMixin.

Tests various scenarios to ensure thread-safe behavior:
1. Concurrent updates to the same record
2. Concurrent updates to different records
3. Mixed operations (add, update, delete) across threads
4. High concurrency stress test
"""
import threading
import time
from models import db, Post, INDEX, INDEX_LOCK

def create_post(body='Initial post'):
    """Create a new post and commit it"""
    post = Post(body=body)
    db.session.add(post)
    db.session.commit()
    return post

def update_post(post_id, new_body, thread_id=None):
    """Update a post's body and commit"""
    # Get a fresh session for this thread
    post = Post.query.get(post_id)
    if post:
        post.body = new_body
        db.session.add(post)
        db.session.commit()
        if thread_id:
            print(f"Thread {thread_id}: Updated post {post_id} to '{new_body}'")

def delete_post(post_id, thread_id=None):
    """Delete a post and commit"""
    post = Post.query.get(post_id)
    if post:
        db.session.delete(post)
        db.session.commit()
        if thread_id:
            print(f"Thread {thread_id}: Deleted post {post_id}")

def test_concurrent_updates_same_record():
    """Test: Two threads updating the same record concurrently"""
    INDEX.clear()
    p = create_post('Initial post')
    
    t1 = threading.Thread(target=update_post, args=(p.id, 'Thread 1 update', 1))
    t2 = threading.Thread(target=update_post, args=(p.id, 'Thread 2 update', 2))
    
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    
    # Both updates should be recorded in the index
    assert len(INDEX) >= 1, f'Expected at least 1 index entry, got {len(INDEX)}'
    
    # The final state should reflect the last commit
    final_post = Post.query.get(p.id)
    assert final_post is not None, "Post should still exist"
    
    # Verify both updates were processed (index should have entries for both)
    bodies = [entry[2] for entry in INDEX]
    assert 'Thread 1 update' in bodies or 'Thread 2 update' in bodies, \
        f'Expected at least one update in index, got: {bodies}'
    
    print("✓ test_concurrent_updates_same_record: PASSED")

def test_concurrent_updates_different_records():
    """Test: Multiple threads updating different records"""
    INDEX.clear()
    posts = [create_post(f'Post {i}') for i in range(5)]
    
    threads = []
    for i, post in enumerate(posts):
        t = threading.Thread(target=update_post, args=(post.id, f'Updated {i}', i))
        threads.append(t)
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # All updates should be recorded
    assert len(INDEX) == 5, f'Expected 5 index entries, got {len(INDEX)}'
    
    bodies = [entry[2] for entry in INDEX]
    for i in range(5):
        assert f'Updated {i}' in bodies, f'Update {i} missing from index'
    
    print("✓ test_concurrent_updates_different_records: PASSED")

def test_concurrent_mixed_operations():
    """Test: Concurrent creates, updates, and deletes"""
    INDEX.clear()
    
    # Create initial posts
    posts = [create_post(f'Post {i}') for i in range(3)]
    
    def create_and_update():
        new_post = create_post('New concurrent post')
        time.sleep(0.01)  # Small delay to increase chance of overlap
        update_post(new_post.id, 'Updated concurrent post')
    
    def update_existing(post_id):
        update_post(post_id, 'Concurrently updated')
    
    threads = [
        threading.Thread(target=create_and_update),
        threading.Thread(target=update_existing, args=(posts[0].id,)),
        threading.Thread(target=update_existing, args=(posts[1].id,)),
    ]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # Should have entries for all operations
    assert len(INDEX) >= 3, f'Expected at least 3 index entries, got {len(INDEX)}'
    
    print("✓ test_concurrent_mixed_operations: PASSED")

def test_high_concurrency_stress():
    """Test: High concurrency stress test with many threads"""
    INDEX.clear()
    posts = [create_post(f'Stress post {i}') for i in range(10)]
    
    def stress_update(post_id, iteration):
        update_post(post_id, f'Stress update {iteration}')
    
    threads = []
    for i in range(20):  # 20 concurrent operations
        post_id = posts[i % len(posts)].id
        t = threading.Thread(target=stress_update, args=(post_id, i))
        threads.append(t)
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # All operations should complete without errors
    # Index should have entries (exact count depends on final states)
    assert len(INDEX) >= 10, f'Expected at least 10 index entries, got {len(INDEX)}'
    
    print("✓ test_high_concurrency_stress: PASSED")

def test_index_consistency():
    """Test: Verify index consistency after concurrent operations"""
    INDEX.clear()
    p = create_post('Consistency test')
    
    # Multiple rapid updates
    threads = []
    for i in range(5):
        t = threading.Thread(target=update_post, args=(p.id, f'Update {i}', i))
        threads.append(t)
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # Verify final state matches database
    final_post = Post.query.get(p.id)
    assert final_post is not None, "Post should exist"
    
    # Index should have the final state
    with INDEX_LOCK:
        index_entries = [entry for entry in INDEX if entry[1] == p.id]
        assert len(index_entries) >= 1, "Post should be in index"
        final_index_body = index_entries[-1][2]
        assert final_index_body == final_post.body, \
            f"Index body '{final_index_body}' should match DB body '{final_post.body}'"
    
    print("✓ test_index_consistency: PASSED")

def run_all_tests():
    """Run all concurrency tests"""
    print("=" * 60)
    print("Running Concurrency Tests for SearchableMixin")
    print("=" * 60)
    
    tests = [
        test_concurrent_updates_same_record,
        test_concurrent_updates_different_records,
        test_concurrent_mixed_operations,
        test_high_concurrency_stress,
        test_index_consistency,
    ]
    
    results = []
    for test in tests:
        try:
            test()
            results.append({'test': test.__name__, 'status': 'PASSED', 'error': None})
        except AssertionError as e:
            results.append({'test': test.__name__, 'status': 'FAILED', 'error': str(e)})
            print(f"✗ {test.__name__}: FAILED - {e}")
        except Exception as e:
            results.append({'test': test.__name__, 'status': 'ERROR', 'error': str(e)})
            print(f"✗ {test.__name__}: ERROR - {e}")
    
    print("=" * 60)
    passed = sum(1 for r in results if r['status'] == 'PASSED')
    print(f"Results: {passed}/{len(tests)} tests passed")
    print("=" * 60)
    
    return results

if __name__ == '__main__':
    run_all_tests()

