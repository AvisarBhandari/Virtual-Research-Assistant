def register_and_login(client, email="a@example.com"):
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": "tester", "password": "password123"},
    )
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "password123"},  # OAuth2 form
    )
    return response.json()["access_token"]