# ==============================================================================
# File: database.py
# Description: Firestore database layer for the Time Entry System.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Includes JSON-based local persistence for development mode.
# ==============================================================================

import os
import json
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from google.cloud import firestore
from fastapi import HTTPException

LOCAL_TESTING: bool = os.getenv("LOCAL_TESTING", "false").lower() == "true"
LOCAL_STORAGE_FILE: str = "local_db.json"

class MockDoc:
    """
    Mock Firestore Document object for local testing.
    """
    def __init__(self, data: Dict[str, Any], doc_id: str):
        """
        Initialize MockDoc with data and id.
        """
        self._data = data
        self.id = doc_id

    def to_dict(self) -> Dict[str, Any]:
        """
        Return the document data as a dictionary.
        """
        return self._data

class MockQuery:
    """
    Mock Firestore Query object for local testing.
    """
    def __init__(self, data: List[Dict[str, Any]]):
        """
        Initialize MockQuery with a list of data.
        """
        self.data = data

    def order_by(self, field: str, direction: Any = None) -> 'MockQuery':
        """
        Sort the query results.
        """
        try:
            self.data.sort(key=lambda x: x.get(field, ""), reverse=(direction == firestore.Query.DESCENDING))
        except Exception:
            pass
        return self

    def limit(self, *args: Any, **kwargs: Any) -> 'MockQuery':
        """
        Limit results (currently no-op for mock).
        """
        return self

    def where(self, field: str, op: str, value: Any) -> 'MockQuery':
        """
        Filter results based on conditions.
        """
        def get_val(d: Dict[str, Any]) -> Any:
            v = d.get(field)
            if isinstance(v, date) and not isinstance(v, datetime):
                return datetime.combine(v, datetime.min.time())
            if isinstance(v, str):
                try:
                    return datetime.fromisoformat(v)
                except Exception:
                    pass
            return v
        
        compare_value = value
        if isinstance(value, date) and not isinstance(value, datetime):
            compare_value = datetime.combine(value, datetime.min.time())
        
        if op == "==":
            self.data = [d for d in self.data if get_val(d) == compare_value]
        elif op == ">=":
            self.data = [d for d in self.data if get_val(d) >= compare_value]
        elif op == "<":
            self.data = [d for d in self.data if get_val(d) < compare_value]
        elif op == "<=":
            self.data = [d for d in self.data if get_val(d) <= compare_value]
        return self

    def stream(self) -> List[MockDoc]:
        """
        Return a list of MockDoc objects.
        """
        return [MockDoc(d, d.get('id', f"mock_{i}")) for i, d in enumerate(self.data)]

class MockCollection:
    """
    Mock Firestore Collection object for local testing.
    """
    def __init__(self, name: str, parent_db: 'Database'):
        """
        Initialize MockCollection with name and parent database.
        """
        self.name = name
        self.parent_db = parent_db
        self.storage: List[Dict[str, Any]] = []

    def document(self, doc_id: Optional[str] = None) -> Any:
        """
        Return a mock document reference.
        """
        class Ref:
            def __init__(self, coll: 'MockCollection', d_id: Optional[str]):
                self.coll = coll
                self.id = d_id or f"{coll.name}_{datetime.now().timestamp()}"
            
            def set(self, data: Dict[str, Any]) -> None:
                data_copy = {**data}
                # Convert dates to strings for JSON
                for k, v in data_copy.items():
                    if isinstance(v, (datetime, date)):
                        data_copy[k] = v.isoformat()
                
                for i, existing in enumerate(self.coll.storage):
                    if existing.get('id') == self.id:
                        self.coll.storage[i] = {**data_copy, 'id': self.id}
                        self.coll.parent_db._save_to_disk()
                        return
                self.coll.storage.append({**data_copy, 'id': self.id})
                self.coll.parent_db._save_to_disk()

            def get(self) -> MockDoc:
                for d in self.coll.storage:
                    if d.get('id') == self.id:
                        return MockDoc(d, self.id)
                raise HTTPException(status_code=404, detail="Not found")

            def delete(self) -> None:
                self.coll.storage = [d for d in self.coll.storage if d.get('id') != self.id]
                self.coll.parent_db._save_to_disk()
        
        return Ref(self, doc_id)

    def where(self, field: str, op: str, value: Any) -> MockQuery:
        """
        Perform a query on the collection.
        """
        return MockQuery(list(self.storage)).where(field, op, value)

    def order_by(self, field: str, direction: Any = None) -> MockQuery:
        """
        Sort results in the collection.
        """
        return MockQuery(list(self.storage)).order_by(field, direction)

    def stream(self) -> List[MockDoc]:
        """
        Stream documents from the collection.
        """
        return [MockDoc(d, d.get('id', "")) for d in self.storage]

