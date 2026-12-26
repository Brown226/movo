"""Idempotent department seed import from the bundled Excel template."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId

from app.core.db import get_db
from app.repositories.directory_repository import AUDIT_LOG_COLLECTION, DEPARTMENT_COLLECTION
from app.services.department_import import parse_workbook, plan_import

logger = logging.getLogger(__name__)

SEED_FILE_ENV = "MOVO_DEPARTMENT_SEED_FILE"
DEFAULT_SEED_FILE = "/app/seed/departments.xlsx"
SEED_MARKER_COLLECTION = "system_settings"
SEED_MARKER_ID = "department_seed"


def seed_file_path() -> Path:
    configured = os.getenv(SEED_FILE_ENV, "").strip() or DEFAULT_SEED_FILE
    return Path(configured)


async def seed_departments_for_tenant(main_id: str) -> dict[str, Any]:
    path = seed_file_path()
    if not path.is_file():
        return {"created": 0, "reason": "seed_file_missing"}
    db = get_db()
    marker = await db[SEED_MARKER_COLLECTION].find_one({"_id": f"{SEED_MARKER_ID}:{main_id}"})
    if marker and marker.get("file") == str(path):
        return {"created": 0, "reason": "already_applied"}
    root = await db[DEPARTMENT_COLLECTION].find_one({"main_id": main_id, "code": "root"})
    if root is None:
        return {"created": 0, "reason": "root_missing"}
    root_name = str(root.get("name") or "")
    try:
        rows = parse_workbook(path.read_bytes())
    except ValueError as exc:
        logger.warning("department seed workbook rejected: %s", exc)
        return {"created": 0, "reason": "invalid_workbook"}
    existing = await db[DEPARTMENT_COLLECTION].find({"main_id": main_id}).to_list(length=5000)
    plan = plan_import(rows, existing, root_name)
    if any(item.get("code") == "invalid_root" for item in plan["errors"]):
        seed_root = rows[0].parent_path.split("/", 1)[0] if rows else ""
        if seed_root and seed_root != root_name:
            from app.services.department_import import ImportRow
            adapted = []
            for row in rows:
                parent = row.parent_path
                if parent == seed_root or parent.startswith(seed_root + "/"):
                    parent = root_name + parent[len(seed_root):]
                adapted.append(ImportRow(row.number, row.name, parent, f"{parent}/{row.name}"))
            rows = adapted
            plan = plan_import(rows, existing, root_name)
    if plan["errors"]:
        logger.warning("department seed plan has %d errors", len(plan["errors"]))
        return {"created": 0, "reason": "invalid_plan", "errors": plan["errors"][:5]}
    by_path = {"/".join([*row.get("path_names", []), row.get("name", "")]): row for row in existing}
    inserted: list[ObjectId] = []
    try:
        for item in plan["items"]:
            if item["action"] != "create":
                continue
            parent_path, name = item["path"].rsplit("/", 1)
            parent = by_path.get(parent_path)
            if parent is None:
                continue
            now = datetime.now(timezone.utc)
            new_id = ObjectId()
            document = {
                "_id": new_id, "main_id": main_id, "name": name,
                "code": f"import_{new_id}", "parent_id": str(parent["_id"]),
                "path_ids": [*parent.get("path_ids", []), parent["_id"]],
                "path_names": [*parent.get("path_names", []), parent.get("name", "")],
                "status": "active", "source": "local", "source_dept_id": "",
                "created_at": now, "updated_at": now,
            }
            await db[DEPARTMENT_COLLECTION].insert_one(document)
            inserted.append(new_id)
            by_path[item["path"]] = document
    except Exception:
        if inserted:
            await db[DEPARTMENT_COLLECTION].delete_many({"_id": {"$in": inserted}})
        raise
    await db[AUDIT_LOG_COLLECTION].insert_one({
        "main_id": main_id, "operator": "system", "action": "seed_import",
        "target_type": "department", "target_id": "",
        "payload": {"created": len(inserted), "skipped": plan["skipCount"], "file": str(path)},
        "created_at": datetime.now(timezone.utc),
    })
    await db[SEED_MARKER_COLLECTION].update_one(
        {"_id": f"{SEED_MARKER_ID}:{main_id}"},
        {"$set": {"file": str(path), "created": len(inserted), "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return {"created": len(inserted), "skipped": plan["skipCount"]}


async def seed_all_tenants() -> None:
    try:
        db = get_db()
        rows = await db[DEPARTMENT_COLLECTION].distinct("main_id", {"code": "root"})
        for main_id in rows:
            try:
                await seed_departments_for_tenant(str(main_id))
            except Exception:
                logger.exception("department seed failed for tenant %s", main_id)
    except Exception:
        logger.exception("department seed startup sweep failed")
