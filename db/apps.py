import os
import sys
from django.apps import AppConfig

class DbConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'db'

    def ready(self):
        # Print Swagger & API startup banner when runserver starts
        if "runserver" in sys.argv:
            # Print only in active server worker process (avoids duplicate prints with StatReloader)
            if os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv:
                addr = "http://127.0.0.1:8000"
                for arg in sys.argv[2:]:
                    if not arg.startswith("-"):
                        if ":" in arg:
                            addr = f"http://{arg}"
                        elif arg.isdigit():
                            addr = f"http://127.0.0.1:{arg}"
                        break

                banner = f"""
======================================================================
  MA BABA CLOTH STORE - DJANGO API SERVER RUNNING
======================================================================
  [API Base]:      {addr}/api/
  [Swagger UI]:    {addr}/api/docs/
  [Swagger Alias]: {addr}/swagger/
  [OpenAPI JSON]:  {addr}/api/schema/
  [Redoc UI]:      {addr}/api/redoc/
  [Active DB]:     LOCAL (SQLite -> db.sqlite3) [100% Isolated]
======================================================================
"""
                print(banner)
