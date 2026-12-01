"""Module 2 Integration Tests: SQLite Schema, Seed Data & Clustering."""

import asyncio
from pathlib import Path

from app.database import (
    compute_cluster_key,
    generate_tracking_id,
    get_connection,
    init_db,
)


def test_db_init_and_idempotent_seeding(tmp_path: Path):
    db_file = tmp_path / "test_janvaani.db"

    async def _run():
        await init_db(db_file)
        # Second call must be idempotent (no duplicate seed rows)
        await init_db(db_file)

        db = await get_connection(db_file)
        try:
            async with db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ) as cur:
                tables = {r["name"] for r in await cur.fetchall()}

            expected_tables = {
                "tickets",
                "sessions",
                "schemes",
                "households",
                "vigilance_reports",
                "officer_briefings",
            }
            assert expected_tables.issubset(tables)

            async with db.execute("SELECT COUNT(*) AS cnt FROM schemes") as cur:
                assert (await cur.fetchone())["cnt"] == 12

            async with db.execute("SELECT COUNT(*) AS cnt FROM tickets") as cur:
                assert (await cur.fetchone())["cnt"] == 6

            ckey = compute_cluster_key("Ward 14", "Water Board", "Pipeline Burst")
            async with db.execute(
                "SELECT cluster_count FROM tickets WHERE cluster_key = ? LIMIT 1",
                (ckey,),
            ) as cur:
                row = await cur.fetchone()
                assert row is not None
                assert row["cluster_count"] == 3

            new_id = await generate_tracking_id(db)
            assert new_id.startswith("JV-2026-")
        finally:
            await db.close()

    asyncio.run(_run())
