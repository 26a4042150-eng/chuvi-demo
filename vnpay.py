import hashlib
import hmac
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode, urlsplit


def load_config():
    tmn_code = os.environ.get('VNPAY_TMN_CODE', '').strip()
    hash_secret = os.environ.get('VNPAY_HASH_SECRET', '').strip()
    payment_url = os.environ.get(
        'VNPAY_PAYMENT_URL',
        'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html',
    ).strip()
    public_base_url = os.environ.get('CHUVI_PUBLIC_BASE_URL', '').strip().rstrip('/')
    ipn_url = os.environ.get('VNPAY_IPN_URL', '').strip()
    enabled = bool(tmn_code and hash_secret)
    return {
        'enabled': enabled,
        'tmn_code': tmn_code,
        'hash_secret': hash_secret,
        'payment_url': payment_url,
        'public_base_url': public_base_url,
        'ipn_url': ipn_url,
    }


def build_payment_url(txn_ref, amount_vnd, ip_addr, public_base_url, config):
    now = datetime.now()
    params = {
        'vnp_Version': '2.1.0',
        'vnp_Command': 'pay',
        'vnp_TmnCode': config['tmn_code'],
        'vnp_Amount': str(int(amount_vnd * 100)),
        'vnp_CurrCode': 'VND',
        'vnp_TxnRef': txn_ref,
        'vnp_OrderInfo': f'Thanh toan dich vu ChuVi sandbox {txn_ref}',
        'vnp_OrderType': 'other',
        'vnp_Locale': 'vn',
        'vnp_IpAddr': ip_addr,
        'vnp_CreateDate': now.strftime('%Y%m%d%H%M%S'),
        'vnp_ExpireDate': (now + timedelta(minutes=15)).strftime('%Y%m%d%H%M%S'),
        'vnp_ReturnUrl': public_base_url + '/api/payments/vnpay/return',
    }
    if config['ipn_url']:
        params['vnp_IpnUrl'] = config['ipn_url']

    sorted_params = sorted(params.items())
    hash_data = '&'.join(
        f'{key}={encode_value(value)}' for key, value in sorted_params
    )
    secure_hash = hmac.new(
        config['hash_secret'].encode(),
        hash_data.encode(),
        hashlib.sha512,
    ).hexdigest()
    params['vnp_SecureHash'] = secure_hash
    return config['payment_url'] + '?' + urlencode(params)


def encode_value(value):
    from urllib.parse import quote
    return quote(str(value), safe='')


def verify_callback(params, hash_secret):
    supplied = params.get('vnp_SecureHash')
    if not supplied:
        return False
    clean = {
        key: value
        for key, value in params.items()
        if key.startswith('vnp_') and key not in ('vnp_SecureHash', 'vnp_SecureHashType')
    }
    hash_data = '&'.join(
        f'{key}={encode_value(value)}' for key, value in sorted(clean.items())
    )
    calculated = hmac.new(
        hash_secret.encode(),
        hash_data.encode(),
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(calculated, supplied)
