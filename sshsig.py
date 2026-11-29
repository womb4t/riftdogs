"""Check an OpenSSH signature (ssh-keygen -Y sign) in pure Python, for Windows, whose OpenSSH may be too old to.

    verify(allowed_signers, principal, namespace, message, armored_sig)

raises ValueError unless `armored_sig` is a valid SSHSIG signature of `message` in `namespace`, made by an
ed25519 key that `allowed_signers` lists for `principal`. Only ed25519 is accepted. It never returns a false
success: anything it does not understand is a failure.

Formats: OpenSSH PROTOCOL.sshsig and the allowed_signers section of ssh-keygen(1). Signature check: RFC 8032
(Ed25519), cofactorless, with the encoded R compared byte for byte, as OpenSSH's own ref10 code does."""
import base64
import binascii
import hashlib

MAGIC = b'SSHSIG'
BEGIN, END = '-----BEGIN SSH SIGNATURE-----', '-----END SSH SIGNATURE-----'
KEY_TYPE = b'ssh-ed25519'
HASHES = {'sha256': hashlib.sha256, 'sha512': hashlib.sha512}

# Ed25519 (RFC 8032 section 5.1)
P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P-2, P) % P
SQRT_M1 = pow(2, (P-1)//4, P)


class _Reader:
    """SSH wire format (RFC 4251): uint32 and length-prefixed strings; any overrun is a failure."""
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, n):
        if n < 0 or self.at+n > len(self.data): raise ValueError('signature is truncated')
        chunk = self.data[self.at:self.at+n]
        self.at += n
        return chunk

    def uint32(self):
        return int.from_bytes(self.take(4), 'big')

    def string(self):
        return self.take(self.uint32())

    def end(self):
        if self.at != len(self.data): raise ValueError('unexpected data after the signature')


def _ssh_string(data):
    return len(data).to_bytes(4, 'big')+data


def _ed25519_key(blob):
    """The 32-byte public key in an SSH public key blob; ValueError unless it is exactly one ssh-ed25519 key."""
    reader = _Reader(blob)
    if reader.string() != KEY_TYPE: raise ValueError('only ssh-ed25519 keys are accepted')
    key = reader.string()
    reader.end()
    if len(key) != 32: raise ValueError('bad ed25519 key')
    return key


# Points are extended coordinates (X, Y, Z, T) with x = X/Z, y = Y/Z, xy = T/Z.
def _add(p, q):
    a = (p[1]-p[0]) * (q[1]-q[0]) % P
    b = (p[1]+p[0]) * (q[1]+q[0]) % P
    c = 2 * p[3] * q[3] * D % P
    d = 2 * p[2] * q[2] % P
    e, f, g, h = b-a, d-c, d+c, b+a
    return (e*f % P, g*h % P, f*g % P, e*h % P)


def _multiply(scalar, point):
    result = (0, 1, 1, 0)
    while scalar:
        if scalar & 1: result = _add(result, point)
        point = _add(point, point)
        scalar >>= 1
    return result


def _encode(point):
    zinv = pow(point[2], P-2, P)
    x, y = point[0]*zinv % P, point[1]*zinv % P
    return (y | (x & 1) << 255).to_bytes(32, 'little')


