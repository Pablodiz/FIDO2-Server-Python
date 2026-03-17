import fastapi
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Any, Optional

RP_NAME = 'FIDO2 Basic Server'
RP_ID = 'fido2.pablodizdlc.eu'
ORIGIN = 'https://fido2.pablodizdlc.eu'

app = fastapi.FastAPI()

# Serve static files for .well-known
import os
static_dir = os.path.join(os.path.dirname(__file__), 'public')
if os.path.exists(static_dir):
    app.mount('/public', StaticFiles(directory=static_dir), name='public')
    # Also mount .well-known at root for Android app verification
    app.mount('/.well-known', StaticFiles(directory=os.path.join(static_dir, '.well-known')), name='well-known')

class RegisterStartRequest(BaseModel):
    username: str

class RegisterFinishRequest(BaseModel):
    username: str
    credential: dict

class AuthenticateStartRequest(BaseModel):
    username: Optional[str] = None

class AuthenticateFinishRequest(BaseModel):
    username: str
    credential: dict

@app.post("/register/start")
async def api_registration_start(request: RegisterStartRequest):
    from registration import registration_start
    return registration_start(username=request.username)

@app.post("/register/finish")
async def api_registration_finish(request: RegisterFinishRequest):
    from registration import registration_finish
    return registration_finish(username=request.username, credential=request.credential)

@app.post("/authenticate/start")
async def api_authentication_start(request: AuthenticateStartRequest):
    from authentication import authentication_start
    return authentication_start(username=request.username)

@app.post("/authenticate/finish")
async def api_authentication_finish(request: AuthenticateFinishRequest):
    from authentication import authentication_finish
    return authentication_finish(username=request.username, credential=request.credential)
