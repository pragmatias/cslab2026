# Image of the MCP Cube server (profile mcp-cube) and of its test runner (same dependency set).
# requirements.txt is the lock file: uv pip compile requirements.in --python-version 3.12
#   --python-platform x86_64-unknown-linux-gnu --generate-hashes
FROM python:3.12.16-slim
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt
WORKDIR /lab
