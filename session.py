from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class SessionStore(ABC):
    """Abstract interface for storing session challenges"""
    
    @abstractmethod
    def set_challenge(self, username: str, challenge: bytes) -> None:
        pass
    
    @abstractmethod
    def get_challenge(self, username: str) -> Optional[bytes]:
        pass
    
    @abstractmethod
    def delete_challenge(self, username: str) -> None:
        pass


class UserStore(ABC):
    """Abstract interface for storing users and credentials"""
    
    @abstractmethod
    def create_user(self, username: str) -> None:
        pass
    
    @abstractmethod
    def user_exists(self, username: str) -> bool:
        pass
    
    @abstractmethod
    def add_credential(self, username: str, credential_data: Dict[str, Any]) -> None:
        pass
    
    @abstractmethod
    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        pass


class InMemorySessionStore(SessionStore):
    """In-memory implementation for session storage (development)"""
    
    def __init__(self):
        self._store: Dict[str, bytes] = {}
    
    def set_challenge(self, username: str, challenge: bytes) -> None:
        self._store[f"registration_{username}"] = challenge
    
    def get_challenge(self, username: str) -> Optional[bytes]:
        return self._store.get(f"registration_{username}")
    
    def delete_challenge(self, username: str) -> None:
        self._store.pop(f"registration_{username}", None)


class InMemoryUserStore(UserStore):
    """In-memory implementation for user storage (development)"""
    
    def __init__(self):
        self._store: Dict[str, Dict[str, Any]] = {}
    
    def create_user(self, username: str) -> None:
        if username not in self._store:
            self._store[username] = {
                "username": username,
                "credentials": []
            }
    
    def user_exists(self, username: str) -> bool:
        return username in self._store
    
    def add_credential(self, username: str, credential_data: Dict[str, Any]) -> None:
        if username in self._store:
            self._store[username]["credentials"].append(credential_data)
    
    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        return self._store.get(username)


session_store: SessionStore = InMemorySessionStore()
user_store: UserStore = InMemoryUserStore()
