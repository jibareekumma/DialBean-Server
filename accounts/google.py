

import requests
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from rest_framework import serializers

from .models import User

TOKEN_URL = "https://oauth2.googleapis.com/token"
FAILED = {"detail": "Google sign in failed. Please try again."}


def verify_code(code):
    try:
        response = requests.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": "postmessage",
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        response.raise_for_status()
        return id_token.verify_oauth2_token(
            response.json()["id_token"],
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10,
        )
    except (requests.RequestException, ValueError, KeyError):
        raise serializers.ValidationError(FAILED)


def get_google_user(code):
    profile = verify_code(code)
    if not profile.get("email_verified"):
        raise serializers.ValidationError({"detail": "Your Google email is not verified."})

    email = profile["email"].lower()
    user = User.objects.filter(email__iexact=email).first()

    if user is None:
        full_name = profile.get("name") or email.split("@")[0]
        return User.objects.create_user(email=email, full_name=full_name[:150])

    if not user.is_active:
        raise serializers.ValidationError({"detail": "This account is disabled."})

    return user