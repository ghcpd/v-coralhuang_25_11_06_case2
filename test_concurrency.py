import threading
import time
from flask import Flask
import pytest

from models import db, Post, INDEX


@pytest.fixture(scope='module')
def app():
    # Minimal Flask app for testing
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)

    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


def create_post():
    post = Post(body='Initial post')
    db.session.add(post)
    db.session.commit()
    post_id = post.id
    db.session.remove()
    return post_id


def update_post(post_id, new_body, ready_barrier, start_barrier):
    # Each thread uses db.session; remove session at end to avoid leaks.
    ready_barrier.wait()  # signal ready
    start_barrier.wait()  # wait for release for simultaneous commit

    post = Post.query.get(post_id)
    post.body = new_body
    db.session.add(post)
    db.session.commit()
    db.session.remove()


def test_concurrent_commits(app):
    INDEX.clear()
    p_id = create_post()

    # Use two barriers to ensure threads are ready and then commit concurrently
    ready_barrier = threading.Barrier(2 + 1)  # worker threads + main to sync ready
    start_barrier = threading.Barrier(2 + 1)  # worker threads + main to release

    t1 = threading.Thread(target=update_post, args=(p_id, 'Thread 1 update', ready_barrier, start_barrier))
    t2 = threading.Thread(target=update_post, args=(p_id, 'Thread 2 update', ready_barrier, start_barrier))

    t1.start(); t2.start()

    # Wait for both threads to report ready, then release them simultaneously
    ready_barrier.wait()
    # Small pause to reduce the chance of run-to-finish skew
    time.sleep(0.01)

    start_barrier.wait()

    t1.join(); t2.join()

    # Both threads should have caused index updates
    assert len(INDEX) == 2, f'Expected 2 index updates, got {len(INDEX)}'

    bodies = [entry[2] for entry in INDEX]
    assert 'Thread 1 update' in bodies and 'Thread 2 update' in bodies, 'One of the updates was lost'


if __name__ == '__main__':
    # run via pytest runner if executed directly
    pytest.main([__file__])
