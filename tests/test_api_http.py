import json
import socket
import tempfile
import threading
import time
import unittest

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


class LiveHttpTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        reports = Path("reports")
        reports.mkdir(exist_ok=True)

        cls.temp = tempfile.TemporaryDirectory(dir=reports)
        cls.addClassCleanup(cls.temp.cleanup)

        db_path = Path(cls.temp.name) / "synthetic.sqlite"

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
                create_app(db_path, allow_insecure_development=True),
                host="127.0.0.1",
                port=port,
                log_level="error",
                access_log=False,
                lifespan="off",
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

        raise RuntimeError("Local API startup failed")

    @classmethod
    def stop_server(cls):

        cls.server.should_exit = True

        if cls.thread.is_alive():
            cls.thread.join(timeout=10)

        if cls.thread.is_alive():
            raise RuntimeError("Local API shutdown failed")

    def request(self, path, data=None):

        body = (
            json.dumps(data).encode("utf-8")
            if data is not None else None
        )

        request = Request(
            self.base + path,
            data=body,
            headers={"Content-Type": "application/json"},
        )

        try:

            with self.opener.open(request, timeout=5) as response:
                return response.status, json.load(response)

        except HTTPError as error:

            with error:
                return error.code, json.load(error)

    def farm(self):

        status, value = self.request(
            "/api/v1/farms",
            {"name": "Synthetic Test Farm"},
        )

        self.assertEqual(status, 201)

        return value["id"]

    def livestock(self, farm, **changes):

        data = {
            "code": "P001",
            "species": "pig",
            "sex": "female",
        }

        data.update(changes)

        return self.request(
            f"/api/v1/farms/{farm}/livestock",
            data,
        )

    def test_health(self):

        status, data = self.request("/health")

        self.assertEqual(status, 200)
        self.assertEqual(data["schema_version"], 14)

    def test_registration_and_listing(self):

        farm = self.farm()

        status, stock = self.livestock(farm)

        self.assertEqual(status, 201)

        status, data = self.request(
            f"/api/v1/farms/{farm}/livestock"
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["items"][0]["id"], stock["id"])

    def test_housing_scope(self):

        first = self.farm()
        second = self.farm()

        status, housing = self.request(
            f"/api/v1/farms/{first}/housing",
            {"name": "Demo Pen"},
        )

        self.assertEqual(status, 201)

        status, _ = self.livestock(
            second,
            housing_id=housing["id"],
        )

        self.assertEqual(status, 409)

    def test_batch_sale(self):

        farm = self.farm()

        status, stock = self.livestock(
            farm,
            registration_type="batch",
            quantity=8,
            sex="mixed",
        )

        self.assertEqual(status, 201)

        status, _ = self.request(
            f"/api/v1/farms/{farm}/livestock/{stock['id']}/exit",
            {"quantity": 3, "event_type": "sale"},
        )

        self.assertEqual(status, 200)

        status, population = self.request(
            f"/api/v1/farms/{farm}/population"
        )

        self.assertEqual(status, 200)
        self.assertEqual(population["pig"], 5)

    def test_overdraw(self):

        farm = self.farm()
        status, stock = self.livestock(farm)

        self.assertEqual(status, 201)

        status, _ = self.request(
            f"/api/v1/farms/{farm}/livestock/{stock['id']}/exit",
            {"quantity": 2, "event_type": "death"},
        )

        self.assertEqual(status, 409)

    def test_invalid_quantity(self):

        farm = self.farm()

        status, _ = self.livestock(
            farm, quantity=-1
        )

        self.assertEqual(status, 422)

    def test_duplicate_registration(self):

        farm = self.farm()

        status, _ = self.livestock(farm)
        self.assertEqual(status, 201)

        status, _ = self.livestock(farm)
        self.assertEqual(status, 409)

    def test_unknown_farm(self):

        status, _ = self.request(
            f"/api/v1/farms/{uuid4()}/population"
        )

        self.assertEqual(status, 404)

    def test_unknown_livestock(self):

        farm = self.farm()

        status, _ = self.request(
            f"/api/v1/farms/{farm}/livestock/{uuid4()}/history"
        )

        self.assertEqual(status, 404)

    def test_cross_farm_history(self):

        first = self.farm()
        second = self.farm()

        status, stock = self.livestock(first)

        self.assertEqual(status, 201)

        status, _ = self.request(
            f"/api/v1/farms/{second}/livestock/{stock['id']}/history"
        )

        self.assertEqual(status, 404)

        status, data = self.request(
            f"/api/v1/farms/{first}/livestock/{stock['id']}/history"
        )

        self.assertEqual(status, 200)
        self.assertEqual(
            data["items"][0]["event_type"],
            "registration",
        )
