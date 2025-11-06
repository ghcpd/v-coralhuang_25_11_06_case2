import threading
import time
from flask import Flask
from models import db, Post, INDEX


def create_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app


def setup_db(app):
    with app.app_context():
        db.create_all()


def create_post():
    post = Post(body='Initial post')
    db.session.add(post)
    db.session.commit()
    return post


def update_post(post_id, new_body, delay=0.0):
    # Optional delay to increase chance of interleaving deterministically
    if delay:
        time.sleep(delay)
    post = Post.query.get(post_id)
    post.body = new_body
    db.session.add(post)
    db.session.commit()


def test_concurrent_commits():
    INDEX.clear()
    app = create_app()
    setup_db(app)

    with app.app_context():
        p = create_post()

        # Threads need the app context to access the scoped session.
        def worker(post_id, body, delay):
            with app.app_context():
                update_post(post_id, body, delay)

        # Simulate concurrent commits from two threads with a small deterministic delay
        t1 = threading.Thread(target=worker, args=(p.id, 'Thread 1 update', 0.05))
        t2 = threading.Thread(target=worker, args=(p.id, 'Thread 2 update', 0.0))

        t1.start(); t2.start()
        t1.join(); t2.join()

        # Both updates should be recorded in the mock index
        assert len(INDEX) == 2, f'Expected 2 index updates, got {len(INDEX)}'

        bodies = [entry[2] for entry in INDEX]
        assert 'Thread 1 update' in bodies and 'Thread 2 update' in bodies, 'One of the updates was lost'


if __name__ == '__main__':
    try:
        test_concurrent_commits()
        print('TEST-PASSED')
    except AssertionError as e:
        print('TEST-FAILED', e)
        raise
