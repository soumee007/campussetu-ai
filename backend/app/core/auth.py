from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from firebase_admin import firestore
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import DefaultCredentialsError

from backend.app.core.firebase import get_firebase_app


ALLOWED_ROLES = {
    "STUDENT",
    "FACULTY",
    "WARDEN",
    "COUNSELLOR",
    "LIBRARIAN",
    "PLACEMENT_OFFICER",
    "MAINTENANCE_OFFICER",
    "IT_SECURITY_OFFICER",
    "CAMPUS_SECURITY",
    "DEPARTMENT_OFFICER",
    "HOD",
    "DEAN",
    "GRIEVANCE_COMMITTEE",
    "SUPER_ADMIN",
}

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class UserContext:
    uid: str
    email: str
    role: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UserContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A Firebase ID token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    app = get_firebase_app()
    try:
        claims = firebase_auth.verify_id_token(credentials.credentials, app=app, check_revoked=True)
    except (firebase_auth.InvalidIdTokenError, firebase_auth.RevokedIdTokenError, firebase_auth.UserDisabledError) as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The Firebase ID token is invalid, expired, revoked, or disabled.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except (DefaultCredentialsError, FirebaseError, GoogleAPIError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase token verification is unavailable.",
        ) from error

    uid = claims.get("uid")
    email = claims.get("email")
    if not isinstance(uid, str) or not isinstance(email, str) or claims.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified Firebase student identity is required.",
        )

    try:
        profile = firestore.client(app=app).collection("users").document(uid).get()
    except (DefaultCredentialsError, FirebaseError, GoogleAPIError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The user profile could not be verified in Firestore.",
        ) from error

    profile_data = profile.to_dict() if profile.exists else None
    profile_email = profile_data.get("email") if profile_data else None
    if not isinstance(profile_email, str) or profile_email.casefold() != email.casefold():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A matching CAMPUSSETU user profile is required.",
        )

    role = profile_data.get("role")
    if not isinstance(role, str) or role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user profile has no authorized platform role.",
        )

    return UserContext(uid=uid, email=email, role=role)
