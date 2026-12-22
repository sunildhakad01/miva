"""Appointment backend client used by the agent (mock today, MediVault API when access exists)."""

from miva_medivault.client import (
    AppointmentBackend,
    BackendUnavailable,
    HttpAppointmentBackend,
    Rejected,
)

__all__ = ["AppointmentBackend", "BackendUnavailable", "HttpAppointmentBackend", "Rejected"]
