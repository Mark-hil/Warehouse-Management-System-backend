from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ObjectDoesNotExist
from .models import Permission  # Import the Permission model if it exists
from .serializers import UserSerializer

# Get the User model
User = get_user_model()

@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    print("Login request received with data:", request.data)  # Debug log
    
    username = request.data.get('username')
    password = request.data.get('password')

    if not username or not password:
        return Response(
            {'error': 'Please provide both username and password'},
            status=status.HTTP_400_BAD_REQUEST
        )

    print(f"Attempting to authenticate user: {username}")  # Debug log
    user = authenticate(username=username, password=password)

    if not user or not user.is_active:
        print(f"Authentication failed for user: {username}")  # Debug log
        return Response(
            {'error': 'Invalid username or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    print(f"User {username} authenticated successfully")  # Debug log
    
    # Get or create token for the user
    token, created = Token.objects.get_or_create(user=user)
    print(f"Token {'created' if created else 'retrieved'} for user: {username}")  # Debug log
    
    # Get user permissions based on role
    permission = None
    if hasattr(user, 'permission'):
        try:
            permission = user.permission
            print(f"Found permissions for user {username}")  # Debug log
        except ObjectDoesNotExist:
            print(f"No specific permissions found for user {username}, using defaults")  # Debug log
    else:
        print(f"User model doesn't have a direct permission relation")  # Debug log
    
    # Prepare user data with role and permissions
    user_data = {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'assigned_branch': user.assigned_branch,
        'is_staff': user.is_staff,
        'permissions': {
            'can_view_inventory': permission.can_view_inventory if permission else False,
            'can_manage_inventory': permission.can_manage_inventory if permission else False,
            'can_approve_inventory': permission.can_approve_inventory if permission else False,
            'can_view_procurement': permission.can_view_procurement if permission else False,
            'can_create_request': permission.can_create_request if permission else False,
            'can_approve_request': permission.can_approve_request if permission else False,
            'can_manage_transfers': permission.can_manage_transfers if permission else False,
            'can_manage_returns': permission.can_manage_returns if permission else False,
            'can_view_reports': permission.can_view_reports if permission else False,
            'can_manage_users': permission.can_manage_users if permission else False,
            'can_assign_roles': permission.can_assign_roles if permission else False,
        }
    }
    
    return Response({
        'token': token.key,
        'user': user_data
    })

@api_view(['POST'])
def logout(request):
    try:
        request.user.auth_token.delete()
    except (AttributeError, ObjectDoesNotExist):
        pass
    
    return Response({'message': 'Successfully logged out'},
                   status=status.HTTP_200_OK)
