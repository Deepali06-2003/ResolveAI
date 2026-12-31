"""Local single-process limits for ResolveAI."""
from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic
import re
from starlette.responses import JSONResponse


class Windows:
    def __init__(self):
        self.lock=Lock()
        self.entries=OrderedDict()

    def take(self,key,limit,seconds=60):
        with self.lock:
            now=monotonic()
            queue=self.entries.setdefault(key,deque())
            self.entries.move_to_end(key)
            if len(self.entries)>4096:
                self.entries.popitem(last=False)
            while queue and queue[0]<=now-seconds:
                queue.popleft()
            if len(queue)>=limit:
                return max(1,ceil(queue[0]+seconds-now))
            queue.append(now)
            return 0


limits=Windows()


class Guard:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        path=scope["path"].rstrip("/")
        peer=(scope.get("client") or ("unknown",))[0]
        if path not in ("/ready","/live","/health"):
            wait=limits.take(("api",peer),240)
            if not wait and path in ("/auth/login","/auth/register"):
                wait=limits.take(("auth",peer),20)
            if wait:
                return await JSONResponse({"detail":"Too many requests. Try again shortly."},429,
                    headers={"Retry-After":str(wait)})(scope,receive,send)
        if scope["method"] not in ("POST","PUT","PATCH","DELETE"):
            return await self.app(scope,receive,send)
        upload=bool(re.fullmatch(r"/cases/[^/]+/evidence",path))
        cap=6*1024**2 if upload else 64*1024
        lengths=[v for k,v in scope["headers"] if k==b"content-length"]
        if len(lengths)>1 or any(not v.isdigit() or len(v)>18 for v in lengths):
            return await JSONResponse({"detail":"Invalid length"},400)(scope,receive,send)
        reject=JSONResponse({"detail":"Request body too large"},413)
        if lengths and int(lengths[0])>cap:
            return await reject(scope,receive,send)
        buf=bytearray()
        while True:
            part=await receive()
            if part["type"]=="http.disconnect":
                return
            raw=part.get("body",b"")
            if len(buf)+len(raw)>cap:
                return await reject(scope,receive,send)
            buf.extend(raw)
            if not part.get("more_body"):
                break
        sent=False
        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent=True
            return {"type":"http.request","body":bytes(buf),"more_body":False}
        await self.app(scope,replay,send)
