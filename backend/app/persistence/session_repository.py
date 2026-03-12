import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional

from app.models.engine_types import Commit, SessionJob, SessionSnapshot, SessionState, SessionSummary, TokenEmbedding


STALE_JOB_STATUSES = ('QUEUED', 'RUNNING')
ACTIVE_JOB_STATUSES = ('QUEUED', 'RUNNING')


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._initialize()
        self.mark_stale_jobs_failed()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def create_session(self, title: str) -> SessionState:
        now = utc_now()
        session_id = str(uuid.uuid4())
        state = SessionState(
            session_id=session_id,
            title=title,
            iteration=0,
            global_status='IDLE',
            global_goal='',
            final_answer=None,
            top_k=3,
            tokens={},
            current_job=None,
            created_at=now,
            updated_at=now,
        )
        self.save_session_state(state)
        return self.get_session_state(session_id)

    def delete_session(self, session_id: str) -> None:
        with self.transaction() as conn:
            cursor = conn.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
            if cursor.rowcount == 0:
                raise KeyError(session_id)

    def list_sessions(self) -> list[SessionSummary]:
        with self.transaction() as conn:
            rows = conn.execute(
                'SELECT session_id, title, global_goal, global_status, iteration, created_at, updated_at FROM sessions ORDER BY updated_at DESC'
            ).fetchall()
            return [
                SessionSummary(
                    session_id=row['session_id'],
                    title=row['title'],
                    global_goal=row['global_goal'],
                    global_status=row['global_status'],
                    iteration=row['iteration'],
                    created_at=row['created_at'],
                    updated_at=row['updated_at'],
                    current_job=self._load_current_job(conn, row['session_id']),
                )
                for row in rows
            ]

    def get_session_state(self, session_id: str) -> SessionState:
        with self.transaction() as conn:
            session_row = conn.execute(
                'SELECT * FROM sessions WHERE session_id = ?',
                (session_id,),
            ).fetchone()
            if session_row is None:
                raise KeyError(session_id)
            tokens = self._load_tokens(conn, session_id)
            return SessionState(
                session_id=session_row['session_id'],
                title=session_row['title'],
                iteration=session_row['iteration'],
                global_status=session_row['global_status'],
                global_goal=session_row['global_goal'],
                final_answer=session_row['final_answer'],
                top_k=session_row['top_k'],
                tokens=tokens,
                current_job=self._load_current_job(conn, session_id),
                created_at=session_row['created_at'],
                updated_at=session_row['updated_at'],
            )

    def save_session_state(self, state: SessionState) -> SessionSnapshot:
        snapshot_id = str(uuid.uuid4())
        snapshot_time = utc_now()
        payload = state.model_dump(mode='json', exclude={'current_job'})
        with self.transaction() as conn:
            conn.execute(
                '''
                INSERT INTO sessions (session_id, title, global_goal, global_status, final_answer, iteration, top_k, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    title = excluded.title,
                    global_goal = excluded.global_goal,
                    global_status = excluded.global_status,
                    final_answer = excluded.final_answer,
                    iteration = excluded.iteration,
                    top_k = excluded.top_k,
                    updated_at = excluded.updated_at
                ''',
                (
                    state.session_id,
                    state.title,
                    state.global_goal,
                    state.global_status,
                    state.final_answer,
                    state.iteration,
                    state.top_k,
                    state.created_at,
                    state.updated_at,
                ),
            )
            conn.execute('DELETE FROM commits WHERE session_id = ?', (state.session_id,))
            conn.execute('DELETE FROM tokens WHERE session_id = ?', (state.session_id,))
            self._insert_tokens(conn, state)
            conn.execute(
                '''
                INSERT INTO snapshots (snapshot_id, session_id, iteration, global_status, final_answer, state_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    snapshot_id,
                    state.session_id,
                    state.iteration,
                    state.global_status,
                    state.final_answer,
                    json.dumps(payload),
                    snapshot_time,
                ),
            )
        return SessionSnapshot(
            snapshot_id=snapshot_id,
            session_id=state.session_id,
            iteration=state.iteration,
            global_status=state.global_status,
            final_answer=state.final_answer,
            created_at=snapshot_time,
        )

    def list_snapshots(self, session_id: str) -> list[SessionSnapshot]:
        with self.transaction() as conn:
            rows = conn.execute(
                'SELECT snapshot_id, session_id, iteration, global_status, final_answer, created_at FROM snapshots WHERE session_id = ? ORDER BY created_at DESC',
                (session_id,),
            ).fetchall()
            return [SessionSnapshot(**dict(row)) for row in rows]

    def restore_snapshot(self, session_id: str, snapshot_id: str) -> SessionState:
        with self.transaction() as conn:
            row = conn.execute(
                'SELECT state_json FROM snapshots WHERE session_id = ? AND snapshot_id = ?',
                (session_id, snapshot_id),
            ).fetchone()
        if row is None:
            raise KeyError(snapshot_id)
        payload = json.loads(row['state_json'])
        restored = SessionState.model_validate(payload)
        restored.updated_at = utc_now()
        restored.current_job = None
        self.save_session_state(restored)
        return self.get_session_state(session_id)

    def create_job(self, session_id: str, job_type: str, progress_total: int = 0) -> SessionJob:
        job = SessionJob(
            job_id=str(uuid.uuid4()),
            session_id=session_id,
            job_type=job_type,
            status='QUEUED',
            progress_total=progress_total,
        )
        with self.transaction() as conn:
            conn.execute(
                '''
                INSERT INTO session_jobs (session_id, job_id, job_type, status, progress_current, progress_total, stop_requested, last_error, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (session_id, job.job_id, job.job_type, job.status, 0, progress_total, 0, None, None, None),
            )
        return job

    def get_job(self, session_id: str, job_id: str) -> SessionJob:
        with self.transaction() as conn:
            row = conn.execute(
                'SELECT * FROM session_jobs WHERE session_id = ? AND job_id = ?',
                (session_id, job_id),
            ).fetchone()
            if row is None:
                raise KeyError(job_id)
            return self._job_from_row(row)

    def get_active_job(self, session_id: str) -> Optional[SessionJob]:
        with self.transaction() as conn:
            return self._load_active_job(conn, session_id)

    def mark_job_running(self, session_id: str, job_id: str) -> SessionJob:
        with self.transaction() as conn:
            conn.execute(
                'UPDATE session_jobs SET status = ?, started_at = ? WHERE session_id = ? AND job_id = ?',
                ('RUNNING', utc_now(), session_id, job_id),
            )
        return self.get_job(session_id, job_id)

    def update_job_progress(self, session_id: str, job_id: str, current: int, total: int) -> SessionJob:
        with self.transaction() as conn:
            conn.execute(
                'UPDATE session_jobs SET progress_current = ?, progress_total = ? WHERE session_id = ? AND job_id = ?',
                (current, total, session_id, job_id),
            )
        return self.get_job(session_id, job_id)

    def request_stop(self, session_id: str, job_id: str) -> SessionJob:
        with self.transaction() as conn:
            conn.execute(
                'UPDATE session_jobs SET stop_requested = 1 WHERE session_id = ? AND job_id = ?',
                (session_id, job_id),
            )
        return self.get_job(session_id, job_id)

    def mark_job_completed(self, session_id: str, job_id: str) -> SessionJob:
        return self._finish_job(session_id, job_id, 'COMPLETED', None)

    def mark_job_stopped(self, session_id: str, job_id: str) -> SessionJob:
        return self._finish_job(session_id, job_id, 'STOPPED', None)

    def mark_job_failed(self, session_id: str, job_id: str, error: str) -> SessionJob:
        return self._finish_job(session_id, job_id, 'FAILED', error)

    def mark_stale_jobs_failed(self) -> None:
        with self.transaction() as conn:
            conn.execute(
                "UPDATE session_jobs SET status = 'FAILED', last_error = ?, finished_at = ? WHERE status IN ('QUEUED', 'RUNNING')",
                ('Server restarted before job completion.', utc_now()),
            )

    def _finish_job(self, session_id: str, job_id: str, status: str, error: Optional[str]) -> SessionJob:
        with self.transaction() as conn:
            conn.execute(
                'UPDATE session_jobs SET status = ?, last_error = ?, finished_at = ? WHERE session_id = ? AND job_id = ?',
                (status, error, utc_now(), session_id, job_id),
            )
        return self.get_job(session_id, job_id)

    def _initialize(self) -> None:
        with self.transaction() as conn:
            conn.executescript(
                '''
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    global_goal TEXT NOT NULL,
                    global_status TEXT NOT NULL,
                    final_answer TEXT,
                    iteration INTEGER NOT NULL,
                    top_k INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS session_jobs (
                    session_id TEXT NOT NULL,
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress_current INTEGER NOT NULL,
                    progress_total INTEGER NOT NULL,
                    stop_requested INTEGER NOT NULL,
                    last_error TEXT,
                    started_at TEXT,
                    finished_at TEXT,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS tokens (
                    token_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    parent_id TEXT,
                    status TEXT NOT NULL,
                    is_reference INTEGER NOT NULL,
                    task_definition TEXT NOT NULL,
                    current_summary TEXT NOT NULL,
                    recent_commits_summary_json TEXT NOT NULL,
                    full_task_description TEXT NOT NULL,
                    current_result TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS commits (
                    commit_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    token_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    author TEXT NOT NULL,
                    action TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    diff_details TEXT NOT NULL,
                    result_snapshot TEXT NOT NULL,
                    source_token_id TEXT,
                    source_commit_id TEXT,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
                    FOREIGN KEY(token_id) REFERENCES tokens(token_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    iteration INTEGER NOT NULL,
                    global_status TEXT NOT NULL,
                    final_answer TEXT,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                '''
            )

    def _insert_tokens(self, conn: sqlite3.Connection, state: SessionState) -> None:
        now = state.updated_at
        for token in state.tokens.values():
            conn.execute(
                '''
                INSERT INTO tokens (token_id, session_id, parent_id, status, is_reference, task_definition, current_summary, recent_commits_summary_json, full_task_description, current_result, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    token.token_id,
                    state.session_id,
                    token.parent_id,
                    token.status,
                    int(token.is_reference),
                    token.core.task_definition,
                    token.core.current_summary,
                    json.dumps(token.core.recent_commits_summary),
                    token.detail.full_task_description,
                    token.detail.current_result,
                    state.created_at,
                    now,
                ),
            )
            for commit in token.detail.commit_history:
                conn.execute(
                    '''
                    INSERT INTO commits (commit_id, session_id, token_id, timestamp, author, action, summary, diff_details, result_snapshot, source_token_id, source_commit_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''',
                    (
                        commit.commit_id,
                        state.session_id,
                        token.token_id,
                        commit.timestamp,
                        commit.author,
                        commit.action,
                        commit.summary,
                        commit.diff_details,
                        commit.result_snapshot,
                        commit.source_token_id,
                        commit.source_commit_id,
                    ),
                )

    def _load_tokens(self, conn: sqlite3.Connection, session_id: str) -> dict[str, TokenEmbedding]:
        token_rows = conn.execute(
            'SELECT * FROM tokens WHERE session_id = ? ORDER BY updated_at, token_id',
            (session_id,),
        ).fetchall()
        commit_rows = conn.execute(
            'SELECT * FROM commits WHERE session_id = ? ORDER BY timestamp, commit_id',
            (session_id,),
        ).fetchall()
        commits_by_token: dict[str, list[Commit]] = {}
        for row in commit_rows:
            commits_by_token.setdefault(row['token_id'], []).append(
                Commit(
                    commit_id=row['commit_id'],
                    timestamp=row['timestamp'],
                    author=row['author'],
                    action=row['action'],
                    summary=row['summary'],
                    diff_details=row['diff_details'],
                    result_snapshot=row['result_snapshot'],
                    source_token_id=row['source_token_id'],
                    source_commit_id=row['source_commit_id'],
                )
            )
        tokens: dict[str, TokenEmbedding] = {}
        for row in token_rows:
            tokens[row['token_id']] = TokenEmbedding(
                token_id=row['token_id'],
                parent_id=row['parent_id'],
                status=row['status'],
                is_reference=bool(row['is_reference']),
                core={
                    'task_definition': row['task_definition'],
                    'current_summary': row['current_summary'],
                    'recent_commits_summary': json.loads(row['recent_commits_summary_json']),
                },
                detail={
                    'full_task_description': row['full_task_description'],
                    'commit_history': commits_by_token.get(row['token_id'], []),
                    'current_result': row['current_result'],
                },
            )
        return tokens

    def _load_active_job(self, conn: sqlite3.Connection, session_id: str) -> Optional[SessionJob]:
        row = conn.execute(
            "SELECT * FROM session_jobs WHERE session_id = ? AND status IN ('QUEUED', 'RUNNING') ORDER BY rowid DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        return self._job_from_row(row)

    def _load_current_job(self, conn: sqlite3.Connection, session_id: str) -> Optional[SessionJob]:
        active = self._load_active_job(conn, session_id)
        if active is not None:
            return active
        row = conn.execute(
            'SELECT * FROM session_jobs WHERE session_id = ? ORDER BY rowid DESC LIMIT 1',
            (session_id,),
        ).fetchone()
        return None if row is None else self._job_from_row(row)

    def _job_from_row(self, row: sqlite3.Row) -> SessionJob:
        return SessionJob(
            job_id=row['job_id'],
            session_id=row['session_id'],
            job_type=row['job_type'],
            status=row['status'],
            progress_current=row['progress_current'],
            progress_total=row['progress_total'],
            stop_requested=bool(row['stop_requested']),
            last_error=row['last_error'],
            started_at=row['started_at'],
            finished_at=row['finished_at'],
        )
