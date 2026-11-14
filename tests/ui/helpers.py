from collections import deque
from unittest import mock

from InquirerPy import inquirer
from InquirerPy.prompts.list import InquirerPyListControl
from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError

KEEP = object()  # "just press Enter": accept the default answer


class _Answer:
    def __init__(self, value):
        self.value = value

    def execute(self):
        return self.value


class FakeInquirer:
    """Stands in for the user at the keyboard, one scripted answer per prompt.

    Unlike a plain mock, choices are run through InquirerPy's real list
    control, so values come back exactly as the real prompt would return them
    (for example, a dataclass value is turned into a dict). Text answers are
    checked by the prompt's validator, as the real prompt would.

    Answers: for a select, the display name of the choice (or KEEP for the
    default); for text, the typed string (or KEEP); for confirm, a bool.
    """

    def __init__(self, *answers):
        self._answers = deque(answers)
        self.messages = []
        self.validators = {}
        self.offered = {}  # prompt message -> names of the choices shown

    def __enter__(self):
        self._patch = mock.patch.multiple(
            inquirer, select=self.select, text=self.text, confirm=self.confirm
        )
        self._patch.start()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self._patch.stop()
        if exc_type is None and self._answers:
            raise AssertionError(f"unused scripted answers: {list(self._answers)}")
        return False

    def _next(self, message):
        self.messages.append(message)
        if not self._answers:
            raise AssertionError(f"no scripted answer left for prompt {message!r}")
        return self._answers.popleft()

    def select(self, message, choices, default=None, **_):
        answer = self._next(message)
        control = InquirerPyListControl(
            choices=choices, default=default, pointer="", marker="",
            marker_pl="", multiselect=False, session_result={},
        )
        self.offered[message] = [choice["name"] for choice in control.choices]
        if answer is not KEEP:
            names = [choice["name"] for choice in control.choices]
            if answer not in names:
                raise AssertionError(f"{answer!r} is not offered in {names}")
            control.selected_choice_index = names.index(answer)
        return _Answer(control.selection["value"])

    def text(self, message, default="", validate=None, **_):
        answer = self._next(message)
        value = default if answer is KEEP else answer
        if validate is not None:
            self.validators[message] = validate
            try:
                validate.validate(Document(value))
            except ValidationError as error:
                raise AssertionError(
                    f"{message!r}: the prompt would reject {value!r} "
                    f"({error.message})"
                ) from None
        return _Answer(value)

    def confirm(self, message, default=False, **_):
        answer = self._next(message)
        return _Answer(default if answer is KEEP else answer)
