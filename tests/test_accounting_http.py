"""Live authenticated financial HTTP acceptance."""

import json
import socket
import tempfile
import threading
import time
import unittest

from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler

import uvicorn

from agri_api.main import create_app
from agri_api.security import SessionStore, create_secure_app
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class AccountingHTTP(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        directory = Path(self.temp.name)

        self.path = directory / "synthetic.sqlite"

        self.store = SessionStore(
            directory / "sessions.sqlite"
        )

        with closing(open_database(self.path)) as db:

            registry = LivestockRegistry(db)

            self.farm = registry.register_farm(
                "Synthetic Farm A"
            )

            self.other = registry.register_farm(
                "Synthetic Farm B"
            )

        self.owner = self.store.issue(
            "verified-owner", "owner", self.farm
        )

        self.worker = self.store.issue(
            "worker", "worker", self.farm
        )

        self.viewer = self.store.issue(
            "viewer", "viewer", self.farm
        )

        self.foreign = self.store.issue(
            "foreign", "owner", self.other
        )

        self.maintainer = self.store.issue(
            "maintainer", "maintainer"
        )

        self.prefix = (
            f"/api/v1/farms/{self.farm}/accounting"
        )

        self.start(
            create_secure_app(self.path, self.store)
        )

    def start(self, app):

        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM,
        )

        sock.bind(("127.0.0.1", 0))
        sock.listen(128)

        self.addCleanup(sock.close)

        port = sock.getsockname()[1]

        self.base = f"http://127.0.0.1:{port}"

        self.opener = build_opener(
            ProxyHandler({})
        )

        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="error",
                access_log=False,
                lifespan="off",
                ws="none",
            )
        )

        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [sock]},
            daemon=True,
        )

        def stop():

            server.should_exit = True

            if thread.is_alive():
                thread.join(10)

            self.assertFalse(thread.is_alive())

        self.addCleanup(stop)

        thread.start()

        for _ in range(100):

            if server.started:
                return

            if not thread.is_alive():
                break

            time.sleep(0.05)

        raise RuntimeError("HTTP startup failed")

    def request(
        self,
        suffix,
        data=None,
        token="default",
        prefix=None,
    ):

        headers = {
            "Content-Type": "application/json"
        }

        if token == "default":
            token = self.owner

        if token is not None:
            headers["Authorization"] = "Bearer " + token

        body = (
            None if data is None
            else json.dumps(data).encode("utf-8")
        )

        request = Request(
            self.base + (prefix or self.prefix) + suffix,
            data=body,
            headers=headers,
        )

        try:

            with self.opener.open(
                request, timeout=5
            ) as response:

                return response.status, json.load(response)

        except HTTPError as error:

            with error:
                return error.code, json.load(error)

    def payload(self, **changes):

        data = {
            "day": "2026-01-01",
            "source": "capital:1",
            "memo": "Synthetic capital",
            "lines": [
                {
                    "code": "1000",
                    "amount_ugx": 100,
                },
                {
                    "code": "3000",
                    "amount_ugx": -100,
                },
            ],
        }

        data.update(changes)

        return data

    def post(self, **changes):

        status, result = self.request(
            "/journals",
            self.payload(**changes),
        )

        self.assertEqual(status, 201, result)

        return result["id"]

    def reversal(self, source="reverse:1"):

        return {
            "day": "2026-01-02",
            "source": source,
            "reason": "Correction",
        }

    def test_01_chart(self):

        status, result = self.request("/accounts")

        self.assertEqual(status, 200)
        self.assertEqual(len(result["items"]), 30)
        self.assertEqual(result["currency"], "UGX")

        with closing(open_database(self.path)) as db:

            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM journal_entries"
                ).fetchone()[0],
                0,
            )

    def test_02_post_and_identity(self):

        key = self.post()

        status, result = self.request(
            "/journals/" + key
        )

        self.assertEqual(status, 200)
        self.assertEqual(len(result["lines"]), 2)

        with closing(open_database(self.path)) as db:

            row = db.execute(
                """
                SELECT *
                FROM journal_entries
                WHERE id=?
                """,
                (key,),
            ).fetchone()

            self.assertEqual(
                row[5], "verified-owner"
            )

    def test_03_split_journal(self):

        self.post(
            lines=[
                {"code": "1000", "amount_ugx": 40},
                {"code": "1010", "amount_ugx": 60},
                {"code": "3000", "amount_ugx": -100},
            ]
        )

        status, result = self.request(
            "/trial-balance?through=2026-01-01"
        )

        self.assertEqual(status, 200)
        self.assertEqual(result["debit_ugx"], 100)
        self.assertEqual(result["credit_ugx"], 100)
        self.assertEqual(result["balances"]["1000"], 40)
        self.assertEqual(result["balances"]["1010"], 60)

    def test_04_pagination(self):

        self.post()

        self.post(
            source="capital:2",
            day="2026-01-02",
        )

        status, result = self.request(
            "/journals?limit=1&offset=1"
        )

        self.assertEqual(status, 200)
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["day"], "2026-01-01")

    def test_05_duplicate_atomic(self):

        self.post()

        status, _ = self.request(
            "/journals", self.payload()
        )

        self.assertEqual(status, 409)

        with closing(open_database(self.path)) as db:

            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM journal_entries"
                ).fetchone()[0],
                1,
            )

            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM journal_lines"
                ).fetchone()[0],
                2,
            )

    def test_06_reversal_and_history(self):

        key = self.post()

        status, result = self.request(
            "/journals/" + key + "/reverse",
            self.reversal(),
        )

        self.assertEqual(status, 201, result)

        for cutoff, expected in (
            ("2026-01-01", 100),
            ("2026-01-02", 0),
        ):

            status, result = self.request(
                "/trial-balance?through=" + cutoff
            )

            self.assertEqual(status, 200)
            self.assertEqual(result["debit_ugx"], expected)
            self.assertEqual(result["credit_ugx"], expected)

        status, _ = self.request(
            "/journals/" + key + "/reverse",
            self.reversal("reverse:2"),
        )

        self.assertEqual(status, 409)

    def test_07_owner_only_permissions(self):

        key = self.post()

        for token in (
            self.worker,
            self.viewer,
            self.foreign,
            self.maintainer,
        ):

            for suffix in (
                "/accounts",
                "/journals",
                "/journals/" + key,
                "/trial-balance?through=2026-01-01",
            ):

                self.assertEqual(
                    self.request(
                        suffix, token=token
                    )[0],
                    403,
                )

            self.assertEqual(
                self.request(
                    "/journals",
                    self.payload(),
                    token=token,
                )[0],
                403,
            )

            self.assertEqual(
                self.request(
                    "/journals/" + key + "/reverse",
                    self.reversal(),
                    token=token,
                )[0],
                403,
            )

    def test_08_missing_invalid_revoked(self):

        for token in (None, "invalid"):

            self.assertEqual(
                self.request(
                    "/accounts", token=token
                )[0],
                401,
            )

        self.store.revoke(self.owner)

        self.assertEqual(
            self.request("/accounts")[0],
            401,
        )

    def test_09_expired_session(self):

        token = self.store.issue(
            "expired",
            "owner",
            self.farm,
            ttl=1,
        )

        time.sleep(1.1)

        self.assertEqual(
            self.request(
                "/accounts", token=token
            )[0],
            401,
        )

    def test_10_cross_farm_resource(self):

        key = self.post()

        prefix = (
            f"/api/v1/farms/{self.other}/accounting"
        )

        self.assertEqual(
            self.request(
                "/journals/" + key,
                token=self.foreign,
                prefix=prefix,
            )[0],
            404,
        )

        self.assertEqual(
            self.request(
                "/journals/" + key + "/reverse",
                self.reversal(),
                token=self.foreign,
                prefix=prefix,
            )[0],
            404,
        )

        status, result = self.request(
            "/trial-balance?through=2026-01-01",
            token=self.foreign,
            prefix=prefix,
        )

        self.assertEqual(status, 200)
        self.assertEqual(result["debit_ugx"], 0)

    def test_11_strict_validation(self):

        for value in (
            True, 0, 1.5, "100", 2**63
        ):

            data = self.payload(
                lines=[
                    {"code": "1000", "amount_ugx": value},
                    {"code": "3000", "amount_ugx": -100},
                ]
            )

            self.assertEqual(
                self.request("/journals", data)[0],
                422,
            )

        for data in (
            self.payload(actor="forged"),
            self.payload(role="owner"),
            self.payload(day="2026-02-30"),
            self.payload(
                lines=[
                    {"code": "1000", "amount_ugx": 100},
                    {"code": "3000", "amount_ugx": -99},
                ]
            ),
            self.payload(
                lines=[
                    {"code": "1000", "amount_ugx": 100},
                    {"code": "1000", "amount_ugx": -100},
                ]
            ),
            self.payload(
                lines=[
                    {"code": "unknown", "amount_ugx": 100},
                    {"code": "3000", "amount_ugx": -100},
                ]
            ),
        ):

            self.assertEqual(
                self.request("/journals", data)[0],
                422,
            )

        with closing(open_database(self.path)) as db:

            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM journal_entries"
                ).fetchone()[0],
                0,
            )

    def test_12_invalid_queries(self):

        for suffix in (
            "/trial-balance?through=bad",
            "/trial-balance",
            "/journals?limit=0",
            "/journals?limit=201",
            "/journals?offset=-1",
        ):

            self.assertEqual(
                self.request(suffix)[0],
                422,
            )

    def test_13_database_integrity(self):

        self.post()

        with closing(open_database(self.path)) as db:

            self.assertEqual(
                db.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0],
                "ok",
            )

            self.assertFalse(
                db.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
            )

            self.assertEqual(
                db.execute(
                    "PRAGMA user_version"
                ).fetchone()[0],
                14,
            )

    def test_14_insecure_mode_fails_closed(self):

        self.start(
            create_app(
                self.path,
                allow_insecure_development=True,
            )
        )

        self.assertEqual(
            self.request("/accounts")[0],
            401,
        )

        self.assertEqual(
            self.request(
                "/journals", self.payload()
            )[0],
            401,
        )