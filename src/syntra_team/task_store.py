"""Persistent task tracking and human-reviewed shared knowledge."""
import json
import sqlite3
from uuid import uuid4
from .memory import DEFAULT_DB, utc_now, _timestamp

STATUSES = {"pending", "in_progress", "blocked", "completed", "cancelled"}

class TaskStore:
    def __init__(self, db_path=None):
        self.db_path = db_path or DEFAULT_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS shared_notes (
              id TEXT PRIMARY KEY, note TEXT NOT NULL, created_at TEXT NOT NULL, created_by TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS task_plans(id TEXT PRIMARY KEY, goal TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tracked_tasks(
              id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, source_task_id TEXT NOT NULL,
              title TEXT NOT NULL, agent TEXT NOT NULL, description TEXT NOT NULL,
              priority TEXT NOT NULL, depends_on TEXT NOT NULL, status TEXT NOT NULL,
              updated_at TEXT NOT NULL, updated_by TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_tasks_plan ON tracked_tasks(plan_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tracked_tasks(status);
            CREATE TABLE IF NOT EXISTS task_status_events(
              id TEXT PRIMARY KEY, task_id TEXT NOT NULL, old_status TEXT NOT NULL,
              new_status TEXT NOT NULL, changed_at TEXT NOT NULL, changed_by TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS knowledge_proposals(
              id TEXT PRIMARY KEY, note TEXT NOT NULL, proposed_by TEXT NOT NULL,
              proposed_at TEXT NOT NULL, status TEXT NOT NULL, reviewed_by TEXT,
              reviewed_at TEXT, decision_note TEXT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _task(row):
        item = dict(row)
        item["depends_on"] = json.loads(item["depends_on"])
        return item

    def create_plan(self, plan):
        plan_id, now = str(uuid4()), _timestamp(utc_now())
        ids = {task.task_id: str(uuid4()) for task in plan.tasks}
        with self._db() as db:
            db.execute("INSERT INTO task_plans VALUES(?,?,?)", (plan_id, plan.goal, now))
            for task in plan.tasks:
                db.execute("""INSERT INTO tracked_tasks VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (
                    ids[task.task_id], plan_id, task.task_id, task.title, task.agent,
                    task.description, task.priority,
                    json.dumps([ids[x] for x in task.depends_on]), "pending", now, "system"))
        return self.get_plan(plan_id)

    def get_plan(self, plan_id):
        with self._db() as db:
            plan = db.execute("SELECT * FROM task_plans WHERE id=?", (plan_id,)).fetchone()
            if not plan: return None
            tasks = db.execute("SELECT * FROM tracked_tasks WHERE plan_id=? ORDER BY rowid", (plan_id,)).fetchall()
        return {**dict(plan), "tasks": [self._task(x) for x in tasks]}

    def list_tasks(self, status=None, plan_id=None, limit=100):
        if status and status not in STATUSES: raise ValueError("Unknown task status.")
        sql, args = "SELECT * FROM tracked_tasks WHERE 1=1", []
        if status: sql += " AND status=?"; args.append(status)
        if plan_id: sql += " AND plan_id=?"; args.append(plan_id)
        sql += " ORDER BY updated_at DESC LIMIT ?"; args.append(max(1, min(limit, 500)))
        with self._db() as db: rows = db.execute(sql, args).fetchall()
        return [self._task(x) for x in rows]

    def update_status(self, task_id, status, approved_by):
        if status not in STATUSES: raise ValueError("Unknown task status.")
        reviewer = approved_by.strip()
        if not reviewer: raise ValueError("Human reviewer is required.")
        allowed = {"pending":{"in_progress","blocked","cancelled"},
                   "in_progress":{"blocked","completed","cancelled"},
                   "blocked":{"pending","in_progress","cancelled"},
                   "completed":set(),"cancelled":set()}
        with self._db() as db:
            row = db.execute("SELECT * FROM tracked_tasks WHERE id=?", (task_id,)).fetchone()
            if not row: return None
            old = row["status"]
            if status == old: return self._task(row)
            if status not in allowed[old]: raise ValueError(f"Transition from {old} to {status} is not allowed.")
            if status == "completed":
                deps = json.loads(row["depends_on"])
                for dep in deps:
                    state = db.execute("SELECT status FROM tracked_tasks WHERE id=?", (dep,)).fetchone()
                    if not state or state["status"] != "completed":
                        raise ValueError("All dependencies must be completed first.")
            now = _timestamp(utc_now())
            db.execute("UPDATE tracked_tasks SET status=?,updated_at=?,updated_by=? WHERE id=?",
                       (status, now, reviewer[:80], task_id))
            db.execute("INSERT INTO task_status_events VALUES(?,?,?,?,?,?)",
                       (str(uuid4()), task_id, old, status, now, reviewer[:80]))
            updated = db.execute("SELECT * FROM tracked_tasks WHERE id=?", (task_id,)).fetchone()
        return self._task(updated)

    def propose_knowledge(self, note, proposed_by):
        note, author = note.strip(), proposed_by.strip()
        if not note or len(note)>2000 or not author: raise ValueError("Valid note and proposer are required.")
        item = {"id":str(uuid4()),"note":note,"proposed_by":author[:80],
                "proposed_at":_timestamp(utc_now()),"status":"pending"}
        with self._db() as db:
            db.execute("INSERT INTO knowledge_proposals(id,note,proposed_by,proposed_at,status) VALUES(?,?,?,?,?)",
                       (item["id"],item["note"],item["proposed_by"],item["proposed_at"],item["status"]))
        return item

    def review_knowledge(self, proposal_id, decision, reviewed_by, decision_note=""):
        reviewer = reviewed_by.strip()
        if decision not in {"approved","rejected"} or not reviewer:
            raise ValueError("Valid decision and human reviewer are required.")
        with self._db() as db:
            row = db.execute("SELECT * FROM knowledge_proposals WHERE id=?", (proposal_id,)).fetchone()
            if not row: return None
            if row["status"] != "pending": raise ValueError("Proposal has already been reviewed.")
            now = _timestamp(utc_now())
            db.execute("UPDATE knowledge_proposals SET status=?,reviewed_by=?,reviewed_at=?,decision_note=? WHERE id=?",
                       (decision,reviewer[:80],now,decision_note[:500],proposal_id))
            if decision == "approved":
                db.execute("INSERT INTO shared_notes VALUES(?,?,?,?)",
                           (str(uuid4()),row["note"],now,f"approved:{reviewer}"[:80]))
            return dict(db.execute("SELECT * FROM knowledge_proposals WHERE id=?", (proposal_id,)).fetchone())

    def list_knowledge(self, status=None, limit=100):
        if status not in {None,"pending","approved","rejected"}: raise ValueError("Unknown proposal status.")
        sql="SELECT * FROM knowledge_proposals"; args=[]
        if status: sql+=" WHERE status=?"; args.append(status)
        sql+=" ORDER BY proposed_at DESC LIMIT ?"; args.append(max(1,min(limit,500)))
        with self._db() as db: return [dict(x) for x in db.execute(sql,args).fetchall()]
