FROM python:3.12-slim

WORKDIR /app
COPY scripts/audit_ui_slop.py /app/scripts/audit_ui_slop.py
COPY scripts/mcp_server.py /app/scripts/mcp_server.py
COPY LICENSE /app/LICENSE

ENTRYPOINT ["python3", "/app/scripts/mcp_server.py"]
