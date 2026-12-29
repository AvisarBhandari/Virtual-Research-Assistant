def register_and_login(client, email="a@example.com"):
    username = "user_" + email.split("@")[0]   # unique per email, so two users can register
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": username, "password": "password123"},
    )
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "password123"},  # OAuth2 form
    )
    return response.json()["access_token"]


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def upload_pdf(client, token, content, filename="paper.pdf"):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/pdf")},
        headers=auth_header(token),
    )