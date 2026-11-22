class TaskNotFoundError(ValueError):
    pass


class AssigneeNotFoundError(ValueError):
    pass


class TaskInputError(ValueError):
    pass


class TaskConflictError(ValueError):
    pass


class DepartmentNotFoundError(ValueError):
    pass


class EmployeeNotFoundError(ValueError):
    pass


class DepartmentReferenceError(ValueError):
    pass


class DepartmentConflictError(ValueError):
    pass


class EmployeeConflictError(ValueError):
    pass


class AuthenticationError(ValueError):
    pass


class PermissionDeniedError(ValueError):
    pass


class AccountNotFoundError(ValueError):
    pass


class AccountConflictError(ValueError):
    pass


class EmployeeReferenceError(ValueError):
    pass
