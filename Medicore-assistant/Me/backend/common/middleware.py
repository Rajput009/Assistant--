from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import json, time
import logging

logger = logging.getLogger("audit")
logger.setLevel(logging.INFO)

class AuditLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration_ms = int((time.time() - start) * 1000)

        log = {
            "path": request.url.path,
            "method": request.method,
            "status": response.status_code,
            "dur_ms": duration_ms
        }

        # structured JSON log for better monitoring
        logger.info(json.dumps(log))

        return response
