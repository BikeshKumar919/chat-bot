
import os
import json
import base64
import hashlib
import secrets
import urllib.request
import urllib.parse

import boto3
import jwt

from dotenv import load_dotenv
from jwt import PyJWKClient

load_dotenv()

AWS_PROFILE = os.getenv("AWS_PROFILE", "aws-personal")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-2")

COGNITO_USER_POOL_ID = os.environ["COGNITO_USER_POOL_ID"]
COGNITO_CLIENT_ID = os.environ["COGNITO_CLIENT_ID"]
COGNITO_CLIENT_SECRET_ARN = os.environ["COGNITO_CLIENT_SECRET_ARN"]

COGNITO_DOMAIN = os.environ["COGNITO_DOMAIN"].rstrip("/")
COGNITO_CALLBACK_URL = os.environ["COGNITO_CALLBACK_URL"]

COGNITO_ISSUER = (
    f"https://cognito-idp.{AWS_REGION}.amazonaws.com/"
    f"{COGNITO_USER_POOL_ID}"
)

OIDC_DISCOVERY_URL = f"{COGNITO_ISSUER}/.well-known/openid-configuration"

AWS_SESSION = boto3.Session(
    profile_name=AWS_PROFILE,
    region_name=AWS_REGION
)

SECRETS_CLIENT = AWS_SESSION.client("secretsmanager")





def get_cognito_client_secret():
    """
    Retrieve the current Cognito client secret
    from AWS Secrets Manager.
    """

    response = SECRETS_CLIENT.get_secret_value(
        SecretId=COGNITO_CLIENT_SECRET_ARN,
        VersionStage="AWSCURRENT"
    )

    secret_data = json.loads(response["SecretString"])

    if secret_data["userPoolId"] != COGNITO_USER_POOL_ID:
        raise RuntimeError("Cognito User Pool ID mismatch")

    if secret_data["userPoolClientId"] != COGNITO_CLIENT_ID:
        raise RuntimeError("Cognito App Client ID mismatch")

    return secret_data["clientSecretValue"]



def generate_pkce_pair():
    """
    Generate a PKCE code verifier and challenge.
    """

    code_verifier = secrets.token_urlsafe(64)

    challenge_bytes = hashlib.sha256(
        code_verifier.encode("ascii")
    ).digest()

    code_challenge = base64.urlsafe_b64encode(
        challenge_bytes
    ).rstrip(b"=").decode("ascii")

    return code_verifier, code_challenge



def build_login_url(state, nonce, code_challenge):
    """
    Build the Cognito hosted login URL.
    """

    params = {
        "client_id": COGNITO_CLIENT_ID,
        "response_type": "code",
        "scope": "openid email profile",
        "redirect_uri": COGNITO_CALLBACK_URL,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }

    query_string = urllib.parse.urlencode(params)

    return f"{COGNITO_DOMAIN}/oauth2/authorize?{query_string}"




def exchange_authorization_code(code, code_verifier):
    """
    Exchange the Cognito authorization code for tokens.
    """

    client_secret = get_cognito_client_secret()

    credentials = f"{COGNITO_CLIENT_ID}:{client_secret}"

    basic_auth = base64.b64encode(
        credentials.encode("utf-8")
    ).decode("ascii")

    token_url = f"{COGNITO_DOMAIN}/oauth2/token"

    payload = {
        "grant_type": "authorization_code",
        "client_id": COGNITO_CLIENT_ID,
        "code": code,
        "redirect_uri": COGNITO_CALLBACK_URL,
        "code_verifier": code_verifier
    }

    request = urllib.request.Request(
        token_url,
        data=urllib.parse.urlencode(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {basic_auth}"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as exc:
        # Do not log the response body because it may contain
        # sensitive authentication-related information.
        raise RuntimeError(
            f"Cognito token exchange failed: HTTP {exc.code}"
        ) from None





def validate_id_token(id_token, expected_nonce):
    """
    Validate Cognito's signed ID token and identity claims.
    """

    discovery_request = urllib.request.Request(
        OIDC_DISCOVERY_URL,
        headers={"Accept": "application/json"}
    )

    with urllib.request.urlopen(
        discovery_request, timeout=15
    ) as response:
        discovery = json.loads(response.read().decode("utf-8"))

    if discovery.get("issuer") != COGNITO_ISSUER:
        raise ValueError("Invalid Cognito issuer configuration")

    jwks_client = PyJWKClient(discovery["jwks_uri"])

    signing_key = jwks_client.get_signing_key_from_jwt(id_token)

    claims = jwt.decode(
        id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=COGNITO_CLIENT_ID,
        issuer=COGNITO_ISSUER,
        leeway=60,
        options={
            "require": ["exp", "iat", "iss", "aud", "sub", "nonce"]
        }
    )

    if claims.get("token_use") != "id":
        raise ValueError("Expected an ID token")

    if claims.get("nonce") != expected_nonce:
        raise ValueError("Invalid OIDC nonce")

    return claims
