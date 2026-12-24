from contextlib import contextmanager


class ErrorCollector:
    def __init__(self, *exc_types):
        self.exc_types = exc_types or (Exception,)
        self.errors = []

    @contextmanager
    def catch(self, item):
        try:
            yield
        except self.exc_types as e:
            e.add_note(f'при обработке {item!r}')
            self.errors.append((item, e))

    def __bool__(self):
        return bool(self.errors)

    def raise_if_any(self, message='Ошибки при обработке'):
        if self.errors:
            errors = []
            for item, error in self.errors:
                errors.append(error)
            raise ExceptionGroup(message, errors)


def read_sales(path, collector=None):
    if collector is None:
        collector = ErrorCollector(ValueError)

    header_found = False
    with open(path, encoding='utf-8') as file:
        for number, line in enumerate(file, 1):
            text = line.rstrip('\r\n')
            row = text.strip()
            if not row or row.startswith('#'):
                continue
            if not header_found:
                header_found = True
                continue

            sale = None
            with collector.catch((number, text)):
                day, category, product, qty, price = row.split(',')
                qty = int(qty)
                price = float(price)
                sale = {'date': day, 'category': category, 'product': product,
                        'qty': qty, 'price': price}
            if sale is not None:
                yield sale


# В старом списке errors лежали только номер и текст строки.
# Здесь дополнительно хранится само исключение с заметкой. После чтения
# можно получить все ошибки сразу через raise_if_any и разобрать их по типам.


if __name__ == '__main__':
    def process(x):
        if x < 0:
            raise ValueError(f'отрицательное число {x}')
        if x == 0:
            raise ZeroDivisionError('деление на ноль')
        return 10 / x

    collector = ErrorCollector(ValueError, ZeroDivisionError)
    results = []
    for x in [5, -1, 2, 0, -7]:
        with collector.catch(x):
            results.append(process(x))

    assert results == [2.0, 5.0] and bool(collector)
    assert [item for item, _ in collector.errors] == [-1, 0, -7]
    assert collector.errors[0][1].__notes__ == ['при обработке -1']

    try:
        with ErrorCollector(ValueError).catch('x'):
            raise TypeError('не наш тип')
        assert False
    except TypeError:
        pass

    got = {}
    try:
        collector.raise_if_any()
    except* ValueError as eg:
        got['value'] = len(eg.exceptions)
    except* ZeroDivisionError as eg:
        got['zero'] = len(eg.exceptions)
    assert got == {'value': 2, 'zero': 1}

    ErrorCollector().raise_if_any()          # ошибок нет, ничего не происходит

    empty = ErrorCollector()
    assert not empty
    with empty.catch('x'):
        raise RuntimeError('ошибка по умолчанию')
    assert empty and isinstance(empty.errors[0][1], RuntimeError)

    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / 'sales.csv'
        path.write_text(
            '# продажи\ndate,category,product,qty,price\n\n'
            '2026-10-01,food,tea,no,120.50\n'
            '2026-10-01,food,tea,3,120.50\n'
            '2026-10-02,books,Dune\n',
            encoding='utf-8',
        )

        bad_rows = ErrorCollector(ValueError)
        assert list(read_sales(path, bad_rows)) == [
            {'date': '2026-10-01', 'category': 'food',
             'product': 'tea', 'qty': 3, 'price': 120.5}
        ]
        assert [item[0] for item, error in bad_rows.errors] == [4, 6]
        assert bad_rows.errors[0][0][1] == '2026-10-01,food,tea,no,120.50'
        assert bad_rows.errors[0][1].__notes__ == [
            "при обработке (4, '2026-10-01,food,tea,no,120.50')"
        ]
