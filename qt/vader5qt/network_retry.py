"""Classify only retryable network interruptions; not trust or validation errors."""
import errno
import socket
import ssl
from urllib.error import URLError, HTTPError

def _transient_network(error):
    # Never retry HTTP status/redirect, TLS trust errors, validation errors or
    # malformed responses. Only interruptions and temporary connect/read errors.
    if isinstance(error,HTTPError): return False
    if isinstance(error,URLError): return _transient_network(error.reason)
    if isinstance(error,ssl.SSLCertVerificationError): return False
    if isinstance(error,(TimeoutError,ssl.SSLEOFError,ConnectionResetError,ConnectionAbortedError,BrokenPipeError)):
        return True
    if isinstance(error,socket.gaierror): return error.errno==socket.EAI_AGAIN
    return isinstance(error,OSError) and error.errno in (errno.ETIMEDOUT,errno.ECONNRESET,errno.ECONNABORTED,errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EPIPE)


RETRY_DELAYS=(0.8,1.6)
