"""
Views for user authentication and profile management.
"""
from rest_framework import status, generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
from .models import User, UserSession
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    EvalTokenRequestSerializer,
    EvalTokenResponseSerializer,
)
import secrets
from datetime import timedelta
from django.utils import timezone

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserProfileSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserProfileSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        })


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class EvalTokenView(APIView):
    """Create a test user with given profile and return MCP bearer token."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = EvalTokenRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Create a unique username for eval user
        username = f"eval_{secrets.token_hex(8)}"
        email = f"{username}@twiggy.eval"

        user = User.objects.create_user(
            username=username,
            email=email,
            password=secrets.token_urlsafe(32),  # Random password, not used
            diet=data['diet'],
            allergens=data.get('allergens', []),
            city=data['city'],
            address=data.get('address', ''),
            default_budget=data.get('budget', 500),
            latitude=data.get('latitude'),
            longitude=data.get('longitude'),
        )

        # Create MCP token (long-lived for testing)
        token = f"mcp_{secrets.token_urlsafe(32)}"
        UserSession.objects.create(
            user=user,
            token=token,
            expires_at=timezone.now() + timedelta(days=365),
            is_active=True,
        )

        response_serializer = EvalTokenResponseSerializer({'token': token, 'user_id': user.id})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)