# FIDO2-Server-Python

WebAuthn server implementing the FIDO2 protocol for passwordless authentication using public key cryptography. This is a Python port of the FIDO2-Server using FastAPI.

## Architecture

```
┌──────────────────┐
│   Docker Image   │
└────────┬─────────┘
         │
    ┌────▼──────────────┐
    │  Python FastAPI   │  (Server Layer)
    │   REST API        │
    └────┬──────────┬───┘
         │          │
    ┌────▼────┐  ┌──▼───────────────────┐
    │WebAuthn │  │ In-Memory Storage    │
    │ Library │  │ (Users & Creds)      │
    └─────────┘  └──────────────────────┘
```

## Project Structure

- **api.py** - FastAPI application and REST API endpoints
- **registration.py** - WebAuthn registration flow logic
- **authentication.py** - WebAuthn authentication flow logic
- **session.py** - In-memory storage for users, challenges, and credentials
- **public/** - Static files for `.well-known` (Digital Asset Links)
- **Dockerfile & docker-compose.yml** - Container configuration

## How FIDO2 Server Works

### Registration Flow Explained

**What does the server do during registration?**

The server's job is to:
1. Generate a **challenge** - a random value that will be part of the cryptographic signature
2. Send it to the client with registration settings
3. Receive back the client's public key and a signature proving they have the private key
4. Verify the signature is valid
5. Store the public key for future authentication

**Why use a challenge?** Each registration/authentication uses a unique challenge so responses can't be replayed. Even if someone captures your registration response, it's tied to that specific challenge and can't be used again (different challenge = invalid signature).

**Server-side process:**
1. Generate a random challenge and temporarily store it
2. Send registration options (challenge + settings) to the client
3. Client returns: signed credential + attestation + public key
4. Verify the attestation object and signature are valid
5. Verify the challenge matches what we sent
6. Store the public key associated with the username

```mermaid
sequenceDiagram
    participant Client
    participant Server
    participant Authenticator as Device<br/>(FIDO2)
    
    Client->>Server: 1. POST /register/start {username}
    Server->>Server: Generate random challenge
    Server-->>Client: Challenge + registration settings
    
    Client->>Authenticator: Create credential
    Authenticator->>Authenticator: Biometric prompt
    Authenticator->>Authenticator: Generate keypair
    Authenticator->>Authenticator: Sign challenge
    Authenticator-->>Client: Signed credential
    
    Client->>Server: 2. POST /register/finish {credential}
    Server->>Server: Verify challenge
    Server->>Server: Verify signature
    Server->>Server: Store public key
    Server-->>Client: "Registration successful"
```

### Authentication Flow Explained

**What does the server do during authentication?**

During authentication, the server:
1. Generates a new **challenge** (different from registration)
2. Sends it along with allowed credentials for that user
3. Receives the client's signed response
4. Verifies the signature using the stored public key
5. Checks the counter (to detect cloned authenticators)
6. Authenticates the user

**Why a new challenge each time?** The challenge ensures that authentication is "fresh" - the signature is tied to this specific moment and can't be replayed from a previous authentication. Even if an attacker captures a successful authentication response, they can't use it again without the exact same challenge.

**The key difference from registration:** No new keys are created. The client simply proves it still has the same private key by signing the new challenge with it.

**Server-side process:**
1. Lookup the user in the database
2. Generate a new random challenge
3. Send challenge + list of allowed credentials to the client
4. Client returns: signed challenge using stored private key
5. Verify the signature matches the stored public key
6. Verify the challenge matches what we sent
7. Check counter hasn't decreased (signs of cloning)
8. Increment counter and authenticate the user

```mermaid
sequenceDiagram
    participant Client
    participant Server
    participant Authenticator as Device<br/>(FIDO2)
    
    Client->>Server: 1. POST /authenticate/start {username}
    Server->>Server: Generate random challenge
    Server->>Server: Lookup user's public key
    Server-->>Client: Challenge + allowed credentials
    
    Client->>Authenticator: Get credential
    Authenticator->>Authenticator: Biometric prompt
    Authenticator->>Authenticator: Sign challenge
    Authenticator-->>Client: Signed response
    
    Client->>Server: 2. POST /authenticate/finish {signed response}
    Server->>Server: Verify challenge
    Server->>Server: Verify signature with public key
    Server->>Server: Check counter (anti-cloning)
    Server-->>Client: "Authentication successful"
```

## Running the Server

### Using Docker (Recommended)

The server is configured to run inside Docker:

```bash
docker-compose up
```

This will:
1. Build the Python server image
2. Expose it on port `8000` (which you can expose via Cloudflare tunnel, e.g. `https://fido2.pablodizdlc.eu`)
3. Store data in memory (resets on restart)

### Without Docker

```bash
pip install -r requirements.txt
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

The server will listen on port 8000 (not HTTPS - development only).

## API Endpoints

### Registration

```
POST /register/start
```
Client sends: `{ "username": "john" }`

Server responds: 
```json
{
  "challenge": "random_base64_string",
  "rp": { "name": "FIDO2 Server", "id": "fido2.pablodizdlc.eu" },
  "user": { "id": "user_id_base64", "name": "john" },
  "pubKeyCredParams": [{ "type": "public-key", "alg": -7 }]
}
```

```
POST /register/finish
```
Client sends: `{ "username": "john", "credential": {...attestation response...} }`

Server responds with credential details on success.

### Authentication

```
POST /authenticate/start
```
Client sends: `{ "username": "john" }`

Server responds:
```json
{
  "challenge": "random_base64_string",
  "rpId": "fido2.pablodizdlc.eu",
  "allowCredentials": [{ "type": "public-key", "id": "credential_id_base64" }]
}
```

```
POST /authenticate/finish
```
Client sends: `{ "username": "john", "credential": {...assertion response...} }`

Server responds with authentication success.

## Deployment for Production

**IMPORTANT: FIDO2 requires HTTPS with a valid certificate.** Browsers and mobile apps will reject:
- HTTP (unencrypted)
- Self-signed certificates
- Invalid domain certificates

This is a security feature - FIDO2 binds credentials to your domain name using the certificate. If credentials were accessible over HTTP, attackers could intercept and steal them.

### Option 1: Using Cloudflare Tunnel (Recommended for Quick Setup)

Cloudflare provides a free tunnel service that gives you HTTPS automatically:

1. Install `cloudflared`: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/
2. Configure your tunnel to point to localhost:8000.

### Option 2: Using a Standard HTTPS Certificate

Use Let's Encrypt (free) or purchase a certificate, then run uvicorn with SSL:

```bash
uvicorn api:app --host 0.0.0.0 --port 443 --ssl-keyfile /path/to/private.key --ssl-certfile /path/to/certificate.crt
```

Or just use a reverse proxy (Nginx/Caddy) in front of the application to handle SSL termination.

### Changing the Domain Configuration

Your server is configured with a hardcoded domain. Change it in `api.py`:

```python
# Find these lines in api.py and update them:
RP_NAME = 'FIDO2 Basic Server'
RP_ID = 'fido2.pablodizdlc.eu'
ORIGIN = 'https://fido2.pablodizdlc.eu'
```

The `RP_ID` must match the domain the clients connect to. For example:
- If you access via `https://auth.mycompany.com`, set `RP_ID = 'auth.mycompany.com'`
- If you access via `https://mycompany.com`, set `RP_ID = 'mycompany.com'`

After changing the domain, all clients (like the Android app) must reconnect to the new URL.