
import json

from django.contrib.auth import (
    authenticate,
    login,
    logout,
    get_user_model,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import (
    ensure_csrf_cookie,
    csrf_protect,
)
from django.views.decorators.http import require_POST, require_GET

User = get_user_model()


# GET CSRF TOKEN
@ensure_csrf_cookie
@require_GET
def csrf(request):
    return JsonResponse({
        "message": "CSRF cookie set",
        "csrfToken": get_token(request),
    })


# OWNER REGISTRATION
@csrf_protect
@require_POST
def owner_register(request):
    try:
        data = json.loads(request.body)

        username = data.get("username", "").strip()
        email = data.get("email", "").strip()
        password = data.get("password", "")
        confirm_password = data.get("confirm_password", "")

        if not username or not email or not password:
            return JsonResponse(
                {"error": "All fields are required"},
                status=400
            )

        if password != confirm_password:
            return JsonResponse(
                {"error": "Passwords do not match"},
                status=400
            )

        if User.objects.filter(username=username).exists():
            return JsonResponse(
                {"error": "Username already exists"},
                status=400
            )

        if User.objects.filter(email=email).exists():
            return JsonResponse(
                {"error": "Email already registered"},
                status=400
            )

        try:
            validate_password(password)
        except ValidationError as error:
            return JsonResponse(
                {"error": list(error.messages)},
                status=400
            )

        User.objects.create_user(
            username=username,
            email=email,
            password=password,
            is_staff=True
        )

        return JsonResponse(
            {"message": "Owner account created successfully"},
            status=201
        )

    except (json.JSONDecodeError, TypeError):
        return JsonResponse(
            {"error": "Invalid request"},
            status=400
        )


# OWNER LOGIN
@csrf_protect
@require_POST
def owner_login(request):
    try:
        data = json.loads(request.body)

        username = data.get("username", "").strip()
        password = data.get("password", "")

        if not username or not password:
            return JsonResponse(
                {"error": "Username and password required"},
                status=400
            )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and user.is_staff and user.is_active:
            login(request, user)

            return JsonResponse({
                "message": "Login successful"
            })

        return JsonResponse(
            {"error": "Invalid owner credentials"},
            status=401
        )

    except (json.JSONDecodeError, TypeError):
        return JsonResponse(
            {"error": "Invalid request"},
            status=400
        )


# OWNER LOGOUT
@csrf_protect
@require_POST
def owner_logout(request):
    logout(request)

    return JsonResponse({
        "message": "Logged out successfully"
    })


# CHECK OWNER LOGIN
@require_GET
def check_owner(request):

    if (
        request.user.is_authenticated
        and request.user.is_staff
        and request.user.is_active
    ):
        return JsonResponse({
            "authenticated": True
        })

    return JsonResponse(
        {"authenticated": False},
        status=401
    )