def _decode(data):
    """RFC 8032 5.1.3; ValueError for anything that is not a point on the curve."""
    if len(data) != 32: raise ValueError('bad point')
    value = int.from_bytes(data, 'little')
    sign, y = value >> 255, value & ((1 << 255)-1)
    if y >= P: raise ValueError('bad point')
    u, v = (y*y-1) % P, (D*y*y+1) % P
    x = u * pow(v, 3, P) * pow(u * pow(v, 7, P), (P-5)//8, P) % P
    if v*x*x % P == (-u) % P: x = x * SQRT_M1 % P
    elif v*x*x % P != u: raise ValueError('bad point')
    if x == 0 and sign: raise ValueError('bad point')
    if x & 1 != sign: x = P-x
    return (x, y, 1, x*y % P)


_BY = 4 * pow(5, P-2, P) % P
BASE = _decode(_BY.to_bytes(32, 'little'))


def ed25519_verify(public, message, signature):
    """RFC 8032 5.1.7. ValueError unless `signature` (64 bytes) is `public`'s (32 bytes) signature of `message`."""
    if len(public) != 32 or len(signature) != 64: raise ValueError('bad signature length')
    a = _decode(public)
    r, s = signature[:32], int.from_bytes(signature[32:], 'little')
    if s >= L: raise ValueError('signature S is out of range')
    _decode(r)
    k = int.from_bytes(hashlib.sha512(r+public+message).digest(), 'little') % L
    minus_a = ((P-a[0]) % P, a[1], a[2], (P-a[3]) % P)
    if _encode(_add(_multiply(s, BASE), _multiply(k, minus_a))) != r: raise ValueError('bad signature')


def _split_options(text):
    """allowed_signers options: comma separated, double quotes may hold commas."""
    options, current, quoted = [], '', False
    for char in text:
        if char == '"': quoted = not quoted
        if char == ',' and not quoted: options.append(current); current = ''
        else: current += char
    if quoted: raise ValueError('unterminated quote in allowed_signers')
    return options+[current]


def _tokens(line):
    """Whitespace-separated fields, where a double-quoted run (as in namespaces="a b") stays in one field."""
    fields, current, quoted = [], '', False
    for char in line:
        if char == '"': quoted = not quoted
        if char.isspace() and not quoted:
            if current: fields.append(current); current = ''
        else: current += char
    if quoted: raise ValueError('unterminated quote in allowed_signers')
    return fields+([current] if current else [])


def allowed_keys(allowed_signers, principal, namespace):
    """The ed25519 keys (raw 32 bytes) that `allowed_signers` lets sign for `principal` in `namespace`.
    Principals are matched exactly (no wildcards). A line with an option this does not understand allows nothing."""
    keys = []
    for line in allowed_signers.splitlines():
        line = line.strip()
        if not line or line.startswith('#'): continue
        fields = _tokens(line)
        if len(fields) < 3: continue
        principals, rest = fields[0], fields[1:]
        options = []
        if rest[0] != KEY_TYPE.decode():
            options, rest = _split_options(rest[0]), rest[1:]
        if len(rest) < 2 or rest[0] != KEY_TYPE.decode(): continue
        if principal not in principals.split(','): continue
        allowed = True
        for option in options:
            name, _, value = option.partition('=')
            if name.lower() == 'namespaces' and value.startswith('"') and value.endswith('"') and len(value) >= 2:
                if namespace not in value[1:-1].split(','): allowed = False
            else: allowed = False   # cert-authority, valid-after, valid-before or unknown: not supported here
        if not allowed: continue
        try: blob = base64.b64decode(rest[1], validate=True)
        except (binascii.Error, ValueError): continue
        try: keys.append(_ed25519_key(blob))
        except ValueError: continue
    return keys


def _unarmor(armored_sig):
    if isinstance(armored_sig, bytes):
        try: armored_sig = armored_sig.decode('ascii')
        except UnicodeDecodeError: raise ValueError('signature is not ASCII') from None
    lines = armored_sig.strip().splitlines()
    if len(lines) < 3 or lines[0].strip() != BEGIN or lines[-1].strip() != END: raise ValueError('not an SSH signature')
    try: return base64.b64decode(''.join(l.strip() for l in lines[1:-1]), validate=True)
    except (binascii.Error, ValueError): raise ValueError('signature is not valid base64') from None


def verify(allowed_signers, principal, namespace, message, armored_sig):
    """Raise ValueError unless armored_sig is principal's ed25519 SSHSIG over message in namespace."""
    if not namespace: raise ValueError('a namespace is required')
    reader = _Reader(_unarmor(armored_sig))
    if reader.take(6) != MAGIC or reader.uint32() != 1: raise ValueError('not a version 1 SSH signature')
    public_blob = reader.string()
    signed_namespace = reader.string()
    reserved = reader.string()
    hash_name = reader.string()
    signature_blob = reader.string()
    reader.end()
    if signed_namespace != namespace.encode(): raise ValueError('signature is for another namespace')
    hasher = HASHES.get(hash_name.decode('ascii', 'replace'))
    if hasher is None: raise ValueError('unsupported signature hash')
    public = _ed25519_key(public_blob)
    if public not in allowed_keys(allowed_signers, principal, namespace): raise ValueError('signer is not allowed')
    sig = _Reader(signature_blob)
    if sig.string() != KEY_TYPE: raise ValueError('only ssh-ed25519 signatures are accepted')
    raw = sig.string()
    sig.end()
    signed = MAGIC+_ssh_string(signed_namespace)+_ssh_string(reserved)+_ssh_string(hash_name)+_ssh_string(hasher(message).digest())
    ed25519_verify(public, signed, raw)
