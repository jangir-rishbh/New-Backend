import json
from django.db import models

class UniversalListField(models.Field):
    """
    Dual-database list field that works seamlessly on BOTH PostgreSQL (native ARRAY text[])
    and SQLite (JSON string in TEXT).

    - On PostgreSQL: psycopg2 adapts Python lists directly to PostgreSQL text[] arrays without jsonb casting.
    - On SQLite: values are stored as JSON strings in TEXT and deserialized to Python lists.
    - Drop-in replacement for django.contrib.postgres.fields.ArrayField.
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

    def db_type(self, connection):
        if getattr(connection, "vendor", "") == "postgresql":
            return "text[]"
        return "text"

    def from_db_value(self, value, expression, connection):
        if value is None:
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, (tuple, set)):
            return list(value)
        if isinstance(value, str):
            val_trimmed = value.strip()
            if not val_trimmed or val_trimmed == "[]":
                return []
            if val_trimmed.startswith("{") and val_trimmed.endswith("}"):
                inner = val_trimmed[1:-1].strip()
                if not inner:
                    return []
                return [item.strip().strip('"') for item in inner.split(",") if item.strip()]
            if val_trimmed.startswith("[") and val_trimmed.endswith("]"):
                try:
                    parsed = json.loads(val_trimmed)
                    if isinstance(parsed, list):
                        return parsed
                except Exception:
                    pass
            return [val_trimmed]
        return [value]

    def to_python(self, value):
        return self.from_db_value(value, None, None)

    def get_db_converters(self, connection):
        converters = super().get_db_converters(connection)
        converters.append(self.from_db_value)
        return converters

    def get_prep_value(self, value):
        if value is None:
            return None
        if isinstance(value, (list, tuple, set)):
            return list(value)
        return self.to_python(value)

    def get_db_prep_value(self, value, connection, prepared=False):
        if not prepared:
            value = self.get_prep_value(value)
        if value is None:
            return None
        connection_vendor = getattr(connection, "vendor", "")
        if connection_vendor == "sqlite":
            if isinstance(value, (list, tuple, set)):
                return json.dumps(list(value))
            return json.dumps(value) if not isinstance(value, str) else value
        # PostgreSQL: return pure list for psycopg2 to adapt to text[]
        if isinstance(value, (list, tuple, set)):
            return list(value)
        return value

    def get_db_prep_save(self, value, connection):
        return self.get_db_prep_value(value, connection)
