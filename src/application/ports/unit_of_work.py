from .transaction import Transaction


class UnitOfWork:
    def __init__(self):
        self._transactions: list[Transaction] = []

    def add(self, transaction: Transaction) -> None:
        self._transactions.append(transaction)

    async def _complete(self) -> None:
        for transaction in self._transactions:
            await transaction.complete()

    async def _cancel(self) -> None:
        for transaction in self._transactions:
            await transaction.cancel()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            try:
                await self._complete()
            except Exception:
                await self._cancel()
                raise
        else:
            await self._cancel()
