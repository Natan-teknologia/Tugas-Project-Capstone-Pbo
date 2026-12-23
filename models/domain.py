"""Kelas konkret, Composition, Aggregation, Polimorfisme, dan Spektrum Metode."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from exceptions.custom_exceptions import (
    InsufficientDepositError,
    InvalidReservationStateError,
    NegativeValueError,
    ValidationError,
)
from models.base import (
    AccommodationUnit,
    FacilitySpec,
    Person,
    validate_non_empty_text,
    validate_numeric,
)

# Tarif listrik PLN & faktor emisi Sulawesi Utara / Indonesia (estimasi simulasi)
PLN_TARIFF_PER_KWH: float = 1_699.53
SOLAR_MAINTENANCE_PER_KWH: float = 420.0
PLN_CO2_KG_PER_KWH: float = 0.85
SOLAR_CO2_KG_PER_KWH: float = 0.05
GENSET_FUEL_PRICE_PER_LITER: float = 13_950.0
GENSET_CO2_KG_PER_LITER: float = 2.68


# --- Komponen Composition ---
class SolarPowerSpec(FacilitySpec):
    """Komponen daya surya & baterai (Composition internal pada SolarEcoUnit)."""

    def __init__(
        self,
        solar_kwp: float,
        battery_kwh: float,
        inverter_efficiency_pct: float = 95.0,
        rainwater_harvest_pct: float = 40.0,
    ) -> None:
        self._solar_kwp: float = validate_numeric("solar_kwp", solar_kwp)
        self._battery_kwh: float = validate_numeric("battery_kwh", battery_kwh)
        eff = validate_numeric("inverter_efficiency_pct", inverter_efficiency_pct)
        if eff > 100.0:
            raise ValidationError("Efisiensi inverter tidak boleh melebihi 100%.")
        self._inverter_efficiency_pct: float = eff
        rain = validate_numeric("rainwater_harvest_pct", rainwater_harvest_pct, allow_zero=True)
        if rain > 100.0:
            raise ValidationError("Persentase panen air hujan tidak boleh melebihi 100%.")
        self._rainwater_harvest_pct: float = rain

    @property
    def solar_kwp(self) -> float:
        return self._solar_kwp

    @property
    def battery_kwh(self) -> float:
        return self._battery_kwh

    @property
    def inverter_efficiency_pct(self) -> float:
        return self._inverter_efficiency_pct

    @property
    def rainwater_harvest_pct(self) -> float:
        return self._rainwater_harvest_pct

    def effective_storage_kwh(self) -> float:
        return round(self._battery_kwh * (self._inverter_efficiency_pct / 100.0), 2)

    def get_spec_type(self) -> str:
        return "solar_eco"

    def get_spec_summary(self) -> str:
        return (
            f"Panel Surya {self._solar_kwp:.1f} kWp | Baterai {self._battery_kwh:.1f} kWh "
            f"(efektif {self.effective_storage_kwh():.1f} kWh) | Air Hujan {self._rainwater_harvest_pct:.0f}%"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "solar_kwp": self._solar_kwp,
            "battery_kwh": self._battery_kwh,
            "inverter_efficiency_pct": self._inverter_efficiency_pct,
            "rainwater_harvest_pct": self._rainwater_harvest_pct,
        }


class GridHVACSpec(FacilitySpec):
    """Komponen HVAC listrik PLN & genset cadangan (Composition pada StandardGridUnit)."""

    def __init__(
        self,
        hvac_btu: int,
        power_factor: float = 0.85,
        genset_liters_per_hour: float = 1.2,
        tariff_tier: str = "B-2 Bisnis",
    ) -> None:
        self._hvac_btu: int = int(validate_numeric("hvac_btu", hvac_btu))
        pf = validate_numeric("power_factor", power_factor)
        if pf > 1.0:
            raise ValidationError("Power factor tidak boleh melebihi 1.0.")
        self._power_factor: float = pf
        self._genset_liters_per_hour: float = validate_numeric(
            "genset_liters_per_hour", genset_liters_per_hour, allow_zero=True
        )
        self._tariff_tier: str = validate_non_empty_text("tariff_tier", tariff_tier)

    @property
    def hvac_btu(self) -> int:
        return self._hvac_btu

    @property
    def power_factor(self) -> float:
        return self._power_factor

    @property
    def genset_liters_per_hour(self) -> float:
        return self._genset_liters_per_hour

    @property
    def tariff_tier(self) -> str:
        return self._tariff_tier

    def estimated_cooling_kw(self) -> float:
        return round(self._hvac_btu / 3412.14, 2)

    def get_spec_type(self) -> str:
        return "grid_hvac"

    def get_spec_summary(self) -> str:
        return (
            f"HVAC {self._hvac_btu:,} BTU ({self.estimated_cooling_kw():.2f} kW) | "
            f"PF {self._power_factor:.2f} | Genset {self._genset_liters_per_hour:.1f} L/jam"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "hvac_btu": self._hvac_btu,
            "power_factor": self._power_factor,
            "genset_liters_per_hour": self._genset_liters_per_hour,
            "tariff_tier": self._tariff_tier,
        }


# --- Subkelas Unit Akomodasi (Inheritance + Composition + Polymorphism) ---
class SolarEcoUnit(AccommodationUnit):
    """Vila/unit ramah lingkungan berbasis panel surya dan baterai internal."""

    def __init__(
        self,
        unit_id: str,
        unit_code: str,
        name: str,
        tier: str,
        nightly_rate: float,
        max_guests: int,
        solar_kwp: float,
        battery_kwh: float,
        inverter_efficiency_pct: float = 95.0,
        rainwater_harvest_pct: float = 40.0,
        total_nights_occupied: int = 0,
        deposit_balance: float = 0.0,
        is_available: bool = True,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            unit_code=unit_code,
            name=name,
            tier=tier,
            nightly_rate=nightly_rate,
            max_guests=max_guests,
            total_nights_occupied=total_nights_occupied,
            deposit_balance=deposit_balance,
            is_available=is_available,
        )
        # Composition: SolarPowerSpec diciptakan secara internal di konstruktor
        self.__power_spec: SolarPowerSpec = SolarPowerSpec(
            solar_kwp=solar_kwp,
            battery_kwh=battery_kwh,
            inverter_efficiency_pct=inverter_efficiency_pct,
            rainwater_harvest_pct=rainwater_harvest_pct,
        )

    @property
    def power_spec(self) -> SolarPowerSpec:
        return self.__power_spec

    def get_unit_type(self) -> str:
        return "solar_eco"

    def calculate_stay_fee(self, nights: int) -> float:
        if isinstance(nights, bool) or not isinstance(nights, int) or nights <= 0:
            raise NegativeValueError("nights", float(nights) if not isinstance(nights, bool) else -1.0)
        subtotal = self.nightly_rate * nights
        # Eco-discount: 10% (>= 3 malam) atau 15% (>= 6 malam)
        if nights >= 6:
            subtotal *= 0.85
        elif nights >= 3:
            subtotal *= 0.90
        # Biaya layanan energi terbarukan (gratis untuk tier Presidential)
        green_service = 0.0 if self.tier.lower() == "presidential" else 45_000.0 * nights
        # Asuransi keberlanjutan +10% untuk Presidential
        insurance = subtotal * 0.10 if self.tier.lower() == "presidential" else 0.0
        return round(subtotal + green_service + insurance, 2)

    def calculate_energy_score(self) -> float:
        storage_bonus = min(15.0, self.__power_spec.effective_storage_kwh() * 0.4)
        rain_bonus = self.__power_spec.rainwater_harvest_pct * 0.15
        score = 72.0 + storage_bonus + rain_bonus
        return round(min(100.0, score), 2)

    def estimate_carbon_footprint(self, nights: int, kwh_per_night: float) -> float:
        valid_kwh = validate_numeric("kwh_per_night", kwh_per_night)
        total_kwh = nights * valid_kwh
        return round(total_kwh * SOLAR_CO2_KG_PER_KWH, 2)

    def estimate_energy_cost(self, nights: int, kwh_per_night: float) -> float:
        valid_kwh = validate_numeric("kwh_per_night", kwh_per_night)
        total_kwh = nights * valid_kwh
        return round(total_kwh * SOLAR_MAINTENANCE_PER_KWH, 2)

    @classmethod
    def create_presidential_suite(
        cls,
        unit_id: str,
        unit_code: str,
        name: str,
    ) -> SolarEcoUnit:
        return cls(
            unit_id=unit_id,
            unit_code=unit_code,
            name=name,
            tier="Presidential",
            nightly_rate=3_800_000.0,
            max_guests=6,
            solar_kwp=12.0,
            battery_kwh=30.0,
            inverter_efficiency_pct=97.0,
            rainwater_harvest_pct=65.0,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit_type": self.get_unit_type(),
            "unit_id": self.unit_id,
            "unit_code": self.unit_code,
            "name": self.name,
            "tier": self.tier,
            "nightly_rate": self.nightly_rate,
            "max_guests": self.max_guests,
            "total_nights_occupied": self.total_nights_occupied,
            "deposit_balance": self.deposit_balance,
            "is_available": self.is_available,
            "facility_spec": self.__power_spec.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SolarEcoUnit:
        spec = data["facility_spec"]
        return cls(
            unit_id=data["unit_id"],
            unit_code=data["unit_code"],
            name=data["name"],
            tier=data["tier"],
            nightly_rate=data["nightly_rate"],
            max_guests=data["max_guests"],
            solar_kwp=spec["solar_kwp"],
            battery_kwh=spec["battery_kwh"],
            inverter_efficiency_pct=spec.get("inverter_efficiency_pct", 95.0),
            rainwater_harvest_pct=spec.get("rainwater_harvest_pct", 40.0),
            total_nights_occupied=data.get("total_nights_occupied", 0),
            deposit_balance=data.get("deposit_balance", 0.0),
            is_available=data.get("is_available", True),
        )


class StandardGridUnit(AccommodationUnit):
    """Kamar/suite konvensional dengan listrik PLN dan HVAC internal."""

    def __init__(
        self,
        unit_id: str,
        unit_code: str,
        name: str,
        tier: str,
        nightly_rate: float,
        max_guests: int,
        hvac_btu: int,
        power_factor: float = 0.85,
        genset_liters_per_hour: float = 1.2,
        tariff_tier: str = "B-2 Bisnis",
        total_nights_occupied: int = 0,
        deposit_balance: float = 0.0,
        is_available: bool = True,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            unit_code=unit_code,
            name=name,
            tier=tier,
            nightly_rate=nightly_rate,
            max_guests=max_guests,
            total_nights_occupied=total_nights_occupied,
            deposit_balance=deposit_balance,
            is_available=is_available,
        )
        # Composition: GridHVACSpec diciptakan secara internal di konstruktor
        self.__hvac_spec: GridHVACSpec = GridHVACSpec(
            hvac_btu=hvac_btu,
            power_factor=power_factor,
            genset_liters_per_hour=genset_liters_per_hour,
            tariff_tier=tariff_tier,
        )

    @property
    def hvac_spec(self) -> GridHVACSpec:
        return self.__hvac_spec

    def get_unit_type(self) -> str:
        return "grid_hvac"

    def calculate_stay_fee(self, nights: int) -> float:
        if isinstance(nights, bool) or not isinstance(nights, int) or nights <= 0:
            raise NegativeValueError("nights", float(nights) if not isinstance(nights, bool) else -1.0)
        subtotal = self.nightly_rate * nights
        # Diskon menginap panjang: 5% (>= 4 malam)
        if nights >= 4:
            subtotal *= 0.95
        # Biaya pemeliharaan HVAC (+7% bila >= 24.000 BTU, selain itu +3%)
        hvac_surcharge_rate = 0.07 if self.__hvac_spec.hvac_btu >= 24_000 else 0.03
        hvac_surcharge = subtotal * hvac_surcharge_rate
        # Asuransi Presidential +10%
        insurance = subtotal * 0.10 if self.tier.lower() == "presidential" else 0.0
        return round(subtotal + hvac_surcharge + insurance, 2)

    def calculate_energy_score(self) -> float:
        pf_score = self.__hvac_spec.power_factor * 62.0
        btu_penalty = 8.0 if self.__hvac_spec.hvac_btu >= 24_000 else 2.0
        return round(max(10.0, min(75.0, pf_score - btu_penalty + 18.0)), 2)

    def estimate_carbon_footprint(self, nights: int, kwh_per_night: float) -> float:
        valid_kwh = validate_numeric("kwh_per_night", kwh_per_night)
        total_kwh = nights * valid_kwh
        # Asumsi genset cadangan menyala rata-rata 1 jam per malam
        genset_co2 = nights * self.__hvac_spec.genset_liters_per_hour * GENSET_CO2_KG_PER_LITER
        return round((total_kwh * PLN_CO2_KG_PER_KWH) + genset_co2, 2)

    def estimate_energy_cost(self, nights: int, kwh_per_night: float) -> float:
        valid_kwh = validate_numeric("kwh_per_night", kwh_per_night)
        total_kwh = nights * valid_kwh
        genset_cost = (
            nights * self.__hvac_spec.genset_liters_per_hour * GENSET_FUEL_PRICE_PER_LITER
        )
        return round((total_kwh * PLN_TARIFF_PER_KWH) + genset_cost, 2)

    @classmethod
    def create_presidential_suite(
        cls,
        unit_id: str,
        unit_code: str,
        name: str,
    ) -> StandardGridUnit:
        return cls(
            unit_id=unit_id,
            unit_code=unit_code,
            name=name,
            tier="Presidential",
            nightly_rate=3_650_000.0,
            max_guests=4,
            hvac_btu=36_000,
            power_factor=0.90,
            genset_liters_per_hour=1.8,
            tariff_tier="B-3 Tegangan Menengah",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit_type": self.get_unit_type(),
            "unit_id": self.unit_id,
            "unit_code": self.unit_code,
            "name": self.name,
            "tier": self.tier,
            "nightly_rate": self.nightly_rate,
            "max_guests": self.max_guests,
            "total_nights_occupied": self.total_nights_occupied,
            "deposit_balance": self.deposit_balance,
            "is_available": self.is_available,
            "facility_spec": self.__hvac_spec.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StandardGridUnit:
        spec = data["facility_spec"]
        return cls(
            unit_id=data["unit_id"],
            unit_code=data["unit_code"],
            name=data["name"],
            tier=data["tier"],
            nightly_rate=data["nightly_rate"],
            max_guests=data["max_guests"],
            hvac_btu=spec["hvac_btu"],
            power_factor=spec.get("power_factor", 0.85),
            genset_liters_per_hour=spec.get("genset_liters_per_hour", 1.2),
            tariff_tier=spec.get("tariff_tier", "B-2 Bisnis"),
            total_nights_occupied=data.get("total_nights_occupied", 0),
            deposit_balance=data.get("deposit_balance", 0.0),
            is_available=data.get("is_available", True),
        )


# --- Aktor Manusia (Inheritance dari Person ABC) ---
class Guest(Person):
    """Tamu resort dengan saldo dompet deposit terenkapsulasi (Name Mangling)."""

    def __init__(
        self,
        person_id: str,
        full_name: str,
        phone: str,
        identity_no: str,
        deposit_balance: float = 0.0,
    ) -> None:
        super().__init__(person_id=person_id, full_name=full_name, phone=phone)
        self._identity_no: str = validate_non_empty_text("identity_no", identity_no)
        self.__deposit_balance: float = 0.0
        self.deposit_balance = deposit_balance

    @property
    def identity_no(self) -> str:
        return self._identity_no

    @property
    def deposit_balance(self) -> float:
        return self.__deposit_balance

    @deposit_balance.setter
    def deposit_balance(self, value: float) -> None:
        self.__deposit_balance = round(
            validate_numeric("deposit_balance", value, allow_zero=True), 2
        )

    def top_up_deposit(self, amount: float) -> None:
        valid = validate_numeric("top_up_amount", amount)
        self.__deposit_balance = round(self.__deposit_balance + valid, 2)

    def deduct_deposit(self, amount: float) -> None:
        valid = validate_numeric("deduct_amount", amount)
        if valid > self.__deposit_balance:
            raise InsufficientDepositError(valid, self.__deposit_balance)
        self.__deposit_balance = round(self.__deposit_balance - valid, 2)

    def refund_deposit(self, amount: float) -> None:
        valid = validate_numeric("refund_amount", amount)
        self.__deposit_balance = round(self.__deposit_balance + valid, 2)

    def get_role_label(self) -> str:
        return "Tamu Resort (Guest)"

    def to_dict(self) -> dict[str, Any]:
        return {
            "person_id": self.person_id,
            "full_name": self.full_name,
            "phone": self.phone,
            "identity_no": self._identity_no,
            "deposit_balance": self.__deposit_balance,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Guest:
        return cls(
            person_id=data["person_id"],
            full_name=data["full_name"],
            phone=data["phone"],
            identity_no=data["identity_no"],
            deposit_balance=data.get("deposit_balance", 0.0),
        )


class Concierge(Person):
    """Staf concierge pribadi berlisensi dengan tarif harian & status ketersediaan."""

    def __init__(
        self,
        person_id: str,
        full_name: str,
        phone: str,
        certification_code: str,
        daily_service_fee: float,
        is_available: bool = True,
    ) -> None:
        super().__init__(person_id=person_id, full_name=full_name, phone=phone)
        self._certification_code: str = validate_non_empty_text(
            "certification_code", certification_code
        )
        self._daily_service_fee: float = round(
            validate_numeric("daily_service_fee", daily_service_fee), 2
        )
        self._is_available: bool = bool(is_available)

    @property
    def certification_code(self) -> str:
        return self._certification_code

    @property
    def daily_service_fee(self) -> float:
        return self._daily_service_fee

    @property
    def is_available(self) -> bool:
        return self._is_available

    def set_availability(self, available: bool) -> None:
        self._is_available = bool(available)

    def calculate_service_fee(self, nights: int) -> float:
        if isinstance(nights, bool) or not isinstance(nights, int) or nights <= 0:
            raise NegativeValueError("nights", float(nights) if not isinstance(nights, bool) else -1.0)
        return round(self._daily_service_fee * nights, 2)

    def get_role_label(self) -> str:
        return "Concierge Pribadi"

    def to_dict(self) -> dict[str, Any]:
        return {
            "person_id": self.person_id,
            "full_name": self.full_name,
            "phone": self.phone,
            "certification_code": self._certification_code,
            "daily_service_fee": self._daily_service_fee,
            "is_available": self._is_available,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Concierge:
        return cls(
            person_id=data["person_id"],
            full_name=data["full_name"],
            phone=data["phone"],
            certification_code=data["certification_code"],
            daily_service_fee=data["daily_service_fee"],
            is_available=data.get("is_available", True),
        )


# --- Transaksi Reservasi (Aggregation murni) ---
class Reservation:
    """Mengagregasikan referensi Guest, Concierge (opsional), dan AccommodationUnit."""

    def __init__(
        self,
        reservation_id: str,
        guest: Guest,
        unit: AccommodationUnit,
        nights: int,
        deposit_balance: float,
        concierge: Concierge | None = None,
        status: str = "ACTIVE",
        created_at: str | None = None,
        damage_penalty: float = 0.0,
    ) -> None:
        self.reservation_id: str = validate_non_empty_text("reservation_id", reservation_id)
        # Aggregation: menerima referensi objek eksternal yang sudah hidup mandiri
        self.guest: Guest = guest
        self.unit: AccommodationUnit = unit
        self.concierge: Concierge | None = concierge

        if isinstance(nights, bool) or not isinstance(nights, int) or nights <= 0:
            raise NegativeValueError("nights", float(nights) if not isinstance(nights, bool) else -1.0)
        self.nights: int = nights

        self.__deposit_balance: float = 0.0
        self.deposit_balance = deposit_balance

        self.status: str = status
        self.created_at: str = created_at or datetime.now().isoformat(timespec="seconds")
        self.damage_penalty: float = round(
            validate_numeric("damage_penalty", damage_penalty, allow_zero=True), 2
        )

        concierge_fee = self.concierge.calculate_service_fee(nights) if self.concierge else 0.0
        self.total_fee: float = round(self.unit.calculate_stay_fee(nights) + concierge_fee, 2)

    @property
    def deposit_balance(self) -> float:
        return self.__deposit_balance

    @deposit_balance.setter
    def deposit_balance(self, value: float) -> None:
        self.__deposit_balance = round(
            validate_numeric("deposit_balance", value, allow_zero=True), 2
        )

    @staticmethod
    def calculate_required_deposit(unit: AccommodationUnit, total_fee: float) -> float:
        """Static method penentu deposit minimum berdasarkan tier unit."""
        if unit.tier.lower() == "presidential":
            return round(max(1_000_000.0, total_fee * 0.40), 2)
        return round(max(500_000.0, total_fee * 0.30), 2)

    def complete(self, actual_nights: int, damage_penalty: float = 0.0) -> float:
        """Menyelesaikan reservasi (check-out), mengembalikan sisa deposit."""
        if self.status != "ACTIVE":
            raise InvalidReservationStateError(self.reservation_id, self.status, "check-out")
        if isinstance(actual_nights, bool) or not isinstance(actual_nights, int) or actual_nights <= 0:
            raise NegativeValueError("actual_nights", -1.0)
        penalty = validate_numeric("damage_penalty", damage_penalty, allow_zero=True)
        self.unit.record_stay(actual_nights)
        self.damage_penalty = round(penalty, 2)
        held = self.__deposit_balance
        refund = round(max(0.0, held - penalty), 2)
        self.unit.release_deposit(held)
        self.guest.refund_deposit(refund)
        self.__deposit_balance = 0.0
        self.unit.set_availability(True)
        if self.concierge is not None:
            self.concierge.set_availability(True)
        self.status = "COMPLETED"
        return refund

    def cancel(self, cancellation_fee_rate: float = 0.20) -> tuple[float, float]:
        """Membatalkan reservasi dengan potongan biaya administrasi."""
        if self.status != "ACTIVE":
            raise InvalidReservationStateError(self.reservation_id, self.status, "cancel")
        rate = validate_numeric("cancellation_fee_rate", cancellation_fee_rate, allow_zero=True)
        if rate > 1.0:
            raise ValidationError("Rasio denda pembatalan tidak boleh melebihi 1.0 (100%).")
        held = self.__deposit_balance
        penalty = round(held * rate, 2)
        refund = round(held - penalty, 2)
        self.unit.release_deposit(held)
        self.guest.refund_deposit(refund)
        self.__deposit_balance = 0.0
        self.unit.set_availability(True)
        if self.concierge is not None:
            self.concierge.set_availability(True)
        self.status = "CANCELLED"
        return refund, penalty

    def to_dict(self) -> dict[str, Any]:
        return {
            "reservation_id": self.reservation_id,
            "guest_id": self.guest.person_id,
            "unit_id": self.unit.unit_id,
            "concierge_id": self.concierge.person_id if self.concierge else None,
            "nights": self.nights,
            "deposit_balance": self.__deposit_balance,
            "total_fee": self.total_fee,
            "status": self.status,
            "created_at": self.created_at,
            "damage_penalty": self.damage_penalty,
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        guest: Guest,
        unit: AccommodationUnit,
        concierge: Concierge | None = None,
    ) -> Reservation:
        return cls(
            reservation_id=data["reservation_id"],
            guest=guest,
            unit=unit,
            concierge=concierge,
            nights=data["nights"],
            deposit_balance=data.get("deposit_balance", 0.0),
            status=data.get("status", "ACTIVE"),
            created_at=data.get("created_at"),
            damage_penalty=data.get("damage_penalty", 0.0),
        )
