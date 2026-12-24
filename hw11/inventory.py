from contextlib import contextmanager


class InventoryError(Exception):
    pass


class UnknownItemError(InventoryError, LookupError):
    def __init__(self, sku):
        self.sku = sku
        super().__init__(f'Товар {sku!r} не найден')


class InsufficientStockError(InventoryError):
    def __init__(self, sku, requested, available):
        self.sku = sku
        self.requested = requested
        self.available = available
        super().__init__(f'Товар {sku!r}: нужно {requested}, в наличии {available}')

    @property
    def shortage(self):
        return self.requested - self.available


class InvalidQuantityError(InventoryError, ValueError):
    pass


class Inventory:
    def __init__(self):
        self.stock = {}

    def _check_qty(self, qty):
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            raise InvalidQuantityError(f'Количество должно быть целым и больше нуля: {qty!r}')

    def add(self, sku, qty):
        self._check_qty(qty)
        self.stock[sku] = self.stock.get(sku, 0) + qty

    def remove(self, sku, qty):
        self._check_qty(qty)
        available = self.quantity(sku)
        if qty > available:
            raise InsufficientStockError(sku, qty, available)
        self.stock[sku] = available - qty

    def quantity(self, sku):
        if sku not in self.stock:
            raise UnknownItemError(sku) from None
        return self.stock[sku]

    @contextmanager
    def transaction(self):
        old_stock = self.stock.copy()
        try:
            yield
        except BaseException:
            self.stock = old_stock
            raise


if __name__ == '__main__':
    inv = Inventory()
    inv.add('apple', 10)
    inv.add('pear', 3)
    inv.add('apple', 5)
    assert inv.quantity('apple') == 15

    for bad in (0, -1, 2.5, '3', True):
        try:
            inv.add('apple', bad)
            assert False, f'ожидали InvalidQuantityError для {bad!r}'
        except InvalidQuantityError as e:
            assert isinstance(e, ValueError) and isinstance(e, InventoryError)

    try:
        inv.remove('kiwi', 1)
        assert False
    except UnknownItemError as e:
        assert e.sku == 'kiwi' and isinstance(e, LookupError) and 'kiwi' in str(e)
        assert e.__suppress_context__ or e.__context__ is None

    try:
        inv.remove('pear', 5)
        assert False
    except InsufficientStockError as e:
        assert (e.sku, e.requested, e.available, e.shortage) == ('pear', 5, 3, 2)
    assert inv.quantity('pear') == 3

    with inv.transaction():
        inv.remove('apple', 5)
        inv.add('kiwi', 7)
    assert inv.quantity('apple') == 10 and inv.quantity('kiwi') == 7

    try:
        with inv.transaction():
            inv.remove('apple', 4)
            inv.add('plum', 2)
            inv.remove('pear', 100)
        assert False
    except InsufficientStockError:
        pass
    assert inv.quantity('apple') == 10 and inv.quantity('pear') == 3
    try:
        inv.quantity('plum')            # plum добавили внутри отмененной транзакции
        assert False
    except UnknownItemError:
        pass

    try:
        with inv.transaction():
            inv.remove('apple', 1)
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    assert inv.quantity('apple') == 10

    with inv.transaction():
        inv.remove('apple', 1)
        try:
            with inv.transaction():
                inv.remove('apple', 2)
                inv.remove('pear', 100)
        except InsufficientStockError:
            pass
        assert inv.quantity('apple') == 9      # откатилось только -2
    assert inv.quantity('apple') == 9

    try:
        with inv.transaction():
            inv.remove('apple', 1)
            with inv.transaction():
                inv.remove('apple', 1)
            raise RuntimeError
    except RuntimeError:
        pass
    assert inv.quantity('apple') == 9          # откатилось все

    inv.remove('pear', 3)
    assert inv.quantity('pear') == 0

    try:
        inv.remove('pear', False)
        assert False
    except InvalidQuantityError:
        pass
    assert inv.quantity('pear') == 0
