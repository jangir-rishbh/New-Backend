import json
from django.db import models, connection

class UniversalListField(models.JSONField):
    """
    Dual-database list field that works seamlessly on BOTH PostgreSQL (native ARRAY or JSONB)
    and SQLite (JSON string in TEXT).

    - On PostgreSQL: psycopg2 deserializes native arrays to Python lists; from_db_value safely preserves them.
    - On SQLite: values are stored as JSON strings; from_db_value deserializes them into Python lists.
    - Accepts `base_field` argument so it is a drop-in replacement for django.contrib.postgres.fields.ArrayField.
    """
    def __init__(self, base_field=None, **kwargs):
        self.base_field = base_field
        kwargs.setdefault("default", list)
        kwargs.setdefault("blank", True)
        super().__init__(**kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.base_field is not None:
            kwargs["base_field"] = self.base_field
        return name, path, args, kwargs

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        if isinstance(value, (list, dict)):
            return value
        if isinstance(value, str):
            val_trimmed = value.strip()
            # Handle PostgreSQL curly brace array formatting '{item1,item2}' if fetched raw
            if val_trimmed.startswith("{") and val_trimmed.endswith("}"):
                inner = val_trimmed[1:-1].strip()
                if not inner:
                    return []
                return [item.strip().strip('"') for item in inner.split(",")]
            try:
                return json.loads(value, cls=self.decoder)
            except Exception:
                return [value] if value else []
        return value

    def to_python(self, value):
        if isinstance(value, (list, dict)) or value is None:
            return value
        if isinstance(value, str):
            try:
                return json.loads(value, cls=self.decoder)
            except Exception:
                return [value]
        return value

    def get_prep_value(self, value):
        if value is None:
            return None
        connection_vendor = getattr(connection, "vendor", "")
        if connection_vendor == "sqlite":
            return json.dumps(value, cls=self.encoder)
        if isinstance(value, list):
            return value
        return super().get_prep_value(value)

