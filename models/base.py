"""Kelas abstrak (ABC), validator terpusat, dan enkapsulasi dasar sistem eco-resort."""

from __future__ import annotations

from abc import ABC, abstractmethod
import re
from typing import Any

from exceptions.custom_exceptions import (
    InvalidNightCountRollbackError,
    InvalidUnitCodeError,
    NegativeValueError,
    ValidationError,
)

_UNIT_CODE_PATTERN = re.compile(r"^(?:ECO|STD|VLA)-[1-9][0-9]{0,2}\s[A-Z]{1,2}$")


def validate_numeric(
    field_name: str,
    value: int | float,
    *,
    allow_zero: bool = False,
) -> float:
    """Memvalidasi masukan numerik (menolak bool, non-numerik, dan negatif)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(
            f"Nilai '{field_name}' harus berupa angka (int/float), bukan {type(value).__name__}."
        )
    numeric = float(value)
    if allow_zero and numeric < 0:
        raise NegativeValueError(field_name, numeric, allow_zero=True)
    if not allow_zero and numeric <= 0:
        raise NegativeValueError(field_name, numeric, allow_zero=False)
    return numeric


def validate_non_empty_text(field_name: str, value: str) -> str:
    """Memastikan teks bukan string kosong."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Kolom '{field_name}' wajib diisi dan tidak boleh kosong.")
    return value.strip()


class FacilitySpec(ABC):
    """Kontrak abstrak untuk komponen fasilitas energi/utilitas internal unit."""

    @abstractmethod
    def get_spec_type(self) -> str:
        """Mengembalikan jenis spesifikasi fasilitas ('solar_eco' / 'grid_hvac')."""

    @abstractmethod
    def get_spec_summary(self) -> str:
        """Mengembalikan ringkasan teknis fasilitas dalam satu baris."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Menserialisasi komponen fasilitas menjadi dictionary JSON."""


class Person(ABC):
    """Kontrak abstrak untuk seluruh aktor manusia dalam sistem reservasi resort."""

    def __init__(self, person_id: str, full_name: str, phone: str) -> None:
        self._person_id: str = validate_non_empty_text("person_id", person_id)
        self._full_name: str = validate_non_empty_text("full_name", full_name)
        self._phone: str = validate_non_empty_text("phone", phone)

    @property
    def person_id(self) -> str:
        return self._person_id

    @property
    def full_name(self) -> str:
        return self._full_name

    @property
    def phone(self) -> str:
        return self._phone

    @abstractmethod
    def get_role_label(self) -> str:
        """Mengembalikan label peran aktor."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Menserialisasi data aktor menjadi dictionary JSON."""


