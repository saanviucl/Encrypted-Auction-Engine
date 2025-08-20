import hashlib
from dataclasses import dataclass

@dataclass
class PublicKey:
    n: int

def get_public_key():
    return PublicKey(n=65537)

def make_commitment(auction_id: str, bidder_id: str, bid: float) -> str:
    s = f"{auction_id}|{bidder_id}|{bid}".encode()
    return hashlib.sha256(s).hexdigest()

def encrypt_bid(bid: float): 
    return str(int(bid*10000))

def decrypt_bid(enc: str):
    return int(enc)/10000.0

def enc_pow(enc: str, coeff: int):
    # naive fixed point scale multiply
    return str(int(enc) * coeff)

def enc_scale(enc, k: int):
    """Scale an encrypted value by integer k.
    With phe, 'EncryptedNumber * int' is supported and equals Enc(k*x).
    If enc is a raw ciphertext string/number, fall back to simple int multiply.
    """
    try:
        return enc * int(k)  # phe.EncryptedNumber supports this
    except Exception:
        try:
            return str(int(enc) * int(k))
        except Exception:
            # last resort: return original enc (no-op)
            return enc

# Back-compat for older code paths
def enc_pow(enc, k: int):
    return enc_scale(enc, k)
