"""Shared console prompts, menus, and patient selection."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Callable, Iterator

from src.exceptions import MedicationSafetyError, PatientNotFoundError, ValidationError
from src.services.patient_service import PatientService


@dataclass(frozen=True)
class MenuOption:
    label: str
    action: Callable[[], None]


def prompt_user(label: str) -> str:
    return input(label).strip()


def prompt_optional(label: str) -> str | None:
    return prompt_user(label) or None


@contextmanager
def reported_errors(prefix: str = "") -> Iterator[None]:
    try:
        yield
    except (MedicationSafetyError, PermissionError) as error:
        print(f"{prefix}{error}")


def run_menu(
    options: list[MenuOption],
    exit_label: str,
    show_header: Callable[[], None],
    is_open: Callable[[], bool] = lambda: True,
) -> None:
    exit_choice = str(len(options) + 1)
    choices = {str(number): option for number, option in enumerate(options, 1)}
    while is_open():
        show_header()
        for number, option in choices.items():
            print(f"{number}. {option.label}")
        print(f"{exit_choice}. {exit_label}")
        choice = prompt_user("Enter choice: ")
        if choice == exit_choice:
            return
        option = choices.get(choice)
        if option is None:
            print("Invalid option.")
            continue
        with reported_errors():
            option.action()


def resolve_selected_or_searched_patient_id(patients: PatientService) -> int | None:
    selected = patients.selected_patient()
    if selected:
        return selected.patient_id
    try:
        return patients.search_patient(prompt_user("Patient ID: ")).patient_id
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return None
