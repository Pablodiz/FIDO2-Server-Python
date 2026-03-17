from webauthn import (
    generate_registration_options,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

import base64
import json
from typing import Dict, Any

from session import session_store, user_store


def bytes_to_base64url(data: bytes) -> str:
    """Convert bytes to base64url string"""
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')


def options_to_json(options):
    # Convert all objects to dicts for JSON serialization
    return {
        "challenge": bytes_to_base64url(options.challenge),
        "rp": {
            "name": options.rp.name,
            "id": options.rp.id,
        },
        "user": {
            "id": options.user.id if isinstance(options.user.id, str) else bytes_to_base64url(options.user.id),
            "name": options.user.name,
            "displayName": options.user.display_name,
        },
        "pubKeyCredParams": [
            {
                "type": param.type,
                "alg": param.alg.value,  # Convert enum to int
            }
            for param in options.pub_key_cred_params
        ],
        "timeout": options.timeout,
        "attestation": options.attestation,
        "authenticatorSelection": {
            "residentKey": options.authenticator_selection.resident_key,
            "userVerification": options.authenticator_selection.user_verification,
        },
    }


def registration_start(username: str):
    from api import RP_NAME, RP_ID

    if not user_store.user_exists(username):
        user_store.create_user(username)

    options = generate_registration_options(
        rp_id=RP_ID,
        rp_name=RP_NAME,
        user_id=username.encode("utf-8"),
        user_name=username,
        attestation=AttestationConveyancePreference.NONE,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )
    
    session_store.set_challenge(username, options.challenge)
    
    return options_to_json(options)

def registration_finish(username: str, credential: Dict[str, Any]) -> Dict[str, Any]:
    from api import RP_ID, ORIGIN
    
    expected_challenge = session_store.get_challenge(username)
    
    if not expected_challenge:
        raise ValueError(f"No challenge found for user: {username}")
    
    if not user_store.user_exists(username):
        raise ValueError(f"User does not exist: {username}")
    
    expected_origin = ORIGIN
    
    if credential.get("response") and credential["response"].get("clientDataJSON"):
        try:
            client_data_json_b64 = credential["response"]["clientDataJSON"]
            
            # Use urlsafe_b64decode for base64url (which doesn't have padding)
            if isinstance(client_data_json_b64, str):
                # Add padding if needed
                padding = 4 - (len(client_data_json_b64) % 4)
                if padding != 4:
                    client_data_json_b64 += '=' * padding
                client_data_json = base64.urlsafe_b64decode(client_data_json_b64).decode("utf-8")
            else:
                padding = 4 - (len(client_data_json_b64) % 4)
                if padding != 4:
                    client_data_json_b64 += b'=' * padding
                client_data_json = base64.urlsafe_b64decode(client_data_json_b64).decode("utf-8")
            
            client_data = json.loads(client_data_json)
            origin_from_response = client_data.get("origin")
            
            if origin_from_response and origin_from_response.startswith("android:"):
                expected_origin = origin_from_response
        except Exception as e:
            pass
    
    try:
        verification = verify_registration_response(
            credential=credential,
            expected_challenge=expected_challenge,
            expected_origin=expected_origin,
            expected_rp_id=RP_ID,
        )
    except Exception as e:
        raise
    
    # Extract credential data from the VerifiedRegistration object
    credential_data = {
        "credentialID": verification.credential_id.hex(),
        "credentialPublicKey": verification.credential_public_key.hex(),
        "counter": verification.sign_count,
    }
    
    user_store.add_credential(username, credential_data)
    session_store.delete_challenge(username)
    
    return {"verified": True}