class AccommodationUnit(ABC):
    """Kontrak abstrak untuk seluruh unit akomodasi di Smart Eco-Resort."""

    def __init__(
        self,
        unit_id: str,
        unit_code: str,
        name: str,
        tier: str,
        nightly_rate: float,
        max_guests: int,
        total_nights_occupied: int = 0,
        deposit_balance: float = 0.0,
        is_available: bool = True,
    ) -> None:
        self._unit_id: str = validate_non_empty_text("unit_id", unit_id)
        normalized_code = " ".join(unit_code.strip().upper().split())
        if not self.validate_unit_code(normalized_code):
            raise InvalidUnitCodeError(unit_code)
        self._unit_code: str = normalized_code
        self._name: str = validate_non_empty_text("name", name)
        self._tier: str = validate_non_empty_text("tier", tier)

        # Atribut privat terenkapsulasi (Name Mangling)
        self.__nightly_rate: float = 0.0
        self.__total_nights_occupied: int = 0
        self.__deposit_balance: float = 0.0

        self.nightly_rate = nightly_rate
        self.total_nights_occupied = total_nights_occupied
        self.deposit_balance = deposit_balance

        guests_val = validate_numeric("max_guests", max_guests, allow_zero=False)
        self._max_guests: int = int(guests_val)
        self._is_available: bool = bool(is_available)

    # --- Properti read-only identitas ---
    @property
    def unit_id(self) -> str:
        return self._unit_id

    @property
    def unit_code(self) -> str:
        return self._unit_code

    @property
    def name(self) -> str:
        return self._name

    @property
    def tier(self) -> str:
        return self._tier

    @property
    def max_guests(self) -> int:
        return self._max_guests

    @property
    def is_available(self) -> bool:
        return self._is_available

    def set_availability(self, available: bool) -> None:
        self._is_available = bool(available)

    # --- Enkapsulasi Name Mangling dengan Getter/Setter tervalidasi ---
    @property
    def nightly_rate(self) -> float:
        return self.__nightly_rate

    @nightly_rate.setter
    def nightly_rate(self, value: float) -> None:
        self.__nightly_rate = round(validate_numeric("nightly_rate", value, allow_zero=False), 2)

    @property
    def total_nights_occupied(self) -> int:
        return self.__total_nights_occupied

    @total_nights_occupied.setter
    def total_nights_occupied(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError(
                f"Nilai 'total_nights_occupied' harus bertipe int, bukan {type(value).__name__}."
            )
        if value < 0:
            raise NegativeValueError("total_nights_occupied", float(value), allow_zero=True)
        if value < self.__total_nights_occupied:
            raise InvalidNightCountRollbackError(self.__total_nights_occupied, value)
        self.__total_nights_occupied = value

    @property
    def deposit_balance(self) -> float:
        return self.__deposit_balance

    @deposit_balance.setter
    def deposit_balance(self, value: float) -> None:
        self.__deposit_balance = round(
            validate_numeric("deposit_balance", value, allow_zero=True), 2
        )

    def hold_deposit(self, amount: float) -> None:
        valid = validate_numeric("deposit_amount", amount, allow_zero=False)
        self.__deposit_balance = round(self.__deposit_balance + valid, 2)

    def release_deposit(self, amount: float) -> None:
        valid = validate_numeric("release_amount", amount, allow_zero=False)
        if valid > self.__deposit_balance:
            raise ValidationError(
                f"Pelepasan deposit Rp {valid:,.0f} melebihi dana tertahan Rp {self.__deposit_balance:,.0f}."
            )
        self.__deposit_balance = round(self.__deposit_balance - valid, 2)

    def record_stay(self, nights: int) -> None:
        """Instance method untuk menambah catatan malam hunian unit."""
        if isinstance(nights, bool) or not isinstance(nights, int) or nights <= 0:
            raise NegativeValueError("nights", float(nights) if not isinstance(nights, bool) else -1.0)
        self.total_nights_occupied = self.__total_nights_occupied + nights

    @staticmethod
    def validate_unit_code(code: str) -> bool:
        """Static method untuk memvalidasi kode resmi unit resort (ECO/STD/VLA)."""
        if not isinstance(code, str):
            return False
        normalized = " ".join(code.strip().upper().split())
        return bool(_UNIT_CODE_PATTERN.fullmatch(normalized))

    # --- Kontrak abstrak polimorfik ---
    @abstractmethod
    def get_unit_type(self) -> str:
        """Mengembalikan diskriminator tipe unit ('solar_eco' atau 'grid_hvac')."""

    @abstractmethod
    def calculate_stay_fee(self, nights: int) -> float:
        """Menghitung total biaya menginap secara polimorfik."""

    @abstractmethod
    def calculate_energy_score(self) -> float:
        """Menghitung skor efisiensi energi unit (skala 0–100)."""

    @abstractmethod
    def estimate_carbon_footprint(self, nights: int, kwh_per_night: float) -> float:
        """Mengestimasi emisi karbon (kg CO2) selama masa inap."""

    @abstractmethod
    def estimate_energy_cost(self, nights: int, kwh_per_night: float) -> float:
        """Mengestimasi biaya energi operasional (Rp) selama masa inap."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Menserialisasi objek unit beserta komponen Composition ke dict JSON."""

    @classmethod
    @abstractmethod
    def create_presidential_suite(
        cls,
        unit_id: str,
        unit_code: str,
        name: str,
    ) -> AccommodationUnit:
        """Class method factory untuk membentuk unit tier Presidential."""
