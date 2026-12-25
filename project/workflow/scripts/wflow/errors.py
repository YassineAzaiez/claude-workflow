"""The one error the workflow raises on purpose: its message is shown to the user as is."""


class WorkflowError(Exception):
    pass
