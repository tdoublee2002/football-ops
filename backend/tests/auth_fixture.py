import time

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

ADMIN = "00000000-0000-4000-8000-000000000001"
PLAYER = "00000000-0000-4000-8000-000000000002"
PRIVATE = ec.generate_private_key(ec.SECP256R1())


def token(issuer, subject=PLAYER, *, key=PRIVATE, kid="fixture", **overrides):
    claims = dict(
        iss=issuer + "/auth/v1",
        aud="authenticated",
        sub=subject,
        exp=int(time.time()) + 600,
        role="authenticated",
        app_metadata={"provider": "facebook"},
        user_metadata={"full_name": "Player", "role": "ADMIN"},
    )
    claims.update(overrides)
    signed = jwt.encode(claims, key, algorithm="ES256", headers={"kid": kid})
    return {"Authorization": "Bearer " + signed}
