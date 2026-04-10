# ==============================================================================
# File: database.py
# Description: Firestore database layer for the Time Entry System.
# Author: Roo Code / Elite Python Architect
# Version: 1.1.0
# Date: 2026-04-10
# Notes: Includes JSON-based local persistence for development mode.
# ==============================================================================

import os
import json
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from google.cloud import firestore
from fastapi import HTTPException

LOCAL_TESTING = os.getenv("LOCAL_TESTING", "false").lower() == "true"
LOCAL_STORAGE_FILE = "local_db.json"

class MockDoc:
    def __init__(self, data, doc_id):
        self._data = data
        self.id = doc_id
    def to_dict(self):
        return self._data

class MockQuery:
    def __init__(self, data):
        self.data = data
    def order_by(self, field, direction=None): 
        # Basic sorting for mock
        try:
            self.data.sort(key=lambda x: x.get(field, ""), reverse=(direction == firestore.Query.DESCENDING))
        except: pass
        return self
    def limit(self, *args, **kwargs): return self
    def where(self, field, op, value):
        def get_val(d):
            v = d.get(field)
            if isinstance(v, date) and not isinstance(v, datetime):
                return datetime.combine(v, datetime.min.time())
            if isinstance(v, str):
                try: return datetime.fromisoformat(v)
                except: pass
            return v
        compare_value = value
        if isinstance(value, date) and not isinstance(value, datetime):
            compare_value = datetime.combine(value, datetime.min.time())
        if op == "==": self.data = [d for d in self.data if get_val(d) == compare_value]
        elif op == ">=": self.data = [d for d in self.data if get_val(d) >= compare_value]
        elif op == "<": self.data = [d for d in self.data if get_val(d) < compare_value]
        elif op == "<=": self.data = [d for d in self.data if get_val(d) <= compare_value]
        return self
    def stream(self):
        return [MockDoc(d, d.get('id', f"mock_{i}")) for i, d in enumerate(self.data)]

class MockCollection:
    def __init__(self, name, parent_db):
        self.name = name
        self.parent_db = parent_db
        self.storage = []
    def document(self, doc_id=None):
        class Ref:
            def __init__(self, coll, d_id):
                self.coll = coll
                self.id = d_id or f"{coll.name}_{datetime.now().timestamp()}"
            def set(self, data):
                data_copy = {**data}
                # Convert dates to strings for JSON
                for k, v in data_copy.items():
                    if isinstance(v, (datetime, date)): data_copy[k] = v.isoformat()
                
                for i, existing in enumerate(self.coll.storage):
                    if existing.get('id') == self.id:
                        self.coll.storage[i] = {**data_copy, 'id': self.id}
                        self.coll.parent_db._save_to_disk()
                        return
                self.coll.storage.append({**data_copy, 'id': self.id})
                self.coll.parent_db._save_to_disk()
            def get(self):
                for d in self.coll.storage:
                    if d.get('id') == self.id:
                        # Convert back to date/datetime if needed for logic
                        return MockDoc(d, self.id)
                raise HTTPException(status_code=404, detail="Not found")
            def delete(self):
                self.coll.storage = [d for d in self.coll.storage if d.get('id') != self.id]
                self.coll.parent_db._save_to_disk()
        return Ref(self, doc_id)
    def where(self, field, op, value): return MockQuery(list(self.storage)).where(field, op, value)
    def order_by(self, field, direction=None): return MockQuery(list(self.storage)).order_by(field, direction)
    def stream(self): return [MockDoc(d, d.get('id')) for d in self.storage]

class Database:
    def __init__(self):
        if LOCAL_TESTING:
            self.db = None
            self.collections = {
                "time_entries": MockCollection("entries", self),
                "companies": MockCollection("companies", self),
                "projects": MockCollection("projects", self),
                "user_assignments": MockCollection("assignments", self),
                "timesheet_status": MockCollection("status", self)
            }
            self._load_from_disk()
        else:
            self.db = firestore.Client()
            self.collections = {}

    def _load_from_disk(self):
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

    def _save_to_disk(self):
        if not LOCAL_TESTING: return
        data = {k: v.storage for k, v in self.collections.items()}
        try:
            with open(LOCAL_STORAGE_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Disk Save Error: {e}")

    def _load_mock_data(self):
        try:
            with open("imported_lookups.json", "r") as f:
                lookups = json.load(f)
                for c in lookups["companies"]:
                    self.collections["companies"].storage.append(c)
                for p in lookups["projects"]:
                    if 'id' not in p: p['id'] = p['name'].lower().replace(' ', '_')
                    p['company_id'] = p['company'].lower()
                    self.collections["projects"].storage.append(p)
            self._save_to_disk()
        except Exception as e:
            print(f"Initial Import Warning: {e}")

    def collection(self, name: str):
        if LOCAL_TESTING: return self.collections[name]
        return self.db.collection(name)

db_instance = Database()
