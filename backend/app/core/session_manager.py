import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class ActiveSession:
    jti: str
    expires_at: datetime
    last_seen_at: datetime


class SingleSessionManager:
    """Thread-safe in-memory single-session registry per user_id.

    - Prevents the same account from logging in concurrently in multiple tabs/clients.
    - Supports immediate release via /auth/logout.
    - Uses an idle TTL (default 45s) refreshed by frontend 15s heartbeats and normal API requests,
      so closing a browser tab without clicking Logout never permanently locks out the user.
    """

    def __init__(self, idle_timeout_seconds: int = 45) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[int, ActiveSession] = {}
        self.idle_timeout_seconds = idle_timeout_seconds

    def _is_expired(self, session: ActiveSession, now: datetime) -> bool:
        if now >= session.expires_at:
            return True
        idle_elapsed = (now - session.last_seen_at).total_seconds()
        return idle_elapsed > self.idle_timeout_seconds

    def has_active_session(self, user_id: int) -> bool:
        now = datetime.now(timezone.utc)
        with self._lock:
            sess = self._sessions.get(user_id)
            if sess is None:
                return False
            if self._is_expired(sess, now):
                self._sessions.pop(user_id, None)
                return False
            return True

    def register_session(self, user_id: int, jti: str, expires_at: datetime) -> None:
        now = datetime.now(timezone.utc)
        with self._lock:
            self._sessions[user_id] = ActiveSession(
                jti=jti,
                expires_at=expires_at,
                last_seen_at=now,
            )

    def validate_and_touch(self, user_id: int, jti: str | None) -> bool:
        if not jti:
            return False
        now = datetime.now(timezone.utc)
        with self._lock:
            sess = self._sessions.get(user_id)
            if sess is None:
                return False
            if sess.jti != jti:
                return False
            if self._is_expired(sess, now):
                self._sessions.pop(user_id, None)
                return False
            sess.last_seen_at = now
            return True

    def release_session(self, user_id: int, jti: str | None = None) -> None:
        with self._lock:
            sess = self._sessions.get(user_id)
            if sess is None:
                return
            if jti is None or sess.jti == jti:
                self._sessions.pop(user_id, None)

    def clear_all(self) -> None:
        with self._lock:
            self._sessions.clear()

    def force_expire_idle_for_test(self, user_id: int) -> None:
        with self._lock:
            sess = self._sessions.get(user_id)
            if sess is not None:
                sess.last_seen_at = datetime.now(timezone.utc) - timedelta(
                    seconds=self.idle_timeout_seconds + 5
                )


session_manager = SingleSessionManager(idle_timeout_seconds=45)
