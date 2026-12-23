from django.contrib.auth import authenticate, get_user_model
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Customer, Industry
from .serializers import LoginSerializer, RegisterSerializer

User = get_user_model()


def get_user_role(user):
    """Return the role string ('customer', 'industry', or 'unknown') for a user."""
    if Customer.objects.filter(user=user).exists():
        return 'customer'
    elif Industry.objects.filter(user=user).exists():
        return 'industry'
    return 'unknown'


def format_serializer_error(errors):
    """Convert DRF serializer error dict into {'error': ...} for API consistency."""
    messages = []
    for field_errors in errors.values():
        if isinstance(field_errors, list):
            for msg in field_errors:
                messages.append(str(msg))
        else:
            messages.append(str(field_errors))

    if len(messages) == 1:
        return {'error': messages[0]}
    return {'error': messages}


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            format_serializer_error(serializer.errors),
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer.save()
    return Response(
        {'message': 'Registration successful'},
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            format_serializer_error(serializer.errors),
            status=status.HTTP_400_BAD_REQUEST,
        )

    email = serializer.validated_data['email']
    password = serializer.validated_data['password']

    user_obj = User.objects.filter(email__iexact=email).first()
    if user_obj is None:
        return Response(
            {'error': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    user = authenticate(
        request,
        username=user_obj.username,
        password=password,
    )
    if user is None:
        return Response(
            {'error': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    refresh = RefreshToken.for_user(user)
    role = get_user_role(user)

    return Response(
        {
            'message': 'Login successful',
            'role': role,
            'user': {
                'id': user.id,
                'name': user.first_name,
                'email': user.email,
            },
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            },
        },
        status=status.HTTP_200_OK,
    )
