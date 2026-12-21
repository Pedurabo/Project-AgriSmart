"""Local development session and farm access control."""

import hashlib
import re
import secrets
import sqlite3
import time

from contextlib import closing
from uuid import UUID

from fastapi import HTTPException, Request

from agri_api.main import create_app
from agri_api.feed_routes import FEED_READ_ROUTES, FEED_WRITE_ROUTES
from agri_api.feed_analytics_routes import ANALYTICS_READ_ROUTES
from agri_api.health_routes import HEALTH_READ_ROUTES, HEALTH_WRITE_ROUTES
from agri_api.medicine_routes import MEDICINE_READ_ROUTES, MEDICINE_WRITE_ROUTES


from agri_api.accounting_routes import (
    ACCOUNTING_READ_ROUTES,
    ACCOUNTING_WRITE_ROUTES,
)

ROLES = ("owner", "worker", "viewer", "maintainer")

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")

READ_ROUTES = {
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/weaning",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/weights",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/transfers",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/age",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/market-readiness",
    "/api/v1/farms/{farm_id}/analytics/reproduction",
    "/api/v1/farms/{farm_id}/pregnancies",
    "/api/v1/farms/{farm_id}/births",
    "/api/v1/farms/{farm_id}/livestock",
    "/api/v1/farms/{farm_id}/population",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/history",
}

WRITE_ROUTES = {
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/weaning",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/weights",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/transfers",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/market-readiness",
    "/api/v1/farms/{farm_id}/pregnancies",
    "/api/v1/farms/{farm_id}/pregnancies/{pregnancy_id}/birth",
    "/api/v1/farms/{farm_id}/pregnancies/{pregnancy_id}/end",
    "/api/v1/farms/{farm_id}/housing",
    "/api/v1/farms/{farm_id}/livestock",
    "/api/v1/farms/{farm_id}/livestock/{livestock_id}/exit",
}


READ_ROUTES.update(FEED_READ_ROUTES)
READ_ROUTES.update(ANALYTICS_READ_ROUTES)
WRITE_ROUTES.update(FEED_WRITE_ROUTES)
READ_ROUTES.update(HEALTH_READ_ROUTES)
WRITE_ROUTES.update(HEALTH_WRITE_ROUTES)
READ_ROUTES.update(MEDICINE_READ_ROUTES)
WRITE_ROUTES.update(MEDICINE_WRITE_ROUTES)
from agri_api.preventive_routes import (
    PREVENTIVE_READ_ROUTES,
    PREVENTIVE_WRITE_ROUTES,
)
READ_ROUTES.update(PREVENTIVE_READ_ROUTES)
WRITE_ROUTES.update(PREVENTIVE_WRITE_ROUTES)


def digest(token):

    return hashlib.sha256(
        token.encode("ascii")
    ).hexdigest()


class SessionStore:

    def __init__(self, path):

        self.path = str(path)

        with closing(self.connect()) as db:

            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    subject_id TEXT NOT NULL,
                    farm_id TEXT,
                    role TEXT NOT NULL CHECK(
                        role IN (
                            'owner', 'worker',
                            'viewer', 'maintainer'
                        )
                    ),
                    expires_at INTEGER NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    CHECK(revoked IN (0, 1))
                );

                CREATE TABLE IF NOT EXISTS access_audit (
                    id INTEGER PRIMARY KEY,
                    subject_id TEXT,
                    route TEXT NOT NULL,
                    method TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );
            """)

    def connect(self):

        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def issue(self, subject_id, role, farm_id=None, ttl=900):

        if role not in ROLES:
            raise ValueError("Unknown role")

        if type(ttl) is not int or not 1 <= ttl <= 3600:
            raise ValueError("Invalid session lifetime")

        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("Subject required")

        if role == "maintainer":

            if farm_id is not None:
                raise ValueError("Maintainer cannot have farm scope")

        else:
            farm_id = str(UUID(str(farm_id)))

        token = secrets.token_urlsafe(32)

        with closing(self.connect()) as db:

            with db:

                db.execute(
                    """
                    INSERT INTO sessions(
                        token_hash, subject_id, farm_id,
                        role, expires_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        digest(token),
                        subject_id,
                        farm_id,
                        role,
                        int(time.time()) + ttl,
                    ),
                )

        return token

    def revoke(self, token):

        with closing(self.connect()) as db:
            with db:

                db.execute(
                    """
                    UPDATE sessions
                    SET revoked = 1
                    WHERE token_hash = ?
                    """,
                    (digest(token),),
                )

    def authorise(self, token, method, route, farm_id, *, identity=False):

        subject = None
        principal = None
        decision = "unauthenticated"
        status = 401

        with closing(self.connect()) as db:

            with db:

                row = None

                if token and TOKEN_PATTERN.fullmatch(token):

                    row = db.execute(
                        """
                        SELECT *
                        FROM sessions
                        WHERE token_hash = ?
                        """,
                        (digest(token),),
                    ).fetchone()

                if (
                    row
                    and not row["revoked"]
                    and row["expires_at"] > int(time.time())
                ):

                    subject = row["subject_id"]
                    decision = "denied"
                    status = 403

                    if row["farm_id"] == farm_id and farm_id:

                        if (
                            (
                                method == "GET"
                                and route in ACCOUNTING_READ_ROUTES
                            )
                            or (
                                method == "POST"
                                and route in ACCOUNTING_WRITE_ROUTES
                            )
                        ):
                            if row["role"] == "owner":
                                status = 200

                        elif (
                            method == "GET"
                            and route in READ_ROUTES
                            and row["role"] in (
                                "owner", "worker", "viewer"
                            )
                        ):
                            status = 200

                        elif (
                            method == "POST"
                            and route in WRITE_ROUTES
                            and row["role"] in (
                                "owner", "worker"
                            )
                        ):
                            status = 200

                    if status == 200:
                        decision = "allowed"
                        principal = (
                            row["subject_id"],
                            row["role"],
                            row["farm_id"],
                        )

                db.execute(
                    """
                    INSERT INTO access_audit(
                        subject_id, route, method,
                        decision, created_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        subject,
                        route,
                        method,
                        decision,
                        int(time.time()),
                    ),
                )

        return (status, principal) if identity else status


def create_secure_app(database_path, session_store):

    def access_guard(request: Request):

        route = getattr(
            request.scope.get("route"),
            "path",
            "",
        )

        if route == "/health" and request.method == "GET":
            return

        headers = request.headers.getlist("authorization")

        token = None

        if len(headers) == 1:

            parts = headers[0].split()

            if (
                len(parts) == 2
                and parts[0].lower() == "bearer"
            ):
                token = parts[1]

        farm_id = request.path_params.get("farm_id")

        try:

            if farm_id is not None:
                farm_id = str(UUID(str(farm_id)))

        except ValueError:
            farm_id = None

        status, principal = session_store.authorise(
            token,
            request.method,
            route,
            farm_id,
            identity=True,
        )

        if status == 401:

            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if status != 200:

            raise HTTPException(
                status_code=403,
                detail="Access denied",
            )

        request.state.accounting_identity = principal

    return create_app(
        database_path,
        access_guard=access_guard,
    )