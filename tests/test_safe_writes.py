"""Regression checks for browser boundaries and concurrent writes."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import test_project as acceptance
from test_project import rows, snapshot
from planner import create_app
from planner.db import connect, migrate
from contextlib import closing



import unittest
class SafeWrites(unittest.TestCase):
    setUp = acceptance.ProjectAcceptance.setUp
    create_task = acceptance.ProjectAcceptance.create_task

    def test_browser_boundaries(self):
        task = self.create_task()
        before = snapshot(self.database)
        for action in ('complete', 'archive'):
            url = f"/api/tasks/{task['id']}/{action}"
            for kwargs in ({}, {'data': {'x': 'form'}}, {'data': '{}', 'content_type': 'text/plain'}):
                self.assertEqual(self.client.post(url, **kwargs).status_code, 415)
            for origin in ('https://untrusted.example', 'null', 'http://localhost.evil'):
                self.assertEqual(self.client.post(url, json={}, headers={'Origin': origin}).status_code, 403)
            self.assertEqual(self.client.post(url, json={}, headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)
        self.assertEqual(snapshot(self.database), before)
        self.assertEqual(self.client.get('/api/tasks', base_url='http://untrusted.example:5050').status_code, 400)
        for base in ('http://localhost', 'http://127.0.0.1:5050'):
            self.assertEqual(self.client.get('/api/tasks', base_url=base).status_code, 200)
        self.assertEqual(self.client.post(f"/api/tasks/{task['id']}/complete", json={}, headers={'Origin': 'http://localhost'}).status_code, 200)

    def test_stale_edit_preserves_first_write(self):
        task = self.create_task()
        url = f"/api/tasks/{task['id']}"
        first = self.client.patch(url, json={'title': 'First writer', 'version': task['version']})
        self.assertEqual(first.status_code, 200)
        second = self.client.patch(url, json={'title': task['title'], 'priority': 'high', 'version': task['version']})
        self.assertEqual(second.status_code, 409)
        self.assertEqual(self.client.get(url).json['task'], first.json['task'])
        for version in (None, True, 0, '1'):
            self.assertEqual(self.client.patch(url, json={'title': 'bad', 'version': version}).status_code, 400)

    def test_creation_retry_is_atomic_and_survives_restart(self):
        payload = {'title': 'One task', 'course_id': self.course_id, 'request_id': str(uuid4())}
        gate = Barrier(2)
        def create():
            with self.app.test_client() as visitor:
                gate.wait()
                response = visitor.post('/api/tasks', json=payload)
                self.assertEqual(response.status_code, 201)
                return response.json['task']['id']
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(create) for _ in range(2)]
            ids = [f.result(timeout=20) for f in futures]
        self.assertEqual(ids[0], ids[1])
        reopened = create_app(self.config).test_client()
        self.assertEqual(reopened.post('/api/tasks', json=payload).json['task']['id'], ids[0])
        self.assertEqual(reopened.post('/api/tasks', json={**payload, 'title': 'Different'}).status_code, 409)
        self.assertEqual(len(rows(self.database, 'SELECT * FROM tasks')), 1)
        self.assertEqual(len(rows(self.database, 'SELECT * FROM task_creation_requests')), 1)
        self.assertEqual(self.client.post('/api/tasks', json={'title': 'Missing key', 'course_id': self.course_id}).status_code, 400)

    def test_upgrade_v2_preserves_existing_data(self):
        old = self.directory / 'v2.sqlite3'
        migrate(old, target=2)
        with closing(connect(old)) as c:
            c.execute("INSERT INTO courses(id,name) VALUES (1,'Old')")
            c.execute("INSERT INTO tasks(course_id,title) VALUES (1,'Keep me')")
        before = snapshot(old)
        migrate(old)
        after = snapshot(old)
        self.assertEqual([{k:v for k,v in row.items() if k != 'version'} for row in after['tasks']], before['tasks'])
        self.assertEqual(after['tasks'][0]['version'], 1)
        self.assertEqual(after['courses'], before['courses'])
        self.assertEqual(after['events'], before['events'])
