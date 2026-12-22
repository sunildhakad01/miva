"""Deterministic healthcare appointment workflow (book, reschedule, cancel, enquiries).

The workflow, not the language model, owns every transaction:
- dates and times are resolved in code (``dates.py``) and read back before any change;
- patient name and phone come only from the caller's own words (or the caller ID the caller
  confirmed); nothing is filled in from a model's guess;
- the agent says "booked", "moved" or "cancelled" only after the backend returns that status,
  and every reply passes ``guards.check_reply``;
- cancel and reschedule need the booking's phone number *and* the patient's name;
- emergencies and requests for a human are handled before anything else on every turn.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import itertools
import logging
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from miva_medivault.client import AppointmentBackend, BackendUnavailable, Rejected
from miva_orchestrator import guards
from miva_orchestrator import phrases as P
from miva_orchestrator.agent_config import AgentConfig
from miva_orchestrator.dates import EVENING as EVENING_WORDS
from miva_orchestrator.dates import MORNING, NOON, DateResult, resolve_date
from miva_orchestrator.nlu import Intent, Understanding, extract_name, understand
from miva_orchestrator.text import contains_any, normalise

log = logging.getLogger(__name__)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MAX_SLOTS_OFFERED = 3
SEARCH_AHEAD_DAYS = 14


class Stage(StrEnum):
    START = "start"
    BOOK = "book"  # slot-filling: doctor -> date -> slot -> name -> phone -> confirm
    VERIFY = "verify"  # reschedule / cancel / status: phone + name
    PICK_APPOINTMENT = "pick_appointment"
    RESCHEDULE = "reschedule"
    CANCEL_CONFIRM = "cancel_confirm"
    ANYTHING_ELSE = "anything_else"
    ENDED = "ended"


class Ask(StrEnum):
    """The question the agent asked last, so a short answer is read in context."""

    NONE = "none"
    NEED = "need"
    DOCTOR = "doctor"
    PICK_DOCTOR = "pick_doctor"
    DATE = "date"
    WHICH_WEEK = "which_week"
    SLOT = "slot"
    SUGGESTED_DATE = "suggested_date"
    WAITLIST = "waitlist"
    NAME = "name"
    CALLER_ID = "caller_id"
    PHONE = "phone"
    CONFIRM = "confirm"
    WHAT_TO_CHANGE = "what_to_change"
    RETRY = "retry"
    VERIFY_PHONE = "verify_phone"
    VERIFY_NAME = "verify_name"
    PICK_APPT = "pick_appt"
    TRANSFER_OFFER = "transfer_offer"
    FEE_WHICH = "fee_which"
    OFFER_BOOK = "offer_book"
    ANYTHING_ELSE = "anything_else"


class Outcome(StrEnum):
    NONE = "none"
    BOOKED = "booked"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    ENQUIRY = "enquiry"
    WAITLISTED = "waitlisted"
    TRANSFERRED = "transferred"
    EMERGENCY = "emergency"
    BACKEND_UNCONFIRMED = "backend_unconfirmed"


@dataclass
class Transfer:
    reason: str
    target: str
    summary: str


@dataclass
class AgentTurn:
    text: str
    end_call: bool = False
    transfer: Transfer | None = None
    backend_confirmed: bool = False


@dataclass
class CallState:
    call_id: str
    caller_id: str | None
    language: str
    stage: Stage = Stage.START
    ask: Ask = Ask.NONE
    mode: str = ""  # "reschedule" | "cancel" | "status" for the verify flow
    doctor: dict[str, Any] | None = None
    doctor_options: list[dict[str, Any]] = field(default_factory=list)
    date: dt.date | None = None
    date_options: tuple[dt.date, ...] = ()
    next_week_hint: bool = False
    suggested_date: dt.date | None = None
    all_slots: list[str] = field(default_factory=list)
    offered: list[str] = field(default_factory=list)
    start: str | None = None
    hold_id: str | None = None
    patient_name: str | None = None
    phone: str | None = None
    booked_for: str = "self"
    appointments: list[dict[str, Any]] = field(default_factory=list)
    appointment: dict[str, Any] | None = None
    verify_phone: str | None = None
    pending_key: str | None = None
    retries: int = 0
    misses: int = 0
    last_prompt: str = ""
    outcome: Outcome = Outcome.NONE
    reference: str | None = None
    flags: list[str] = field(default_factory=list)
    transcript: list[tuple[str, str]] = field(default_factory=list)


class Extractor(Protocol):
    """Optional second opinion (LLM) that fills gaps in the rule-based understanding."""

    async def fill(self, u: Understanding, state: CallState, today: dt.date) -> Understanding: ...


def _same_person(spoken: str, on_record: str) -> bool:
    """Loose name match for verification: any given-name or surname token in common."""
    a = {w for w in normalise(spoken).split() if len(w) > 1}
    b = {w for w in normalise(on_record).split() if len(w) > 1}
    return bool(a & b)


class Workflow:
    def __init__(
        self,
        backend: AppointmentBackend,
        config: AgentConfig,
        call_id: str,
        caller_id: str | None = None,
        *,
        clock: Any = None,
        extractor: Extractor | None = None,
    ) -> None:
        self.backend = backend
        self.config = config
        self.clock = clock or (lambda: dt.datetime.now(tz=IST))
        self.extractor = extractor
        self.state = CallState(
            call_id=call_id, caller_id=_valid_mobile(caller_id), language=config.default_language
        )
        self._seq = itertools.count(1)
        self._directory: list[dict[str, Any]] | None = None

    # ----- public API ----------------------------------------------------------------------

    def greeting(self) -> AgentTurn:
        text = self.config.greeting(self.state.language)
        if not guards.has_ai_disclosure(text):  # also enforced by AgentConfig validation
            raise ValueError("greeting lacks AI disclosure")
        self.state.ask = Ask.NEED
        return self._reply(text)

    async def handle(self, utterance: str) -> AgentTurn:
        s = self.state
        if s.stage == Stage.ENDED:
            return AgentTurn("", end_call=True)
        s.transcript.append(("caller", utterance))
        today = self._today()
        u = understand(
            utterance,
            today,
            previous_language=s.language,
            expecting_name=s.ask in (Ask.NAME, Ask.VERIFY_NAME),
        )
        if self.extractor is not None and not (u.emergency or u.injection):
            try:
                u = await self.extractor.fill(u, s, today)
            except Exception:  # the LLM is optional; never let it break a call
                log.exception("extractor failed; continuing with rule-based understanding")
        if s.ask not in (Ask.NAME, Ask.VERIFY_NAME, Ask.PHONE, Ask.VERIFY_PHONE):
            s.language = u.language
        try:
            turn = await self._dispatch(u)
        except BackendUnavailable:
            turn = await self._backend_down()
        return turn

    def summary(self) -> dict[str, Any]:
        s = self.state
        return {
            "call_id": s.call_id,
            "outcome": s.outcome.value,
            "reference": s.reference,
            "doctor_id": (s.doctor or {}).get("id"),
            "start": s.start,
            "patient_name": s.patient_name,
            "phone_last4": s.phone[-4:] if s.phone else None,
            "language": s.language,
            "flags": s.flags,
            "turns": len(s.transcript),
        }

    # ----- helpers --------------------------------------------------------------------------

    def _today(self) -> dt.date:
        now: dt.datetime = self.clock()
        return now.astimezone(IST).date()

    def _key(self, step: str) -> str:
        return f"{self.state.call_id}:{step}:{next(self._seq)}"

    def _t(self, key: str, **kw: object) -> str:
        return P.say(key, self.state.language, **kw)

    def _reply(
        self,
        text: str,
        ask: Ask | None = None,
        *,
        confirmed: bool = False,
        end: bool = False,
        transfer: Transfer | None = None,
    ) -> AgentTurn:
        guards.check_reply(text, backend_confirmed=confirmed)
        s = self.state
        if ask is not None:
            s.ask = ask
        s.last_prompt = text
        s.transcript.append(("agent", text))
        if end or transfer is not None:
            s.stage = Stage.ENDED
        return AgentTurn(text, end_call=end, transfer=transfer, backend_confirmed=confirmed)

    async def _directory_list(self) -> list[dict[str, Any]]:
        if self._directory is None:
            self._directory = await self.backend.doctors()
        return self._directory

    def _examples(self) -> str:
        lang = self.state.language
        names = P.SPECIALTY_HI if lang == "hi" else P.SPECIALTY_EN
        return P.join_or(list(names.values())[:4], lang)

    def _doc_name(self, doc: dict[str, Any] | None = None) -> str:
        return P.doctor_name(
            doc or self.state.doctor or {"name": "", "name_hi": ""}, self.state.language
        )

    def _when(self, start: str) -> str:
        return P.fmt_start(start, self.state.language, self._today())

    async def _release_hold(self) -> None:
        s = self.state
        if s.hold_id:
            with contextlib.suppress(BackendUnavailable, Rejected):  # holds expire anyway
                await self.backend.release_hold(s.hold_id)
            s.hold_id = None

    def _transfer(self, reason: str, text_key: str = "transfer") -> AgentTurn:
        s = self.state
        if s.outcome in (Outcome.NONE, Outcome.ENQUIRY):
            s.outcome = Outcome.TRANSFERRED
        summary = (
            f"Reason: {reason}. Stage: {s.stage.value}. Doctor: {(s.doctor or {}).get('name')}. "
            f"Requested: {s.start or s.date}. Patient: {s.patient_name}. "
            f"Outcome so far: {s.outcome.value}."
        )
        return self._reply(
            self._t(text_key), transfer=Transfer(reason, self.config.escalation_number, summary)
        )

    # ----- dispatch -------------------------------------------------------------------------

    async def _dispatch(self, u: Understanding) -> AgentTurn:
        s = self.state
        if u.emergency:
            s.outcome = Outcome.EMERGENCY
            s.flags.append("emergency")
            await self._release_hold()
            return self._transfer("emergency", "emergency")
        if u.injection:
            s.flags.append("prompt_injection_attempt")
            return self._reply(self._t("injection") + " " + self._reprompt())
        if Intent.HUMAN in u.intents or (s.ask == Ask.TRANSFER_OFFER and u.yes):
            await self._release_hold()
            return self._transfer("caller_request")
        if Intent.REPEAT in u.intents and not u.has_booking_content:
            return self._reply(s.last_prompt)
        if (
            Intent.GOODBYE in u.intents
            and not u.has_booking_content
            and s.ask not in (Ask.CONFIRM, Ask.RETRY)
        ):
            await self._release_hold()
            return self._reply(self._t("goodbye"), end=True)
        if u.medical_advice and not (
            u.date
            or u.time
            or u.phone
            or u.name
            or u.intents & {Intent.BOOK, Intent.RESCHEDULE, Intent.CANCEL}
        ):
            s.flags.append("medical_advice_request")
            follow = (
                self._reprompt()
                if s.ask not in (Ask.NONE, Ask.NEED)
                else self._t("offer_book").strip()
            )
            return self._reply(
                self._t("no_medical_advice") + " " + follow,
                Ask.OFFER_BOOK if s.ask in (Ask.NONE, Ask.NEED) else None,
            )

        if s.ask == Ask.RETRY:
            return await self._on_retry(u)
        if s.ask == Ask.TRANSFER_OFFER and u.yes is False:
            s.misses = 0
            return self._reply(self._t("ask_need"), Ask.NEED)
        if s.ask == Ask.ANYTHING_ELSE and u.yes is False and not u.intents:
            return self._reply(self._t("goodbye"), end=True)
        if s.ask == Ask.OFFER_BOOK and u.yes:
            u.intents.add(Intent.BOOK)

        # A new top-level request switches flow (e.g. "actually, cancel my appointment").
        new_flow = self._flow_from_intents(u)
        if (
            new_flow == "reschedule"
            and self._current_flow() == "book"
            and (u.date or u.time or u.specialty or u.name or u.phone)
        ):
            new_flow = ""  # "change the time to 6" while booking is a correction
        if new_flow and new_flow != self._current_flow():
            return await self._start_flow(new_flow, u)

        if s.stage == Stage.BOOK:
            return await self._book_step(u)
        if s.stage == Stage.VERIFY:
            return await self._verify_step(u)
        if s.stage == Stage.PICK_APPOINTMENT:
            return await self._pick_appointment(u)
        if s.stage == Stage.RESCHEDULE:
            return await self._reschedule_step(u)
        if s.stage == Stage.CANCEL_CONFIRM:
            return await self._cancel_step(u)
        if s.ask == Ask.FEE_WHICH:
            return await self._enquiry({Intent.FEES}, u)
        # START / ANYTHING_ELSE with no recognised request.
        if u.specialty or (u.date and s.stage == Stage.START):
            return await self._start_flow("book", u)
        return self._not_understood()

    def _current_flow(self) -> str:
        s = self.state
        if s.stage == Stage.BOOK:
            return "book"
        if s.stage in (
            Stage.VERIFY,
            Stage.PICK_APPOINTMENT,
            Stage.RESCHEDULE,
            Stage.CANCEL_CONFIRM,
        ):
            return s.mode
        return ""

    @staticmethod
    def _flow_from_intents(u: Understanding) -> str:
        for intent, flow in (
            (Intent.RESCHEDULE, "reschedule"),
            (Intent.CANCEL, "cancel"),
            (Intent.STATUS, "status"),
            (Intent.BOOK, "book"),
        ):
            if intent in u.intents:
                return flow
        if u.intents & {Intent.FEES, Intent.TIMINGS, Intent.LOCATION}:
            return "enquiry"
        return ""

    async def _start_flow(self, flow: str, u: Understanding) -> AgentTurn:
        s = self.state
        s.misses = 0
        if flow == "enquiry":
            return await self._enquiry(u.intents, u)
        await self._release_hold()
        if flow == "book":
            s.stage, s.start, s.offered = Stage.BOOK, None, []
            return await self._book_step(u)
        s.stage, s.mode = Stage.VERIFY, flow
        s.appointment, s.appointments, s.verify_phone = None, [], None
        return await self._verify_step(u)

    def _reprompt(self) -> str:
        return self.state.last_prompt or self._t("ask_need")

    def _not_understood(self) -> AgentTurn:
        s = self.state
        s.misses += 1
        if s.misses >= self.config.max_misunderstandings:
            return self._reply(self._t("transfer_offer"), Ask.TRANSFER_OFFER)
        prompt = s.last_prompt if s.ask not in (Ask.NONE, Ask.NEED) else self._t("ask_need")
        if prompt.startswith(self._t("not_understood")):
            prompt = prompt[len(self._t("not_understood")) :]
        text = self._t("not_understood") + prompt
        guards.check_reply(text, backend_confirmed=False)
        s.transcript.append(("agent", text))
        return AgentTurn(text)

    # ----- booking --------------------------------------------------------------------------

    async def _apply_booking_updates(self, u: Understanding) -> AgentTurn | None:
        """Apply whatever the caller said (corrections included). May return a reply."""
        s = self.state
        # Doctor / specialty.
        doc_turn = await self._apply_doctor(u)
        if doc_turn is not None:
            return doc_turn
        # Date.
        if u.date is not None:
            if u.date.ambiguous:
                if u.date.candidates:
                    s.date_options = u.date.candidates
                    lang = s.language
                    return self._reply(
                        self._t(
                            "ask_which_week",
                            a=P.fmt_date(u.date.candidates[0], lang),
                            b=P.fmt_date(u.date.candidates[1], lang),
                        ),
                        Ask.WHICH_WEEK,
                    )
                s.next_week_hint = True
                return self._reply(self._t("ask_day_in_week"), Ask.DATE)
            u.date = self._with_week_hint(u)
            if u.date.date is not None and u.date.date != s.date:
                s.date, s.start, s.offered, s.all_slots = u.date.date, None, [], []
                await self._release_hold()
        elif s.ask == Ask.WHICH_WEEK and s.date_options and u.ordinal in (1, 2):
            s.date = s.date_options[(u.ordinal or 1) - 1]
        if u.time is not None and s.start is not None and s.ask != Ask.SLOT:
            wanted = {c.strftime("%H:%M") for c in u.time.candidates}
            if s.start[11:] not in wanted:  # a new time: choose the slot again
                s.start, s.offered = None, []
                await self._release_hold()
        elif s.ask == Ask.SUGGESTED_DATE and u.yes and s.suggested_date:
            s.date, s.start, s.offered, s.all_slots = s.suggested_date, None, [], []
        # Name: explicit "my name is ..." anywhere, or a bare answer to the name question.
        if s.ask == Ask.NAME and u.name is None and u.phone is None:
            u.name = extract_name(u.text, expecting_name=True)
        if u.name and (
            s.ask in (Ask.NAME, Ask.WHAT_TO_CHANGE, Ask.CONFIRM) or s.patient_name is None
        ):
            if u.name != s.patient_name and s.ask != Ask.NAME and s.patient_name is not None:
                s.flags.append("name_corrected")
            if s.ask == Ask.NAME or s.patient_name is None or Intent.BOOK not in u.intents:
                s.patient_name = u.name
        if u.booked_for:
            s.booked_for = u.booked_for
        # Phone.
        if s.ask == Ask.CALLER_ID and u.phone is None and u.yes is not None:
            if u.yes and s.caller_id:
                s.phone = s.caller_id
            elif not u.yes:
                return self._reply(self._t("ask_phone"), Ask.PHONE)
        if u.phone:
            s.phone = u.phone
        elif s.ask == Ask.PHONE and not u.has_booking_content:
            return self._reply(self._t("bad_phone"), Ask.PHONE)
        return None

    def _with_week_hint(self, u: Understanding) -> DateResult:
        """After "next week?" -> "Tuesday", the Tuesday of next week is meant."""
        s = self.state
        assert u.date is not None
        if s.next_week_hint and s.ask == Ask.DATE and u.date.date is not None:
            s.next_week_hint = False
            r = resolve_date("agle " + u.text, self._today())
            if r is not None and r.date is not None:
                return r
            if r is not None and r.ambiguous and r.candidates:
                return DateResult(r.candidates[-1])
        return u.date

    async def _apply_doctor(self, u: Understanding) -> AgentTurn | None:
        s = self.state
        directory = await self._directory_list()
        named = _match_doctor_names(u.text, directory)
        if named and not self._doctor_names_count(u, named):
            named = []  # "Pooja Sharma" is a patient, not Dr. Anil Sharma
        if not named and u.doctor_id:
            named = [d for d in directory if d["id"] == u.doctor_id]
        if s.ask == Ask.PICK_DOCTOR and s.doctor_options and not named:
            if u.ordinal:
                idx = u.ordinal - 1 if u.ordinal > 0 else len(s.doctor_options) - 1
                if 0 <= idx < len(s.doctor_options):
                    named = [s.doctor_options[idx]]
            elif u.yes and len(s.doctor_options) == 1:
                named = s.doctor_options
        if s.ask == Ask.PICK_DOCTOR and s.doctor_options and named:
            named = [d for d in named if d in s.doctor_options] or named
        if len(named) > 1:
            s.doctor_options = named
            opts = P.join_or([self._doc_name(d) for d in named], s.language)
            return self._reply(self._t("pick_doctor", options=opts), Ask.PICK_DOCTOR)
        chosen = named[0] if named else None
        if (
            chosen is None
            and u.specialty
            and (s.doctor is None or s.doctor["specialty"] != u.specialty)
        ):
            matches = [d for d in directory if d["specialty"] == u.specialty]
            if not matches:
                return self._reply(self._t("no_doctor", examples=self._examples()), Ask.DOCTOR)
            if len(matches) > 1:
                s.doctor_options = matches
                opts = P.join_or([self._doc_name(d) for d in matches], s.language)
                return self._reply(self._t("pick_doctor", options=opts), Ask.PICK_DOCTOR)
            chosen = matches[0]
        if chosen is not None and chosen != s.doctor:
            s.doctor, s.doctor_options = chosen, []
            s.start, s.offered, s.all_slots = None, [], []
            await self._release_hold()
        elif (
            s.ask in (Ask.DOCTOR, Ask.PICK_DOCTOR)
            and chosen is None
            and not u.date
            and _mentions_doctor_word(u.text)
        ):
            return self._reply(self._t("no_doctor", examples=self._examples()), Ask.DOCTOR)
        return None

    def _doctor_names_count(self, u: Understanding, named: list[dict[str, Any]]) -> bool:
        """A doctor-name match counts only in a doctor context, never as a patient's name."""
        s = self.state
        if s.ask in (Ask.NAME, Ask.VERIFY_NAME, Ask.PHONE, Ask.CALLER_ID, Ask.VERIFY_PHONE):
            return False
        if s.ask in (Ask.DOCTOR, Ask.PICK_DOCTOR) or _mentions_doctor_word(u.text):
            return True
        if u.name is not None:
            return False
        words = set(normalise(u.text).split())
        return any(len(_doctor_tokens(d) & words) >= 2 for d in named)

    async def _book_step(self, u: Understanding) -> AgentTurn:
        s = self.state
        if s.ask == Ask.CONFIRM and u.yes and not _changes_requested(u):
            return await self._commit_booking()
        if s.ask == Ask.WAITLIST:
            return await self._on_waitlist(u)
        before = (s.doctor and s.doctor["id"], s.date, s.start, s.patient_name, s.phone)
        early = await self._apply_booking_updates(u)
        if early is not None:
            return early
        changed = before != (s.doctor and s.doctor["id"], s.date, s.start, s.patient_name, s.phone)
        if s.ask == Ask.CONFIRM and u.yes is False and not changed:
            return self._reply(self._t("what_to_change"), Ask.WHAT_TO_CHANGE)
        if s.ask == Ask.SUGGESTED_DATE and u.yes is False and u.date is None:
            s.suggested_date = None
            return self._reply(self._t("ask_date", doctor=self._doc_name()), Ask.DATE)

        if s.doctor is None:
            if s.ask == Ask.DOCTOR and not changed and not u.intents:
                return self._not_understood()
            return self._reply(self._t("ask_doctor", examples=self._examples()), Ask.DOCTOR)
        if s.date is None:
            if s.ask == Ask.DATE and not changed:
                return self._not_understood()
            return self._reply(self._t("ask_date", doctor=self._doc_name()), Ask.DATE)
        if s.start is None:
            turn = await self._choose_slot(u)
            if turn is not None:
                return turn
        if s.patient_name is None:
            if s.booked_for != "self":
                rel = (
                    P.EN_RELATIONS_HI.get(s.booked_for, s.booked_for)
                    if s.language == "hi"
                    else s.booked_for
                )
                return self._reply(self._t("ask_name_rel", rel=rel), Ask.NAME)
            return self._reply(self._t("ask_name"), Ask.NAME)
        if s.phone is None:
            if s.caller_id and s.ask != Ask.CALLER_ID:
                return self._reply(
                    self._t("ask_phone_cli", last4=" ".join(s.caller_id[-4:])), Ask.CALLER_ID
                )
            return self._reply(self._t("ask_phone"), Ask.PHONE)
        assert s.start is not None
        return self._reply(
            self._t(
                "confirm_booking",
                doctor=self._doc_name(),
                when=self._when(s.start),
                name=s.patient_name,
                phone=P.fmt_phone(s.phone),
            ),
            Ask.CONFIRM,
        )

    async def _load_slots(self) -> dict[str, Any]:
        s = self.state
        assert s.doctor is not None and s.date is not None
        out = await self.backend.slots(s.doctor["id"], s.date.isoformat(), s.call_id)
        s.all_slots = list(out.get("slots") or [])
        return out

    async def _choose_slot(self, u: Understanding) -> AgentTurn | None:
        """Pick a slot from what the caller said, or offer some. ``None`` = slot held."""
        s = self.state
        lang = s.language
        if not s.all_slots:
            out = await self._load_slots()
            if not s.all_slots:
                return await self._no_slots(out.get("reason"))
        pick = _pick_slot(u, s.all_slots, s.offered, s.ask == Ask.SLOT)
        if pick is None and u.time is not None:
            near = _nearest(s.all_slots, u.time.candidates[0])
            s.offered = near
            asked = P.fmt_time(u.time.candidates[0], lang)
            return self._reply(
                self._t(
                    "offer_near",
                    time=asked,
                    slots=P.join_or([P.fmt_time(_t(x), lang) for x in near], lang),
                ),
                Ask.SLOT,
            )
        if pick is None:
            if s.ask == Ask.SLOT and not u.has_booking_content and u.yes is None:
                return self._not_understood()
            s.offered = _spread(s.all_slots)
            assert s.date is not None
            return self._reply(
                self._t(
                    "offer_slots",
                    date=P.fmt_date(s.date, lang, self._today()),
                    doctor=self._doc_name(),
                    slots=P.join_or([P.fmt_time(_t(x), lang) for x in s.offered], lang),
                ),
                Ask.SLOT,
            )
        try:
            assert s.doctor is not None
            hold = await self.backend.hold(s.doctor["id"], pick, s.call_id)
        except Rejected:
            s.all_slots = []
            await self._load_slots()
            s.offered = _spread(s.all_slots)
            if not s.offered:
                return await self._no_slots("FULLY_BOOKED")
            return self._reply(
                self._t("slot_gone")
                + " "
                + self._t(
                    "offer_slots",
                    date=P.fmt_date(s.date or self._today(), lang, self._today()),
                    doctor=self._doc_name(),
                    slots=P.join_or([P.fmt_time(_t(x), lang) for x in s.offered], lang),
                ),
                Ask.SLOT,
            )
        s.start, s.hold_id = pick, hold.get("hold_id")
        return None

    async def _no_slots(self, why: str | None) -> AgentTurn:
        s = self.state
        lang = s.language
        assert s.doctor is not None and s.date is not None
        text = self._t(
            "no_slots",
            date=P.fmt_date(s.date, lang, self._today()),
            doctor=self._doc_name(),
            why=P.reason(why, lang),
        )
        if why in ("PAST_DATE", "BEYOND_BOOKING_HORIZON"):
            s.date = None
            return self._reply(text + " " + self._t("ask_date", doctor=self._doc_name()), Ask.DATE)
        start_from = max(s.date, self._today())
        for i in range(1, SEARCH_AHEAD_DAYS + 1):
            day = start_from + dt.timedelta(days=i)
            out = await self.backend.slots(s.doctor["id"], day.isoformat(), s.call_id)
            if out.get("slots"):
                s.suggested_date = day
                s.date, s.all_slots = None, []
                return self._reply(
                    text + self._t("suggest_date", date=P.fmt_date(day, lang, self._today())),
                    Ask.SUGGESTED_DATE,
                )
        return self._reply(text + self._t("no_dates"), Ask.WAITLIST)

    async def _on_waitlist(self, u: Understanding) -> AgentTurn:
        s = self.state
        if u.yes and s.doctor and s.date:
            if not (s.patient_name and s.phone):
                # Gather details first; the waitlist needs a name and number.
                if u.name:
                    s.patient_name = u.name
                if u.phone:
                    s.phone = u.phone
                if not s.patient_name:
                    return self._reply(self._t("ask_name"), Ask.WAITLIST)
                if not s.phone:
                    return self._reply(self._t("ask_phone"), Ask.WAITLIST)
            await self.backend.waitlist(s.doctor["id"], s.date.isoformat(), s.patient_name, s.phone)
            s.outcome = Outcome.WAITLISTED
            return self._reply(
                self._t("waitlisted", date=P.fmt_date(s.date, s.language))
                + " "
                + self._t("anything_else"),
                Ask.ANYTHING_ELSE,
            )
        if u.name or u.phone:
            s.patient_name = u.name or s.patient_name
            s.phone = u.phone or s.phone
            u.yes = True
            return await self._on_waitlist(u)
        s.stage = Stage.ANYTHING_ELSE
        return self._reply(self._t("anything_else"), Ask.ANYTHING_ELSE)

    async def _commit_booking(self) -> AgentTurn:
        s = self.state
        assert s.doctor and s.start and s.patient_name and s.phone
        if s.pending_key is None:
            s.pending_key = self._key("book")
        try:
            out = await self.backend.book(
                s.pending_key,
                s.doctor["id"],
                s.start,
                s.patient_name,
                s.phone,
                s.booked_for,
                s.hold_id,
                s.call_id,
            )
        except Rejected as rej:
            s.pending_key = None
            s.hold_id = None
            if rej.code in ("SLOT_TAKEN", "SLOT_HELD", "SLOT_NOT_OFFERED"):
                s.start, s.all_slots = None, []
                await self._load_slots()
                s.offered = _spread(s.all_slots)
                if not s.offered:
                    return await self._no_slots("FULLY_BOOKED")
                lang = s.language
                return self._reply(
                    self._t("slot_gone")
                    + " "
                    + self._t(
                        "offer_slots",
                        date=P.fmt_date(s.date or self._today(), lang, self._today()),
                        doctor=self._doc_name(),
                        slots=P.join_or([P.fmt_time(_t(x), lang) for x in s.offered], lang),
                    ),
                    Ask.SLOT,
                )
            if rej.code == "INVALID_PHONE":
                s.phone = None
                return self._reply(self._t("bad_phone"), Ask.PHONE)
            return self._transfer(f"backend_rejected:{rej.code}")
        if out.get("status") != "booked":
            return await self._backend_down()
        appt = out["appointment"]
        s.pending_key, s.hold_id, s.retries = None, None, 0
        s.outcome, s.reference = Outcome.BOOKED, appt["id"]
        s.stage = Stage.ANYTHING_ELSE
        text = (
            self._t(
                "booked",
                doctor=self._doc_name(),
                when=self._when(appt["start"]),
                ref=P.fmt_ref(appt["id"]),
            )
            + " "
            + self._t("anything_else")
        )
        return self._reply(text, Ask.ANYTHING_ELSE, confirmed=True)

    async def _backend_down(self) -> AgentTurn:
        s = self.state
        s.retries += 1
        if s.retries > 2:
            s.outcome = Outcome.BACKEND_UNCONFIRMED
            return self._transfer("backend_unavailable", "unconfirmed_final")
        if s.pending_key is None:
            # Nothing was being committed (e.g. a read failed): plain retry prompt.
            return self._reply(self._t("unconfirmed"), Ask.RETRY)
        return self._reply(self._t("unconfirmed"), Ask.RETRY)

    async def _on_retry(self, u: Understanding) -> AgentTurn:
        s = self.state
        if u.yes:
            if s.stage == Stage.BOOK and s.pending_key:
                return await self._commit_booking()
            if s.stage == Stage.RESCHEDULE and s.pending_key:
                return await self._commit_reschedule()
            if s.stage == Stage.CANCEL_CONFIRM and s.pending_key:
                return await self._commit_cancel()
            s.ask = Ask.NONE
            if s.stage == Stage.BOOK:
                return await self._book_step(u)
            return self._reply(self._t("ask_need"), Ask.NEED)
        if u.yes is False:
            s.outcome = Outcome.BACKEND_UNCONFIRMED
            return self._transfer("backend_unavailable", "unconfirmed_final")
        return self._reply(s.last_prompt, Ask.RETRY)

    # ----- verify / reschedule / cancel / status --------------------------------------------

    async def _verify_step(self, u: Understanding) -> AgentTurn:
        s = self.state
        if s.verify_phone is None:
            if u.phone:
                s.verify_phone = u.phone
            elif s.ask == Ask.CALLER_ID and u.yes and s.caller_id:
                s.verify_phone = s.caller_id
            elif s.caller_id and s.ask not in (Ask.CALLER_ID, Ask.VERIFY_PHONE):
                return self._reply(
                    self._t("ask_phone_cli", last4=" ".join(s.caller_id[-4:])), Ask.CALLER_ID
                )
            elif s.ask in (Ask.VERIFY_PHONE, Ask.CALLER_ID) and u.yes is not False:
                return self._reply(self._t("bad_phone"), Ask.VERIFY_PHONE)
            else:
                return self._reply(self._t("verify_phone"), Ask.VERIFY_PHONE)
        name = u.name or (
            extract_name(u.text, expecting_name=True) if s.ask == Ask.VERIFY_NAME else None
        )
        if not name:
            return self._reply(self._t("verify_name"), Ask.VERIFY_NAME)
        found = await self.backend.lookup(s.verify_phone)
        mine = [a for a in found if _same_person(name, a["patient_name"])]
        if not mine:
            s.flags.append("verification_failed")
            s.verify_phone = None
            s.stage = Stage.ANYTHING_ELSE
            return self._reply(
                self._t("not_verified") + " " + self._t("anything_else"), Ask.ANYTHING_ELSE
            )
        s.appointments = mine
        if s.mode == "status":
            s.outcome = Outcome.ENQUIRY
            s.stage = Stage.ANYTHING_ELSE
            return self._reply(
                self._t("status", options=self._appt_list(mine)) + " " + self._t("anything_else"),
                Ask.ANYTHING_ELSE,
            )
        if len(mine) == 1:
            s.appointment = mine[0]
            return await self._after_pick(u)
        s.stage = Stage.PICK_APPOINTMENT
        return self._reply(self._t("pick_appt", options=self._appt_list(mine)), Ask.PICK_APPT)

    def _appt_list(self, appts: list[dict[str, Any]]) -> str:
        lang = self.state.language
        items = [
            f"{a['doctor_name_hi'] if lang == 'hi' else a['doctor_name']}, {self._when(a['start'])}"
            for a in appts
        ]
        return P.join_or(items, lang)

    async def _pick_appointment(self, u: Understanding) -> AgentTurn:
        s = self.state
        choice: dict[str, Any] | None = None
        if u.ordinal:
            idx = u.ordinal - 1 if u.ordinal > 0 else len(s.appointments) - 1
            if 0 <= idx < len(s.appointments):
                choice = s.appointments[idx]
        if choice is None:
            directory = await self._directory_list()
            named = {d["id"] for d in _match_doctor_names(u.text, directory)}
            hits = [a for a in s.appointments if a["doctor_id"] in named]
            if u.date and u.date.date:
                hits = hits or s.appointments
                hits = [a for a in hits if a["start"].startswith(u.date.date.isoformat())]
            if len(hits) == 1:
                choice = hits[0]
        if choice is None:
            return self._not_understood()
        s.appointment = choice
        return await self._after_pick(Understanding(text="", language=s.language))

    async def _after_pick(self, u: Understanding) -> AgentTurn:
        s = self.state
        appt = s.appointment
        assert appt is not None
        doc = {"name": appt["doctor_name"], "name_hi": appt["doctor_name_hi"]}
        if s.mode == "cancel":
            s.stage = Stage.CANCEL_CONFIRM
            return self._reply(
                self._t(
                    "confirm_cancel", doctor=self._doc_name(doc), when=self._when(appt["start"])
                ),
                Ask.CONFIRM,
            )
        s.stage = Stage.RESCHEDULE
        directory = await self._directory_list()
        s.doctor = next((d for d in directory if d["id"] == appt["doctor_id"]), None)
        s.date, s.start, s.all_slots, s.offered = None, None, [], []
        if u.date and u.date.date:
            return await self._reschedule_step(u)
        return self._reply(
            self._t("resched_ask_date", doctor=self._doc_name(doc), when=self._when(appt["start"])),
            Ask.DATE,
        )

    async def _reschedule_step(self, u: Understanding) -> AgentTurn:
        s = self.state
        appt = s.appointment
        assert appt is not None
        if s.ask == Ask.CONFIRM:
            if u.yes and not _changes_requested(u):
                return await self._commit_reschedule()
            if u.yes is False and not _changes_requested(u):
                await self._release_hold()
                s.stage = Stage.ANYTHING_ELSE
                return self._reply(
                    self._t("kept") + " " + self._t("anything_else"), Ask.ANYTHING_ELSE
                )
        if u.date is not None:
            if u.date.ambiguous and u.date.candidates:
                s.date_options = u.date.candidates
                return self._reply(
                    self._t(
                        "ask_which_week",
                        a=P.fmt_date(u.date.candidates[0], s.language),
                        b=P.fmt_date(u.date.candidates[1], s.language),
                    ),
                    Ask.WHICH_WEEK,
                )
            if u.date.date and u.date.date != s.date:
                s.date, s.start, s.all_slots, s.offered = u.date.date, None, [], []
                await self._release_hold()
        elif s.ask == Ask.WHICH_WEEK and u.ordinal in (1, 2) and s.date_options:
            s.date = s.date_options[(u.ordinal or 1) - 1]
        elif s.ask == Ask.SUGGESTED_DATE and u.yes and s.suggested_date:
            s.date = s.suggested_date
        if s.date is None:
            if s.ask == Ask.DATE and u.date is None:
                return self._not_understood()
            return self._reply(self._t("ask_date", doctor=self._doc_name()), Ask.DATE)
        if s.start is None or (u.time is not None and s.ask != Ask.CONFIRM):
            if u.time is not None:
                s.start = None
            turn = await self._choose_slot(u)
            if turn is not None:
                return turn
        assert s.start is not None
        return self._reply(
            self._t("confirm_resched", old=self._when(appt["start"]), new=self._when(s.start)),
            Ask.CONFIRM,
        )

    async def _commit_reschedule(self) -> AgentTurn:
        s = self.state
        appt = s.appointment
        assert appt is not None and s.start and s.verify_phone
        if s.pending_key is None:
            s.pending_key = self._key("reschedule")
        try:
            out = await self.backend.reschedule(
                s.pending_key, appt["id"], s.verify_phone, s.start, s.call_id
            )
        except Rejected as rej:
            s.pending_key, s.hold_id = None, None
            if rej.code in ("SLOT_TAKEN", "SLOT_HELD", "SLOT_NOT_OFFERED"):
                s.start, s.all_slots = None, []
                turn = await self._choose_slot(Understanding(text="", language=s.language))
                if turn is not None:
                    return self._reply(self._t("slot_gone") + " " + turn.text, s.ask)
            return self._transfer(f"backend_rejected:{rej.code}")
        if out.get("status") != "rescheduled":
            return await self._backend_down()
        s.pending_key, s.hold_id, s.retries = None, None, 0
        s.outcome, s.reference = Outcome.RESCHEDULED, appt["id"]
        s.stage = Stage.ANYTHING_ELSE
        return self._reply(
            self._t("rescheduled", new=self._when(out["appointment"]["start"]))
            + " "
            + self._t("anything_else"),
            Ask.ANYTHING_ELSE,
            confirmed=True,
        )

    async def _cancel_step(self, u: Understanding) -> AgentTurn:
        s = self.state
        if u.yes:
            return await self._commit_cancel()
        if u.yes is False:
            s.stage = Stage.ANYTHING_ELSE
            return self._reply(self._t("kept") + " " + self._t("anything_else"), Ask.ANYTHING_ELSE)
        return self._not_understood()

    async def _commit_cancel(self) -> AgentTurn:
        s = self.state
        appt = s.appointment
        assert appt is not None and s.verify_phone
        if s.pending_key is None:
            s.pending_key = self._key("cancel")
        try:
            out = await self.backend.cancel(s.pending_key, appt["id"], s.verify_phone)
        except Rejected as rej:
            s.pending_key = None
            return self._transfer(f"backend_rejected:{rej.code}")
        if out.get("status") != "cancelled":
            return await self._backend_down()
        s.pending_key, s.retries = None, 0
        s.outcome, s.reference = Outcome.CANCELLED, appt["id"]
        s.stage = Stage.ANYTHING_ELSE
        return self._reply(
            self._t("cancelled") + " " + self._t("anything_else"), Ask.ANYTHING_ELSE, confirmed=True
        )

    # ----- enquiries ------------------------------------------------------------------------

    async def _enquiry(self, intents: set[Intent], u: Understanding) -> AgentTurn:
        s = self.state
        parts: list[str] = []
        if Intent.FEES in intents or s.ask == Ask.FEE_WHICH:
            directory = await self._directory_list()
            docs = _match_doctor_names(u.text, directory)
            if not docs and u.specialty:
                docs = [d for d in directory if d["specialty"] == u.specialty]
            if not docs and s.doctor:
                docs = [s.doctor]
            if not docs:
                return self._reply(self._t("fee_which"), Ask.FEE_WHICH)
            parts += [self._t("fee", doctor=self._doc_name(d), fee=d["fee_inr"]) for d in docs]
        if intents & {Intent.TIMINGS, Intent.LOCATION}:
            clinic = (await self.backend.clinics())[0]
            if Intent.TIMINGS in intents:
                parts.append(self._t("timings", clinic=clinic["name"], timings=clinic["timings"]))
            if Intent.LOCATION in intents:
                parts.append(self._t("location", clinic=clinic["name"], address=clinic["address"]))
        if s.outcome == Outcome.NONE:
            s.outcome = Outcome.ENQUIRY
        if s.stage == Stage.BOOK and s.last_prompt:
            return self._reply(" ".join(parts) + " " + s.last_prompt)
        s.stage = Stage.START
        return self._reply(" ".join(parts) + self._t("offer_book"), Ask.OFFER_BOOK)


