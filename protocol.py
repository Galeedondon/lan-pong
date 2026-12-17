"""Domain-separated paired LAN packets. No key is served to the browser."""
import hashlib,hmac,json,secrets,time,ipaddress
DOMAIN=b'lan-pong-v1\0'
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def pack(body,key):
    obj=dict(body=body,ts=int(time.time()),nonce=secrets.token_hex(12))
    obj['mac']=hmac.new(key.encode(),DOMAIN+canonical(obj),hashlib.sha256).hexdigest()
    return canonical(obj)
def unpack(raw,key):
    if len(raw)>4096:raise ValueError('packet too large')
    obj=json.loads(raw);mac=obj.pop('mac')
    if not isinstance(obj.get('ts'),int) or abs(time.time()-obj['ts'])>30:raise ValueError('expired')
    if not isinstance(obj.get('nonce'),str) or len(obj['nonce'])!=24:raise ValueError('nonce')
    if not isinstance(mac,str) or not hmac.compare_digest(mac,hmac.new(key.encode(),DOMAIN+canonical(obj),hashlib.sha256).hexdigest()):raise ValueError('signature')
    if not isinstance(obj['body'],dict):raise ValueError('body')
    return obj

def address(value,local):
    ip=ipaddress.IPv4Address(value)
    if ip.is_multicast or ip.is_unspecified or ip.is_loopback or ip.is_link_local or ip.is_reserved or str(ip)==local:raise ValueError('請輸入對方有效的區網 IPv4')
    return str(ip)
