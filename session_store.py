"""Refresh recovery: browser stores an opaque token; local server holds session data."""
from copy import deepcopy
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from workflow import fresh_session

class SessionStore:
    def __init__(self,ttl=8*60*60):
        self.ttl=ttl
        self.entries={}
        self.lock=RLock()
    def save(self,state,preview=None):
        token=state.get('browser_token')
        if not token:
            return
        with self.lock:
            now=monotonic()
            for key in list(self.entries):
                if now-self.entries[key]['time']>self.ttl:
                    del self.entries[key]
            old=self.entries.get(token,{})
            self.entries[token]={'state':deepcopy(state),'time':now,
                                 'preview':preview if preview is not None else old.get('preview') if state.get('document') else None}
    def restore(self,token):
        with self.lock:
            entry=self.entries.get(token) if isinstance(token,str) else None
            if entry and monotonic()-entry['time']<=self.ttl:
                return deepcopy(entry['state']),entry.get('preview')
            state=fresh_session()
            state['browser_token']=token_urlsafe(24)
            self.save(state)
            return state,None

STORE=SessionStore()
