import threading, time
from models import init_db, Session, Post, INDEX
import pytest


def create_post():
    s = Session()
    p = Post(body='Initial post')
    s.add(p)
    s.commit()
    pid = p.id
    s.close()
    return pid


def update_post(post_id, new_body, delay=0.0):
    time.sleep(delay)
    s = Session()
    post = s.get(Post, post_id)
    post.body = new_body
    s.add(post)
    s.commit()
    s.close()


@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    INDEX.clear()
    yield


def test_concurrent_commits():
    pid = create_post()

    t1 = threading.Thread(target=update_post, args=(pid, 'Thread 1 update', 0.0))
    t2 = threading.Thread(target=update_post, args=(pid, 'Thread 2 update', 0.0))

    t1.start(); t2.start()
    t1.join(); t2.join()

    assert len(INDEX) == 2, f'Expected 2 index updates, got {len(INDEX)}'
    bodies = [entry[2] for entry in INDEX]
    assert 'Thread 1 update' in bodies and 'Thread 2 update' in bodies, 'One of the updates was lost'


# Repeat test with staggered timing to expose races

def test_concurrent_commits_staggered():
    pid = create_post()
    INDEX.clear()

    t1 = threading.Thread(target=update_post, args=(pid, 'Thread A update', 0.02))
    t2 = threading.Thread(target=update_post, args=(pid, 'Thread B update', 0.01))

    t1.start(); t2.start()
    t1.join(); t2.join()

    assert len(INDEX) == 2, f'Expected 2 index updates, got {len(INDEX)}'
    bodies = set(entry[2] for entry in INDEX)
    assert bodies == {'Thread A update', 'Thread B update'}


if __name__ == '__main__':
    pytest.main([__file__])
