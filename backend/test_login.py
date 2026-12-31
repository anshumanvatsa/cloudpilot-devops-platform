"""Manual login check against a running backend. Reads the login from the environment."""
import os

import requests

if __name__ == "__main__":
    res = requests.post(
        "http://localhost:8000/api/auth/login",
        json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]},
    )
    print(res.status_code)
