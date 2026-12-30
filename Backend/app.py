import os
from uuid import UUID

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from postgrest import APIError
from supabase import Client, create_client


load_dotenv()

app = Flask(__name__)

# This API is intentionally public. Any frontend origin may call it.
CORS(app, resources={r"/*": {"origins": "*"}})


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


supabase: Client = create_client(
    _required_env("SUPABASE_URL"),
    _required_env("SUPABASE_PUBLISHABLE_KEY"),
)


def _is_uuid(value: object) -> bool:
    try:
        UUID(str(value))
        return True
    except (TypeError, ValueError, AttributeError):
        return False


def _error_message(error: Exception) -> str:
    return getattr(error, "message", str(error))


def _supabase_error(error: Exception):
    return jsonify({"error": _error_message(error)}), 500


def _request_user_id() -> str | None:
    """Read a user id without authenticating or authorizing the request."""
    body = request.get_json(silent=True) or {}
    return request.args.get("user_id") or body.get("user_id") or request.headers.get("X-User-Id")


@app.get("/")
def index():
    return jsonify({"message": "CampusConnect API is running"})


@app.get("/health")
def health():
    """Lightweight health check used by Render."""
    return jsonify({"status": "ok"}), 200


@app.get("/api/events")
def list_events():
    """Browse events, optionally filtered by status."""
    try:
        query = supabase.table("events").select("*")
        status = request.args.get("status")
        if status:
            query = query.eq("status", status)

        response = query.execute()
        return jsonify(response.data), 200
    except APIError as error:
        return _supabase_error(error)


@app.get("/api/events/<event_id>")
def get_event(event_id: str):
    """Return one event by id."""
    if not _is_uuid(event_id):
        return jsonify({"error": "event id must be a valid UUID"}), 400

    try:
        response = (
            supabase.table("events")
            .select("*")
            .eq("id", event_id)
            .maybe_single()
            .execute()
        )
        if response.data is None:
            return jsonify({"error": "event not found"}), 404
        return jsonify(response.data), 200
    except APIError as error:
        return _supabase_error(error)


@app.post("/api/registrations")
def create_registration():
    """Register a user for an event, returning 201 or 409 when already registered/full."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "request body must be a JSON object"}), 400

    user_id = payload.get("user_id")
    event_id = payload.get("event_id")
    if not _is_uuid(user_id) or not _is_uuid(event_id):
        return jsonify({"error": "user_id and event_id must be valid UUIDs"}), 400

    try:
        event_response = (
            supabase.table("events")
            .select("id,capacity,status")
            .eq("id", event_id)
            .maybe_single()
            .execute()
        )
        event = event_response.data
        if event is None:
            return jsonify({"error": "event not found"}), 404
        if event.get("status") and str(event["status"]).lower() in {"closed", "cancelled", "canceled"}:
            return jsonify({"error": "event is not open for registration"}), 409

        existing = (
            supabase.table("registrations")
            .select("id")
            .eq("user_id", user_id)
            .eq("event_id", event_id)
            .limit(1)
            .execute()
        )
        if existing.data:
            return jsonify({"error": "user is already registered for this event"}), 409

        if event.get("capacity") is not None:
            count_response = (
                supabase.table("registrations")
                .select("id", count="exact")
                .eq("event_id", event_id)
                .execute()
            )
            registered_count = count_response.count or 0
            if registered_count >= event["capacity"]:
                return jsonify({"error": "event capacity is full"}), 409

        response = (
            supabase.table("registrations")
            .insert({"user_id": user_id, "event_id": event_id})
            .select("*")
            .single()
            .execute()
        )
        return jsonify(response.data), 201
    except APIError as error:
        # A unique constraint is still handled as a conflict if the database
        # rejects a concurrent duplicate registration.
        message = _error_message(error)
        if "duplicate" in message.lower() or "unique" in message.lower():
            return jsonify({"error": "user is already registered for this event"}), 409
        return _supabase_error(error)


@app.get("/api/me/registrations")
def my_registrations():
    """Return registrations for the user_id supplied as query/header value."""
    user_id = _request_user_id()
    if not _is_uuid(user_id):
        return jsonify({"error": "provide a valid user_id query parameter or X-User-Id header"}), 400

    try:
        response = (
            supabase.table("registrations")
            .select("*, events(*)")
            .eq("user_id", user_id)
            .execute()
        )
        return jsonify(response.data), 200
    except APIError as error:
        return _supabase_error(error)


@app.get("/api/events/<event_id>/registrations")
def event_registrations(event_id: str):
    """Return the public attendee list for an event (no authorization checks)."""
    if not _is_uuid(event_id):
        return jsonify({"error": "event id must be a valid UUID"}), 400

    try:
        event = (
            supabase.table("events")
            .select("id")
            .eq("id", event_id)
            .maybe_single()
            .execute()
        )
        if event.data is None:
            return jsonify({"error": "event not found"}), 404

        response = (
            supabase.table("registrations")
            .select("*, users(id,email,role)")
            .eq("event_id", event_id)
            .execute()
        )
        return jsonify(response.data), 200
    except APIError as error:
        return _supabase_error(error)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")


