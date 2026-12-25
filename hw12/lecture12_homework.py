import pandas as pd


# Задание 1. Очистка заказов
def clean_orders(raw):
    orders = raw.copy()
    orders['created_at'] = pd.to_datetime(orders['created_at'], errors='coerce')
    orders['city'] = orders['city'].astype('string').str.strip().str.title()
    orders['city'] = orders['city'].replace('', pd.NA)
    orders['status'] = orders['status'].astype('string').str.strip().str.lower()
    orders['quantity'] = pd.to_numeric(orders['quantity'], errors='coerce')

    # Убираем пробелы, рубли и другие лишние символы
    price = orders['price'].astype('string').str.replace(r'[^\d,.-]', '', regex=True)
    price = price.str.replace(',', '.', regex=False)
    orders['price'] = pd.to_numeric(price, errors='coerce')

    orders = orders.dropna(subset=['created_at', 'city', 'quantity', 'price'])
    orders = orders.loc[(orders['quantity'] > 0) & (orders['price'] > 0)].copy()
    orders['revenue'] = orders['quantity'] * orders['price']
    return orders.reset_index(drop=True)


# Задание 2. Отчет по городам
def city_report(orders, targets):
    paid = orders.loc[orders['status'] == 'оплачен']
    report = paid.groupby('city', as_index=False).agg(
        orders=('order_id', 'nunique'),
        customers=('customer_id', 'nunique'),
        revenue=('revenue', 'sum'),
        average_check=('revenue', 'mean')
    )
    report = report.merge(targets, on='city', how='left', validate='many_to_one')
    report['target_gap'] = report['revenue'] - report['target']
    return report.sort_values('revenue', ascending=False).reset_index(drop=True)


# Задание 3. Выручка по месяцам и категориям
def monthly_category_pivot(orders):
    paid = orders.loc[orders['status'] == 'оплачен'].copy()
    paid['month'] = pd.to_datetime(paid['created_at']).dt.to_period('M').astype(str)
    return pd.pivot_table(
        paid, index='month', columns='category', values='revenue',
        aggfunc='sum', fill_value=0
    )


if __name__ == '__main__':
    raw = pd.DataFrame({
        'order_id': [101, 102, 103, 104, 105],
        'created_at': ['2026-10-01', '2026-10-02', '2026-10-03', 'неизвестно', '2026-10-05'],
        'city': [' Москва ', 'санкт-петербург', 'Казань', 'Москва', None],
        'category': ['книги', 'игры', 'книги', 'игры', 'книги'],
        'quantity': ['2', '1', '—', '3', '1'],
        'price': ['1 250 ₽', '990 ₽', '800 ₽', '0 ₽', '500 ₽'],
        'status': [' Оплачен ', 'ОПЛАЧЕН', 'оплачен', 'отменен', 'оплачен'],
        'customer_id': [1, 2, 3, 4, 5],
    })
    source = raw.copy(deep=True)
    clean = clean_orders(raw)
    assert raw.equals(source)
    assert clean['order_id'].tolist() == [101, 102]
    assert clean['city'].tolist() == ['Москва', 'Санкт-Петербург']
    assert clean['status'].tolist() == ['оплачен', 'оплачен']
    assert clean['revenue'].tolist() == [2500, 990]
    assert str(clean['created_at'].dtype).startswith('datetime64')
    print('Задание 1: OK')
    print(clean)

    orders = pd.DataFrame({
        'order_id': [1, 2, 3, 4],
        'city': ['Москва', 'Москва', 'Казань', 'Санкт-Петербург'],
        'customer_id': [10, 11, 10, 12],
        'status': ['оплачен', 'оплачен', 'оплачен', 'отменен'],
        'revenue': [1500, 500, 700, 900],
    })
    targets = pd.DataFrame({
        'city': ['Москва', 'Санкт-Петербург', 'Казань'],
        'manager': ['Алина', 'Борис', 'Вера'],
        'target': [1800, 1000, 800],
    })
    orders_copy = orders.copy(deep=True)
    targets_copy = targets.copy(deep=True)
    report = city_report(orders, targets)
    assert orders.equals(orders_copy)
    assert targets.equals(targets_copy)
    assert report['city'].tolist() == ['Москва', 'Казань']
    moscow = report.loc[report['city'] == 'Москва'].iloc[0]
    assert (moscow['orders'], moscow['customers'], moscow['revenue']) == (2, 2, 2000)
    assert moscow['manager'] == 'Алина' and moscow['target_gap'] == 200
    print('Задание 2: OK')
    print(report)

    # Пример за несколько месяцев для сводной таблицы
    monthly_orders = pd.DataFrame({
        'created_at': ['2026-10-01', '2026-10-15', '2026-11-03', '2026-11-20'],
        'category': ['книги', 'игры', 'книги', 'игры'],
        'status': ['оплачен', 'оплачен', 'оплачен', 'отменен'],
        'revenue': [2500, 990, 1800, 700],
    })
    pivot = monthly_category_pivot(monthly_orders)
    assert pivot.loc['2026-11', 'игры'] == 0
    assert pivot.sum(axis=1).idxmax() == '2026-10'
    assert pivot.sum(axis=0).idxmax() == 'книги'
    print('Задание 3: OK')
    print(pivot)

    # В октябре выручка выше, она равна 3490.
    # Книги дают больше всего выручки за оба месяца, всего 4300.
