import hashlib

SALT_BYTES = 16

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def commitment_hex(salt: bytes, bidder_id: str, bid_scaled: int) -> str:
    payload = salt + bidder_id.encode() + str(bid_scaled).encode()
    return sha256_hex(payload)
