import sqlite3
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from .types import EvaluationRunReport

ROOT_DIR = Path(__file__).resolve().parents[3]
DB_PATH = ROOT_DIR / "data" / "workbench.db"


class RunSummaryItem(BaseModel):
    run_id: str
    timestamp: str
    config_a_name: str
    config_b_name: str
    pass_rate_a: float
    pass_rate_b: float
    total_scenarios: int
    dataset_hash: str


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS evaluation_runs (
            run_id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            config_a_name TEXT NOT NULL,
            config_b_name TEXT NOT NULL,
            pass_rate_a REAL NOT NULL,
            pass_rate_b REAL NOT NULL,
            total_scenarios INTEGER NOT NULL,
            dataset_hash TEXT NOT NULL,
            report_json TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def save_run(report: EvaluationRunReport) -> Path:
    conn = _get_conn()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO evaluation_runs (
                run_id, timestamp, config_a_name, config_b_name,
                pass_rate_a, pass_rate_b, total_scenarios, dataset_hash, report_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report.run_id,
                report.timestamp,
                report.config_a.name,
                report.config_b.name,
                report.summary_a.pass_rate,
                report.summary_b.pass_rate,
                report.summary_a.total,
                report.dataset_hash,
                report.model_dump_json(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return DB_PATH


def get_run(run_id: str) -> Optional[EvaluationRunReport]:
    conn = _get_conn()
    try:
        cur = conn.execute(
            "SELECT report_json FROM evaluation_runs WHERE run_id = ?", (run_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        return EvaluationRunReport.model_validate_json(row[0])
    finally:
        conn.close()


def list_runs() -> list[RunSummaryItem]:
    conn = _get_conn()
    try:
        cur = conn.execute(
            """
            SELECT run_id, timestamp, config_a_name, config_b_name,
                   pass_rate_a, pass_rate_b, total_scenarios, dataset_hash
            FROM evaluation_runs
            ORDER BY timestamp DESC
            """
        )
        return [
            RunSummaryItem(
                run_id=r[0],
                timestamp=r[1],
                config_a_name=r[2],
                config_b_name=r[3],
                pass_rate_a=r[4],
                pass_rate_b=r[5],
                total_scenarios=r[6],
                dataset_hash=r[7],
            )
            for r in cur.fetchall()
        ]
    finally:
        conn.close()
