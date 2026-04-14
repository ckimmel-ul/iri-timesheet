# ==============================================================================
# File: api/core/database.py
# Description: Refactored Database abstraction layer for scalability.
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-14
# Notes: Centralized database connectivity and collection naming.
# ==============================================================================

import os
import json
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from google.cloud import firestore
from fastapi import HTTPException

LOCAL_TESTING: bool = os.getenv("LOCAL_TESTING", "false").lower() == "true"
LOCAL_STORAGE_FILE: str = "local_db.json"

COLLECTIONS: Dict[str, str] = {
    "entries": "time_entries",
    "companies": "companies",
    "projects": "projects",
    "assignments": "user_assignments",
    "status": "timesheet_status",
    "history": "timesheet_history",
    "balances": "user_balances"
}

class MockDoc:
    def __init__(self, data: Dict[str, Any], doc_id: str):
        self._data = data
        self.id = doc_id
    def to_dict(self) -> Dict[str, Any]: return self._data

class MockQuery:
    def __init__(self, data: List[Dict[str, Any]]):
        self.data = data
    def order_by(self, field: str, direction: Any = None) -> 'MockQuery':
        try: self.data.sort(key=lambda x: x.get(field, ""), reverse=(direction == firestore.Query.DESCENDING))
        except: pass
        return self
    def limit(self, *args: Any, **kwargs: Any) -> 'MockQuery': return self
    def where(self, field: str, op: str, value: Any) -> 'MockQuery':
        def get_val(d: Dict[str, Any]) -> Any:
            v = d.get(field)
            if isinstance(v, date) and not isinstance(v, datetime): return datetime.combine(v, datetime.min.time())
            if isinstance(v, str):
                try: return datetime.fromisoformat(v)
                except: pass
            return v
        compare_value = value
        if isinstance(value, date) and not isinstance(value, datetime): compare_value = datetime.combine(value, datetime.min.time())
        if op == "==": self.data = [d for d in self.data if get_val(d) == compare_value]
        elif op == ">=": self.data = [d for d in self.data if get_val(d) >= compare_value]
        elif op == "<": self.data = [d for d in self.data if get_val(d) < compare_value]
        elif op == "<=": self.data = [d for d in self.data if get_val(d) <= compare_value]
        elif op == "in": self.data = [d for d in self.data if get_val(d) in compare_value]
        return self
    def stream(self) -> List[MockDoc]: return [MockDoc(d, d.get('id', f"mock_{i}")) for i, d in enumerate(self.data)]

class MockCollection:
    def __init__(self, name: str, parent_db: 'Database'):
        self.name = name
        self.parent_db = parent_db
        self.storage: List[Dict[str, Any]] = []
    def document(self, doc_id: Optional[str] = None) -> Any:
        class Ref:
            def __init__(self, coll: 'MockCollection', d_id: Optional[str]):
                self.coll = coll
                self.id = d_id or f"{coll.name}_{datetime.now().timestamp()}"
            def set(self, data: Dict[str, Any]) -> None:
                data_copy = {**data}
                for k, v in data_copy.items():
                    if isinstance(v, (datetime, date)): data_copy[k] = v.isoformat()
                for i, existing in enumerate(self.coll.storage):
                    if existing.get('id') == self.id:
                        self.coll.storage[i] = {**data_copy, 'id': self.id}
                        self.coll.parent_db._save_to_disk()
                        return
                self.coll.storage.append({**data_copy, 'id': self.id})
                self.coll.parent_db._save_to_disk()
            def update(self, data: Dict[str, Any]) -> None:
                for d in self.coll.storage:
                    if d.get('id') == self.id:
                        for k, v in data.items():
                            if isinstance(v, (datetime, date)): d[k] = v.isoformat()
                            else: d[k] = v
                        self.coll.parent_db._save_to_disk()
                        return
                raise HTTPException(status_code=404, detail="Not found for update")
            def get(self) -> MockDoc:
                for d in self.coll.storage:
                    if d.get('id') == self.id: return MockDoc(d, self.id)
                raise HTTPException(status_code=404, detail="Not found")
            def delete(self) -> None:
                self.coll.storage = [d for d in self.coll.storage if d.get('id') != self.id]
                self.coll.parent_db._save_to_disk()
        return Ref(self, doc_id)
    def where(self, field: str, op: str, value: Any) -> MockQuery: return MockQuery(list(self.storage)).where(field, op, value)
    def order_by(self, field: str, direction: Any = None) -> MockQuery: return MockQuery(list(self.storage)).order_by(field, direction)
    def stream(self) -> List[MockDoc]: return [MockDoc(d, d.get('id', "")) for d in self.storage]

class MockBatch:
    def __init__(self, db: 'Database'):
        self.db = db
        self.ops = []
    def set(self, ref: Any, data: Dict[str, Any]) -> None: self.ops.append(('set', ref, data))
    def delete(self, ref: Any) -> None: self.ops.append(('delete', ref))
    def update(self, ref: Any, data: Dict[str, Any]) -> None: self.ops.append(('update', ref, data))
    def commit(self) -> None:
        for op in self.ops:
            if op[0] == 'set': op[1].set(op[2])
            elif op[0] == 'delete': op[1].delete()
            elif op[0] == 'update': op[1].update(op[2])
        self.ops = []

class Database:
    def __init__(self):
        if LOCAL_TESTING:
            self.db = None
            self.collections = {v: MockCollection(v, self) for v in COLLECTIONS.values()}
            self._load_from_disk()
            if not self.collections[COLLECTIONS["balances"]].storage:
                self.collections[COLLECTIONS["balances"]].storage.append({"id": "ckimmel", "user_id": "ckimmel", "pto_hours": 40.0, "sick_hours": 20.0})
        else:
            self.db = firestore.Client()
            self.collections = {}
    def batch(self) -> Any: return MockBatch(self) if LOCAL_TESTING else self.db.batch()
    def _load_from_disk(self) -> None:
        if os.path.exists(LOCAL_STORAGE_FILE):
            try:
                with open(LOCAL_STORAGE_FILE, "r") as f:
                    data = json.load(f)
                    for key, items in data.items():
                        if key in self.collections: self.collections[key].storage = items
            except: self._load_mock_data()
        else: self._load_mock_data()
    def _save_to_disk(self) -> None:
        if not LOCAL_TESTING: return
        data = {k: v.storage for k, v in self.collections.items()}
        try:
            with open(LOCAL_STORAGE_FILE, "w") as f: json.dump(data, f, indent=2)
        except: pass
    def _load_mock_data(self) -> None:
        try:
            lookup_file = "imported_lookups.json"
            if os.path.exists(lookup_file):
                with open(lookup_file, "r") as f:
                    lookups = json.load(f)
                    for c in lookups.get("companies", []): self.collections[COLLECTIONS["companies"]].storage.append(c)
                    for p in lookups.get("projects", []):
                        if 'id' not in p: p['id'] = p['name'].lower().replace(' ', '_')
                        p['company_id'] = p['company'].lower(); self.collections[COLLECTIONS["projects"]].storage.append(p)
                self._save_to_disk()
        except: pass
    def collection(self, name: str) -> Any: return self.collections[name] if LOCAL_TESTING else self.db.collection(name)

db_instance = Database()
