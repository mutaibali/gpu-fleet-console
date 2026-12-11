from concurrent.futures import ThreadPoolExecutor
import unittest

from harness import LocalApp


class FleetTest(unittest.TestCase):
    def test_capacity_is_atomic(self):
        with LocalApp() as app, ThreadPoolExecutor(8) as clients:
            request = {"action":"allocate","owner":"repeat","pool":"mesa-h100","units":4}
            results = list(clients.map(lambda _: app.request(request), range(8)))
            self.assertEqual(sorted(code for code, _ in results), [201]*4 + [409]*4)
            active = next(body["id"] for code, body in results if code == 201)
            self.assertEqual(app.request({"action":"release","id":active})[0], 200)
            self.assertEqual(app.request({"action":"release","id":active})[0], 404)
            self.assertEqual(app.request(request)[0], 201)

    def test_dashboard(self):
        with LocalApp() as app:
            self.assertIn(b"GPU Fleet Console", app.request(path="/")[1])
            self.assertEqual(dict(app.request()[1]["metrics"])["Total GPUs"], 72)
            self.assertEqual(app.request({"action":"allocate","units":-1})[0], 400)
