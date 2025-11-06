import threading, time
import pytest
from flask import Flask
from models import db, Post, INDEX, add_to_index

@pytest.fixture(scope='module')
def app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    ctx = app.app_context()
    ctx.push()
    db.create_all()
    yield app
    ctx.pop()

@pytest.fixture(autouse=True)
def cleanup(app):
    # ensure clean state for each test
    INDEX.clear()
    yield
    with app.app_context():
        db.session.remove()
        db.drop_all()

def create_post():
    post = Post(body='Initial post')
    db.session.add(post)
    db.session.commit()
    return post


def update_post(post_id, new_body, delay=0, app=None):
    # ensure we run in a separate app context for each thread
    if app is None:
        app = db.get_app()
    with app.app_context():
        time.sleep(delay)
        post = Post.query.get(post_id)
        post.body = new_body
        db.session.add(post)
        db.session.commit()


def test_concurrent_commits(app):
    p = create_post()

    # Two threads update the same Post concurrently with slight timing
    t1 = threading.Thread(target=update_post, args=(p.id, 'Thread 1 update', 0.1, app))
    t2 = threading.Thread(target=update_post, args=(p.id, 'Thread 2 update', 0, app))

    t1.start(); t2.start()
    t1.join(); t2.join()

    # With thread-safe per-transaction tracking, both updates should be indexed
    bodies = [entry[2] for entry in INDEX]
    assert 'Thread 1 update' in bodies and 'Thread 2 update' in bodies
    assert len(bodies) == 2

# Additional deterministic test: sequential commits should also work
def test_sequential_commits(app):
    p = create_post()
    update_post(p.id, 'Seq 1')
    update_post(p.id, 'Seq 2')

    bodies = [entry[2] for entry in INDEX]
    assert 'Seq 1' in bodies and 'Seq 2' in bodies
    assert len(bodies) == 2
