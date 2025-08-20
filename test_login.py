import requests
import json

# Test login endpoint
def test_login():
    url = 'http://127.0.0.1:8000/api/users/auth/token/login/'
    
    # Test with admin1 credentials
    data = {
        'username': 'admin1',
        'password': 'admin1',
        # 'email': 'admin1@example.com'  # Add email field if required
    }
    
    print(f"Testing login with URL: {url}")
    print(f"Request data: {data}")
    
    try:
        response = requests.post(url, json=data)
        print(f"Status Code: {response.status_code}")
        print("Response:", json.dumps(response.json(), indent=2))
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_login()
