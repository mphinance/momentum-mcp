FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY mcp_server/ mcp_server/

# SSE on 0.0.0.0:8000 at /mcp/sse. Override with MCP_TRANSPORT / MCP_HOST / MCP_PORT / MCP_SSE_PATH.
ENV MCP_TRANSPORT=sse MCP_HOST=0.0.0.0 MCP_PORT=8000
EXPOSE 8000

RUN useradd --create-home --uid 1000 momentum && mkdir -p /app/data /app/charts && chown -R momentum /app
USER momentum

CMD ["python", "-m", "mcp_server.server"]
