import os

import firebase_admin
from fastapi import HTTPException, status
from firebase_admin import firestore
from firebase_admin import storage
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import DefaultCredentialsError


def get_firebase_app():
    project_id = os.environ.get("CAMPUSSETU_FIREBASE_PROJECT_ID", "").strip()
    if not project_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Admin is not configured. Set CAMPUSSETU_FIREBASE_PROJECT_ID and Application Default Credentials.",
        )

    try:
        app = firebase_admin.get_app()
        if app.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The initialized Firebase project does not match CAMPUSSETU_FIREBASE_PROJECT_ID.",
            )
        return app
    except ValueError:
        pass

    try:
        return firebase_admin.initialize_app(options={"projectId": project_id})
    except (DefaultCredentialsError, FirebaseError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Admin could not initialize. Configure valid Application Default Credentials.",
        ) from error


def get_firestore_client():
    try:
        return firestore.client(app=get_firebase_app())
    except (DefaultCredentialsError, FirebaseError, GoogleAPIError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firestore is unavailable. Check Firebase Admin credentials and project access.",
        ) from error


def get_storage_bucket():
    bucket_name = os.environ.get("CAMPUSSETU_FIREBASE_STORAGE_BUCKET", "").strip()
    if not bucket_name:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private evidence storage is not configured. Set CAMPUSSETU_FIREBASE_STORAGE_BUCKET.",
        )
    try:
        return storage.bucket(name=bucket_name, app=get_firebase_app())
    except (DefaultCredentialsError, FirebaseError, GoogleAPIError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private evidence storage is unavailable. Check Firebase Storage configuration and access.",
        ) from error
