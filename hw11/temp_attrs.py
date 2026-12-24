from contextlib import contextmanager


def _class_attribute(obj, name):
    # Ищем атрибут в классе и его родителях.
    for cls in type(obj).__mro__:
        if name in vars(cls):
            return vars(cls)[name]
    return None


@contextmanager
def temporary_attrs(obj, **changes):
    missing = object()
    old_values = []
    # finally нужен, чтобы откатить изменения при ошибке в блоке with
    # или при установке одного из следующих атрибутов.
    try:
        for name, value in changes.items():
            own_attrs = getattr(obj, '__dict__', {})
            old = own_attrs.get(name, missing)
            class_attr = _class_attribute(obj, name)
            # Слоты и свойства хранят значение отдельно от __dict__.
            if hasattr(class_attr, '__set__'):
                old = getattr(obj, name, missing)

            setattr(obj, name, value)
            old_values.append((name, old))

        yield obj
    finally:
        for name, old in reversed(old_values):
            if old is missing:
                try:
                    delattr(obj, name)
                except AttributeError:
                    # Атрибут мог быть уже удалён внутри блока.
                    pass
            else:
                setattr(obj, name, old)


if __name__ == '__main__':
    class Settings:
        debug = False                  # атрибут класса

        def __init__(self):
            self.timeout = 10          # атрибут экземпляра

    s = Settings()
    with temporary_attrs(s, timeout=1, debug=True, region='eu') as obj:
        assert obj is s and (s.timeout, s.debug, s.region) == (1, True, 'eu')
    assert s.timeout == 10 and s.debug is False and not hasattr(s, 'region')
    assert 'debug' not in vars(s)       # атрибут снова берется из класса

    try:
        with temporary_attrs(s, timeout=0):
            raise RuntimeError('упали')
    except RuntimeError:
        pass
    assert s.timeout == 10

    class Slotted:
        __slots__ = ('a',)
        def __init__(self):
            self.a = 1

    sl = Slotted()
    try:
        with temporary_attrs(sl, a=2, b=3):     # b нельзя создать
            assert False, 'тело не должно выполниться'
    except AttributeError:
        pass
    assert sl.a == 1

    import math
    with temporary_attrs(math, pi=3):
        assert math.pi == 3
    assert math.pi != 3

    class Base:
        mode = 'normal'

    class Child(Base):
        pass

    with temporary_attrs(Child, mode='test'):
        assert Child.mode == 'test'
    assert Child.mode == 'normal' and 'mode' not in vars(Child)

    with temporary_attrs(s, timeout=1):
        with temporary_attrs(s, timeout=2):
            assert s.timeout == 2
        assert s.timeout == 1
    assert s.timeout == 10

    class EmptySlot:
        __slots__ = ('value',)

    empty = EmptySlot()
    with temporary_attrs(empty, value=10):
        assert empty.value == 10
    assert not hasattr(empty, 'value')