class MockBatch:
    """
    Mock Firestore Batch object for local testing.
    """
    def __init__(self, db: 'Database'):
        self.db = db
        self.ops = []

    def set(self, ref: Any, data: Dict[str, Any]) -> None:
        self.ops.append(('set', ref, data))

    def delete(self, ref: Any) -> None:
        self.ops.append(('delete', ref))

    def commit(self) -> None:
        for op in self.ops:
            if op[0] == 'set':
                op[1].set(op[2])
            elif op[0] == 'delete':
                op[1].delete()
        self.ops = []

class Database:
    """
    Database abstraction layer for Firestore or Local storage.
    """
    def __init__(self):
        """
        Initialize the database connection or mock environment.
        """
        if LOCAL_TESTING:
            self.db = None
            self.collections = {
                "time_entries": MockCollection("time_entries", self),
                "companies": MockCollection("companies", self),
                "projects": MockCollection("projects", self),
                "user_assignments": MockCollection("user_assignments", self),
                "timesheet_status": MockCollection("timesheet_status", self),
                "timesheet_history": MockCollection("timesheet_history", self)
            }
            self._load_from_disk()
        else:
            self.db = firestore.Client()
            self.collections = {}

    def batch(self) -> Any:
        """
        Return a write batch.
        """
        if LOCAL_TESTING:
            return MockBatch(self)
        return self.db.batch()

    def _load_from_disk(self) -> None:
        """
        Load data from local JSON file.
        """
        if os.path.exists(LOCAL_STORAGE_FILE):
            try:
                with open(LOCAL_STORAGE_FILE, "r") as f:
                    data = json.load(f)
                    for key, items in data.items():
                        if key in self.collections:
                            self.collections[key].storage = items
                print(f"Local database loaded from {LOCAL_STORAGE_FILE}")
            except Exception as e:
                print(f"Disk Load Error: {e}")
                self._load_mock_data()
        else:
            self._load_mock_data()

    def _save_to_disk(self) -> None:
        """
        Save data to local JSON file.
        """
        if not LOCAL_TESTING:
            return
        data = {k: v.storage for k, v in self.collections.items()}
        try:
            with open(LOCAL_STORAGE_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Disk Save Error: {e}")

    def _load_mock_data(self) -> None:
        """
        Load initial lookup data into the mock database.
        """
        try:
            lookup_file = "imported_lookups.json"
            if os.path.exists(lookup_file):
                with open(lookup_file, "r") as f:
                    lookups = json.load(f)
                    for c in lookups.get("companies", []):
                        self.collections["companies"].storage.append(c)
                    for p in lookups.get("projects", []):
                        if 'id' not in p:
                            p['id'] = p['name'].lower().replace(' ', '_')
                        p['company_id'] = p['company'].lower()
                        self.collections["projects"].storage.append(p)
                self._save_to_disk()
        except Exception as e:
            print(f"Initial Import Warning: {e}")

    def collection(self, name: str) -> Any:
        """
        Access a Firestore collection or its mock.
        """
        if LOCAL_TESTING:
            return self.collections[name]
        return self.db.collection(name)

db_instance = Database()