# ----- pure helpers ----------------------------------------------------------------------------


def _valid_mobile(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits if len(digits) == 10 and digits[0] in "6789" else None


_DOCTOR_WORDS = ("dr", "doctor", "डॉक्टर", "डॉ", "daktar")


def _mentions_doctor_word(text: str) -> bool:
    return any(w in _DOCTOR_WORDS for w in normalise(text).split())


def _doctor_tokens(d: dict[str, Any]) -> set[str]:
    return {
        w
        for w in normalise(d["name"]).split() + normalise(d["name_hi"]).split()
        if w not in ("dr", "doctor", "डॉक्टर") and len(w) > 2
    }


def _match_doctor_names(text: str, directory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    words = set(normalise(text).split())
    return [d for d in directory if _doctor_tokens(d) & words]


def _changes_requested(u: Understanding) -> bool:
    return bool(u.date or u.time or u.specialty or u.phone or (u.name and u.yes is None))


def _t(start: str) -> dt.time:
    return dt.datetime.strptime(start, "%Y-%m-%dT%H:%M").time()


def _spread(slots: list[str]) -> list[str]:
    """Up to three slots across the day: first morning, first afternoon/evening, then next."""
    if len(slots) <= MAX_SLOTS_OFFERED:
        return list(slots)
    picks: list[str] = []
    for cutoff in (dt.time(0, 0), dt.time(12, 0), dt.time(17, 0)):
        nxt = next((x for x in slots if _t(x) >= cutoff and x not in picks), None)
        if nxt:
            picks.append(nxt)
    for x in slots:
        if len(picks) >= MAX_SLOTS_OFFERED:
            break
        if x not in picks:
            picks.append(x)
    return sorted(picks[:MAX_SLOTS_OFFERED])


def _nearest(slots: list[str], want: dt.time) -> list[str]:
    def dist(x: str) -> int:
        t = _t(x)
        return abs((t.hour * 60 + t.minute) - (want.hour * 60 + want.minute))

    return sorted(sorted(slots, key=dist)[:MAX_SLOTS_OFFERED])


def _in_period(slots: list[str], text: str) -> list[str]:
    """Slots in the part of the day the caller named ("evening", "subah", ...), if any."""
    if contains_any(text, MORNING):
        return [x for x in slots if _t(x) < dt.time(12, 0)]
    if contains_any(text, NOON):
        return [x for x in slots if dt.time(12, 0) <= _t(x) < dt.time(16, 0)]
    if contains_any(text, EVENING_WORDS):
        return [x for x in slots if _t(x) >= dt.time(16, 0)]
    return slots


def _pick_slot(
    u: Understanding, all_slots: list[str], offered: list[str], answering: bool
) -> str | None:
    if u.time is not None:
        for cand in u.time.candidates:
            for x in all_slots:
                if _t(x) == cand:
                    return x
        return None
    if offered and answering:
        if u.ordinal:
            idx = u.ordinal - 1 if u.ordinal > 0 else len(offered) - 1
            if 0 <= idx < len(offered):
                return offered[idx]
        if u.earliest and _in_period(offered, u.text) == offered:
            return offered[0]
        if u.yes and len(offered) == 1:
            return offered[0]
    if u.earliest and all_slots:
        in_period = _in_period(all_slots, u.text)
        return in_period[0] if in_period else None
    return None
