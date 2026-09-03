from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .config import MEETING_TIMEZONES

# A class attribute named `date` (the field below) shadows the `datetime.date` type
# for every later annotation in the same class body, so reference it by an alias.
Date = date


def camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(part.title() for part in tail)


class Schema(BaseModel):
    model_config = ConfigDict(alias_generator=camel, populate_by_name=True, from_attributes=True)


class DemoLogin(Schema):
    email: str


class MeetingCreate(Schema):
    title: str = Field(min_length=3, max_length=180)
    agenda: str = Field(min_length=3, max_length=5000)
    date: Date | None = None
    start_time: time | None = None
    end_time: time | None = None
    location: str = Field(min_length=2, max_length=255)
    timezone: str | None = None
    date_start: Date | None = None
    date_end: Date | None = None
    slot_start_time: time | None = None
    slot_end_time: time | None = None
    participant_emails: list[str] = Field(default_factory=list)
    participants: list[dict[str, str]] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_fixed_or_poll(self):
        fixed_ok = self.date is not None and self.start_time is not None and self.end_time is not None
        poll_ok = all(
            value is not None
            for value in (self.date_start, self.date_end, self.slot_start_time, self.slot_end_time)
        )
        if not fixed_ok and not poll_ok:
            raise ValueError("Isi tanggal, jam mulai, dan jam selesai, atau rentang window ketersediaan.")
        return self

    @field_validator("end_time")
    @classmethod
    def valid_time(cls, value: time, info):
        start = info.data.get("start_time")
        if start and value <= start:
            raise ValueError("Jam selesai harus setelah jam mulai.")
        if start:
            minutes = (datetime.combine(date.min, value) - datetime.combine(date.min, start)).total_seconds() / 60
            if minutes < 30 or minutes > 360:
                raise ValueError("Durasi meeting harus 30 menit sampai 6 jam.")
        return value

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str | None):
        if value is None:
            return value
        if value not in MEETING_TIMEZONES:
            raise ValueError("Timezone tidak didukung.")
        return value

    @model_validator(mode="after")
    def valid_poll_window(self):
        provided = [self.date_start, self.date_end, self.slot_start_time, self.slot_end_time]
        if all(value is None for value in provided):
            return self
        if not all(value is not None for value in provided):
            raise ValueError("dateStart, dateEnd, slotStartTime, dan slotEndTime harus diisi bersama.")
        if self.date_end < self.date_start:
            raise ValueError("Tanggal akhir harus sama atau setelah tanggal mulai.")
        if (self.date_end - self.date_start).days > 30:
            raise ValueError("Rentang tanggal maksimal 31 hari.")
        start = self.slot_start_time
        end = self.slot_end_time
        if end <= start:
            raise ValueError("Jam akhir window harus setelah jam mulai.")
        for boundary in (start, end):
            if (boundary.hour * 60 + boundary.minute) % 30 != 0:
                raise ValueError("Jam window harus kelipatan 30 menit.")
        minutes = (datetime.combine(date.min, end) - datetime.combine(date.min, start)).total_seconds() / 60
        if minutes < 30 or minutes > 600:
            raise ValueError("Window ketersediaan harus 30 menit sampai 10 jam.")
        return self


def parse_slot_keys(keys: list[str], label: str) -> list[str]:
    valid = []
    for raw in keys:
        value = raw.strip()
        if len(value) != 16 or value[10] != "_":
            raise ValueError(f"{label} tidak valid: {raw}")
        try:
            parsed_date = date.fromisoformat(value[:10])
            parsed_time = time.fromisoformat(value[11:])
        except ValueError as caught:
            raise ValueError(f"{label} tidak valid: {raw}") from caught
        if (parsed_time.hour * 60 + parsed_time.minute) % 30 != 0:
            raise ValueError(f"{label} tidak valid: {raw}")
        valid.append(f"{parsed_date.isoformat()}_{parsed_time.strftime('%H:%M')}")
    return valid


class MeetingSlotsMark(Schema):
    marks: list[str] = Field(default_factory=list)

    @field_validator("marks")
    @classmethod
    def valid_marks(cls, marks: list[str]):
        return parse_slot_keys(marks, "Mark")


class MeetingFinalize(Schema):
    slots: list[str]

    @field_validator("slots")
    @classmethod
    def valid_slots(cls, slots: list[str]):
        return parse_slot_keys(slots, "Slot final")

    @model_validator(mode="after")
    def non_empty(self):
        if not self.slots:
            raise ValueError("Pilih minimal satu slot final.")
        return self


class MeetingResponse(Schema):
    response: Literal["accepted", "declined"]


class AvailabilityToggle(Schema):
    date: date
    start_time: time
    end_time: time

    @field_validator("end_time")
    @classmethod
    def valid_time(cls, value: time, info):
        start = info.data.get("start_time")
        if start and value <= start:
            raise ValueError("Jam selesai harus setelah jam mulai.")
        if start:
            minutes = (datetime.combine(date.min, value) - datetime.combine(date.min, start)).total_seconds() / 60
            if minutes < 30 or minutes > 360:
                raise ValueError("Durasi availability harus 30 menit sampai 6 jam.")
        return value


class UserStatusUpdate(Schema):
    active: bool


class TelegramConfirm(Schema):
    token: str = Field(min_length=20)
    confirmed: bool = True


class DosenCodeLink(Schema):
    google_sub: str = Field(min_length=5)
    google_email: str
    dosen_code: str = Field(min_length=3, max_length=3)


class OtpSend(Schema):
    google_sub: str = Field(min_length=5)
    google_email: str
    dosen_code: str = Field(min_length=3, max_length=3)


class OtpVerify(Schema):
    google_sub: str = Field(min_length=5)
    otp: str


class AdminLogin(Schema):
    email: str
    password: str


class SitaLoginComplete(Schema):
    browser_token: str = Field(min_length=10)
