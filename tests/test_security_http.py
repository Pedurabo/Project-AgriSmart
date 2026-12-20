import json
import socket
import sqlite3
import tempfile
import threading
import time
import unittest

from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import (
    Request,
    build_opener,
    ProxyHandler,
)
from uuid import uuid4

import uvicorn

from agri_api.main import create_app
from agri_api.security import SessionStore, create_secure_app
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class SecurityHttpTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        reports = Path("reports")
        reports.mkdir(exist_ok=True)

        cls.temp = tempfile.TemporaryDirectory(dir=reports)
        cls.addClassCleanup(cls.temp.cleanup)

        directory = Path(cls.temp.name)

        cls.db_path = directory / "synthetic.sqlite"
        cls.auth_path = directory / "sessions.sqlite"

        with closing(open_database(cls.db_path)) as db:

            registry = LivestockRegistry(db)

            cls.farm = registry.register_farm("Synthetic Farm A")
            cls.other = registry.register_farm("Synthetic Farm B")

        cls.store = SessionStore(cls.auth_path)

        cls.owner = cls.store.issue(
            "test-owner", "owner", cls.farm
        )

        cls.worker = cls.store.issue(
            "test-worker", "worker", cls.farm
        )

        cls.viewer = cls.store.issue(
            "test-viewer", "viewer", cls.farm
        )

        cls.maintainer = cls.store.issue(
            "test-maintainer", "maintainer"
        )

        cls.sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM,
        )

        cls.sock.bind(("127.0.0.1", 0))
        cls.sock.listen(128)

        cls.addClassCleanup(cls.sock.close)

        port = cls.sock.getsockname()[1]

        cls.base = f"http://127.0.0.1:{port}"

        cls.opener = build_opener(ProxyHandler({}))

        cls.server = uvicorn.Server(
            uvicorn.Config(
                create_secure_app(cls.db_path, cls.store),
                host="127.0.0.1",
                port=port,
                log_level="error",
                access_log=False,
                lifespan="off",
                ws="none",
            )
        )

        cls.thread = threading.Thread(
            target=cls.server.run,
            kwargs={"sockets": [cls.sock]},
            daemon=True,
        )

        cls.addClassCleanup(cls.stop_server)

        cls.thread.start()

        for _ in range(100):

            if cls.server.started:
                return

            if not cls.thread.is_alive():
                break

            time.sleep(0.05)

        raise RuntimeError("Security test server failed")

    @classmethod
    def stop_server(cls):

        cls.server.should_exit = True

        if cls.thread.is_alive():
            cls.thread.join(timeout=10)

        if cls.thread.is_alive():
            raise RuntimeError("Security test shutdown failed")

    def request(self, path, token=None, data=None):

        headers = {"Content-Type": "application/json"}

        if token is not None:
            headers["Authorization"] = f"Bearer {token}"

        body = (
            json.dumps(data).encode("utf-8")
            if data is not None else None
        )

        request = Request(
            self.base + path,
            data=body,
            headers=headers,
        )

        try:

            with self.opener.open(request, timeout=5) as response:
                return response.status, json.load(response)

        except HTTPError as error:

            with error:
                return error.code, json.load(error)

    def population(self, token=None, farm=None):

        farm = farm or self.farm

        return self.request(
            f"/api/v1/farms/{farm}/population",
            token,
        )

    def register(self, token):

        return self.request(
            f"/api/v1/farms/{self.farm}/livestock",
            token,
            {
                "code": str(uuid4()),
                "species": "pig",
                "sex": "female",
            },
        )

    def test_factory_fails_closed(self):

        with self.assertRaises(RuntimeError):
            create_app(self.db_path)

    def test_health(self):

        status, _ = self.request("/health")
        self.assertEqual(status, 200)

    def test_missing_session(self):

        status, _ = self.population()
        self.assertEqual(status, 401)

    def test_invalid_session(self):

        status, _ = self.population("invalid")
        self.assertEqual(status, 401)

    def test_owner_write(self):

        status, _ = self.register(self.owner)
        self.assertEqual(status, 201)

    def test_worker_write(self):

        status, _ = self.register(self.worker)
        self.assertEqual(status, 201)

    def test_viewer_read(self):

        status, _ = self.population(self.viewer)
        self.assertEqual(status, 200)

    def test_viewer_write_denied(self):

        status, _ = self.register(self.viewer)
        self.assertEqual(status, 403)

    def test_cross_farm_denied(self):

        status, _ = self.population(
            self.owner, self.other
        )

        self.assertEqual(status, 403)

    def test_maintainer_denied(self):

        status, _ = self.population(self.maintainer)
        self.assertEqual(status, 403)

    def test_revoked_session(self):

        token = self.store.issue(
            "test-revoked", "owner", self.farm
        )

        self.store.revoke(token)

        status, _ = self.population(token)
        self.assertEqual(status, 401)

    def test_expired_session(self):

        token = self.store.issue(
            "test-expired", "owner", self.farm
        )

        with closing(sqlite3.connect(self.auth_path)) as db:

            with db:

                db.execute(
                    """
                    UPDATE sessions
                    SET expires_at = 0
                    WHERE subject_id = 'test-expired'
                    """
                )

        status, _ = self.population(token)
        self.assertEqual(status, 401)

    def test_unapproved_farm_creation(self):

        status, _ = self.request(
            "/api/v1/farms",
            self.owner,
            {"name": "Unauthorised Farm"},
        )

        self.assertEqual(status, 403)

    def test_token_storage_and_audit(self):

        self.population(self.owner)

        with closing(sqlite3.connect(self.auth_path)) as db:

            hashes = [
                row[0]
                for row in db.execute(
                    "SELECT token_hash FROM sessions"
                )
            ]

            self.assertNotIn(self.owner, hashes)

            self.assertTrue(
                all(len(value) == 64 for value in hashes)
            )

            self.assertGreater(
                db.execute(
                    "SELECT COUNT(*) FROM access_audit"
                ).fetchone()[0],
                0,
            )