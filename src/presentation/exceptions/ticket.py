from application.exceptions.base import ApplicationError


class InvalidTicketError(ApplicationError): ...


class ExpiredTicketError(ApplicationError): ...
