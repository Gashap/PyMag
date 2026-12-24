import warnings
from collections import deque


def read_orders(path):
    with open(path, encoding='utf-8') as file:
        for line in file:
            line = line.strip()
            if line:
                yield line.split(',')


def totals_by_user(orders):
    totals = {}
    for user, amount in orders:
        totals[user] = totals.get(user, 0) + float(amount)
    return totals


def has_large_orders(orders, threshold=1000):
    for user, amount in orders:
        if float(amount) > threshold:
            return True
    return False


def vip_over_limit(totals, vip_users, vip_limits):
    if len(vip_users) != len(vip_limits):
        warnings.warn('Число VIP и число лимитов различаются.')

    result = []
    for user, limit in zip(vip_users, vip_limits):
        if totals.get(user, 0) > limit:
            result.append(user)
    return result


def last_orders(path, n=5):
    if n <= 0:
        return []

    with open(path, encoding='utf-8') as file:
        last_lines = deque(file, maxlen=n)
    return [line.strip() for line in last_lines]


def build_report(path, vip_users, vip_limits):
    count = 0
    totals = {}
    has_large = False

    for user, amount in read_orders(path):
        amount = float(amount)
        count += 1
        totals[user] = totals.get(user, 0) + amount
        if amount > 1000:
            has_large = True

    return {
        'orders': count,
        'totals': totals,
        'has_large': has_large,
        'vip_over_limit': vip_over_limit(totals, vip_users, vip_limits),
        'last': last_orders(path, 3),
    }
