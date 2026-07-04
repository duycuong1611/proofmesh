"""Deliberately imperfect demo application for ProofMesh."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(debug=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Intentionally unsafe: scanner should flag this and explain how to fix it.
API_KEY = "demo-not-a-real-secret-but-looks-like-one"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users/{user_id}")
def get_user(user_id: int) -> dict[str, object]:
    # TODO: authorize users and load from the database.
    return {"id": user_id, "name": "Demo Student", "role": "student"}
