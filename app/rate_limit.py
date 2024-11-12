from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import Request, HTTPException, status
import threading

# Simple in-memory rate limiter for login attempts
class RateLimiter:
    def __init__(self, max_attempts: int = 5, window_minutes: int = 15):
        self.max_attempts = max_attempts
        self.window_minutes = window_minutes
        self.attempts = defaultdict(list)
        self.lock = threading.Lock()
    
    def check_rate_limit(self, key: str) -> bool:
        """Check if a key has exceeded rate limit."""
        with self.lock:
            now = datetime.now(timezone.utc)
            cutoff = now - timedelta(minutes=self.window_minutes)
            
            # Cleans old attempts
            self.attempts[key] = [
                attempt for attempt in self.attempts[key] 
                if attempt > cutoff
            ]
            
            # Checks if limit exceeded
            if len(self.attempts[key]) >= self.max_attempts:
                return False
            
            # Records this attempt
            self.attempts[key].append(now)
            return True
    
    def get_key(self, username: str, ip: str) -> str:
        """Generate rate limit key from username and IP."""
        return f"{username}:{ip}"
    
    def clear(self):
        """Clear all rate limit data - useful for testing."""
        with self.lock:
            self.attempts.clear()


login_rate_limiter = RateLimiter(max_attempts=5, window_minutes=15)
