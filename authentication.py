from webauthn import (
    generate_authentication_options,
    verify_authentication_response,
    options_to_json,
    base64url_to_bytes,
)
from webauthn.helpers.structs import (
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
)


import base64
import json
from typing import Dict, Any

from session import session_store, user_store

def options_to_json(options):
    # Convert all objects to dicts for JSON serialization
    return {
        "challenge": base64.urlsafe_b64encode(options.challenge).rstrip(b'=').decode('utf-8'),
        "rpId": options.rp_id,
        "allowCredentials": [
            {
                "type": cred.type,
                "id": base64.urlsafe_b64encode(cred.id).rstrip(b'=').decode('utf-8'),
            }
            for cred in options.allow_credentials
        ],
        "timeout": options.timeout,
        "userVerification": options.user_verification,
    }

def authentication_start(username: str = None):
    from api import RP_ID
    options = generate_authentication_options(
        rp_id=RP_ID,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    session_store.set_challenge(username, options.challenge)
    return options_to_json(options)

def authentication_finish(username: str, credential: Dict[str, Any]):
    from api import RP_ID

    expected_challenge = session_store.get_challenge(username)
    expected_challenge = session_store.get_challenge(username)
    
    if not expected_challenge:
        raise ValueError(f"No challenge found for user: {username}")
    
    if not user_store.user_exists(username):
        raise ValueError(f"User does not exist: {username}")

    try:
        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=expected_challenge,
            expected_rp_id=RP_ID,
            require_user_verification=True,
        )
        session_store.set_authenticated(username, True)
        return {"status": "ok"}
    except Exception as e:
        return {"status": "failed", "error": str(e)}