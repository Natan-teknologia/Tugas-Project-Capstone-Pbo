"""Service Layer (ResortBookingService) dengan transaksi try-except-else-finally & rollback."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from exceptions.custom_exceptions import (
    ConciergeNotFoundError,
    ConciergeUnavailableError,
    DuplicateEntityError,
    GuestNotFoundError,
    InsufficientDepositError,
    ReservationNotFoundError,
    ResortManagementError,
    UnitNotFoundError,
    UnitUnavailableError,
)
from models.base import AccommodationUnit
from models.domain import (
    Concierge,
    Guest,
    Reservation,
    SolarEcoUnit,
    StandardGridUnit,
)


class ResortBookingService:
    """Mengorkestrasi entitas, transaksi reservasi atomik, analitik energi, & audit log."""

    def __init__(self, storage: Any = None, auto_save: bool = True) -> None:
        self._storage: Any = storage
        self._auto_save: bool = auto_save
        self._units: dict[str, AccommodationUnit] = {}
        self._guests: dict[str, Guest] = {}
        self._concierges: dict[str, Concierge] = {}
        self._reservations: dict[str, Reservation] = {}
        self._audit_logs: list[str] = []

    def _log_event(self, message: str) -> None:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._audit_logs.append(f"[{stamp}] {message}")

    @property
    def audit_logs(self) -> list[str]:
        return list(self._audit_logs)

    @property
    def units(self) -> dict[str, AccommodationUnit]:
        return dict(self._units)

    @property
    def guests(self) -> dict[str, Guest]:
        return dict(self._guests)

    @property
    def concierges(self) -> dict[str, Concierge]:
        return dict(self._concierges)

    @property
    def reservations(self) -> dict[str, Reservation]:
        return dict(self._reservations)

    def _generate_reservation_id(self) -> str:
        idx = len(self._reservations) + 1
        while f"RES-{idx:03d}" in self._reservations:
            idx += 1
        return f"RES-{idx:03d}"

    # --- Registrasi & Pencarian Entitas ---
    def register_unit(self, unit: AccommodationUnit) -> AccommodationUnit:
        if unit.unit_id in self._units:
            raise DuplicateEntityError("Unit", unit.unit_id)
        for existing in self._units.values():
            if existing.unit_code == unit.unit_code:
                raise DuplicateEntityError("Kode Unit", unit.unit_code)
        self._units[unit.unit_id] = unit
        self._log_event(f"REGISTER unit {unit.unit_id} ({unit.unit_code})")
        if self._auto_save and self._storage is not None:
            self.save_data()
        return unit

    def register_guest(self, guest: Guest) -> Guest:
        if guest.person_id in self._guests:
            raise DuplicateEntityError("Tamu", guest.person_id)
        self._guests[guest.person_id] = guest
        self._log_event(f"REGISTER guest {guest.person_id} ({guest.full_name})")
        if self._auto_save and self._storage is not None:
            self.save_data()
        return guest

    def register_concierge(self, concierge: Concierge) -> Concierge:
        if concierge.person_id in self._concierges:
            raise DuplicateEntityError("Concierge", concierge.person_id)
        self._concierges[concierge.person_id] = concierge
        self._log_event(f"REGISTER concierge {concierge.person_id} ({concierge.full_name})")
        if self._auto_save and self._storage is not None:
            self.save_data()
        return concierge

    def get_unit(self, unit_id: str) -> AccommodationUnit:
        if unit_id not in self._units:
            raise UnitNotFoundError(unit_id)
        return self._units[unit_id]

    def get_guest(self, guest_id: str) -> Guest:
        if guest_id not in self._guests:
            raise GuestNotFoundError(guest_id)
        return self._guests[guest_id]

    def get_concierge(self, concierge_id: str) -> Concierge:
        if concierge_id not in self._concierges:
            raise ConciergeNotFoundError(concierge_id)
        return self._concierges[concierge_id]

    def get_reservation(self, reservation_id: str) -> Reservation:
        if reservation_id not in self._reservations:
            raise ReservationNotFoundError(reservation_id)
        return self._reservations[reservation_id]

    # --- Transaksi Atomik (try-except-else-finally + Rollback) ---
    def create_reservation(
        self,
        guest_id: str,
        unit_id: str,
        nights: int,
        concierge_id: str | None = None,
        deposit_override: float | None = None,
    ) -> Reservation:
        guest: Guest | None = None
        unit: AccommodationUnit | None = None
        concierge: Concierge | None = None
        deducted_from_guest: float = 0.0
        held_on_unit: float = 0.0
        tx_outcome: str = "PENDING"

        try:
            guest = self.get_guest(guest_id)
            unit = self.get_unit(unit_id)
            if not unit.is_available:
                raise UnitUnavailableError(unit.unit_id)
            if concierge_id is not None:
                concierge = self.get_concierge(concierge_id)
                if not concierge.is_available:
                    raise ConciergeUnavailableError(concierge.person_id)

            concierge_fee = concierge.calculate_service_fee(nights) if concierge else 0.0
            total_fee = unit.calculate_stay_fee(nights) + concierge_fee
            min_deposit = Reservation.calculate_required_deposit(unit, total_fee)
            chosen_deposit = min_deposit if deposit_override is None else deposit_override

            if chosen_deposit < min_deposit:
                raise InsufficientDepositError(min_deposit, chosen_deposit)

            guest.deduct_deposit(chosen_deposit)
            deducted_from_guest = chosen_deposit

            unit.hold_deposit(chosen_deposit)
            held_on_unit = chosen_deposit

            reservation = Reservation(
                reservation_id=self._generate_reservation_id(),
                guest=guest,
                unit=unit,
                concierge=concierge,
                nights=nights,
                deposit_balance=chosen_deposit,
            )
            unit.set_availability(False)
            if concierge is not None:
                concierge.set_availability(False)
            self._reservations[reservation.reservation_id] = reservation
        except ResortManagementError as exc:
            # Rollback atomik apabila saldo tamu sempat terpotong / ditahan
            if held_on_unit > 0 and unit is not None:
                unit.release_deposit(held_on_unit)
            if deducted_from_guest > 0 and guest is not None:
                guest.refund_deposit(deducted_from_guest)
            if unit is not None:
                unit.set_availability(True)
            if concierge is not None:
                concierge.set_availability(True)
            tx_outcome = f"ABORTED ({exc.error_code})"
            raise
        else:
            tx_outcome = f"COMMITTED ({reservation.reservation_id})"
            if self._auto_save and self._storage is not None:
                self.save_data()
            return reservation
        finally:
            self._log_event(
                f"TX create_reservation [guest={guest_id}, unit={unit_id}] -> {tx_outcome}"
            )

    def complete_reservation(
        self,
        reservation_id: str,
        actual_nights: int,
        damage_penalty: float = 0.0,
    ) -> float:
        tx_outcome = "PENDING"
        try:
            reservation = self.get_reservation(reservation_id)
            refund = reservation.complete(actual_nights=actual_nights, damage_penalty=damage_penalty)
        except ResortManagementError as exc:
            tx_outcome = f"ABORTED ({exc.error_code})"
            raise
        else:
            tx_outcome = f"COMPLETED ({reservation_id}, refund=Rp {refund:,.0f})"
            if self._auto_save and self._storage is not None:
                self.save_data()
            return refund
        finally:
            self._log_event(f"TX complete_reservation [{reservation_id}] -> {tx_outcome}")

    def cancel_reservation(
        self,
        reservation_id: str,
        cancellation_fee_rate: float = 0.20,
    ) -> tuple[float, float]:
        tx_outcome = "PENDING"
        try:
            reservation = self.get_reservation(reservation_id)
            refund, penalty = reservation.cancel(cancellation_fee_rate=cancellation_fee_rate)
        except ResortManagementError as exc:
            tx_outcome = f"ABORTED ({exc.error_code})"
            raise
        else:
            tx_outcome = f"CANCELLED ({reservation_id}, refund=Rp {refund:,.0f})"
            if self._auto_save and self._storage is not None:
                self.save_data()
            return refund, penalty
        finally:
            self._log_event(f"TX cancel_reservation [{reservation_id}] -> {tx_outcome}")

    # --- Analitik Polimorfik ---
    def compare_unit_efficiency(
        self, nights: int = 4, kwh_per_night: float = 18.0
    ) -> list[dict[str, Any]]:
        """Membandingkan seluruh unit secara polimorfik untuk skenario tertentu."""
        rows: list[dict[str, Any]] = []
        for unit in self._units.values():
            rows.append(
                {
                    "unit_id": unit.unit_id,
                    "name": unit.name,
                    "unit_type": unit.get_unit_type().upper(),
                    "tier": unit.tier,
                    "energy_score": unit.calculate_energy_score(),
                    "stay_fee": unit.calculate_stay_fee(nights),
                    "energy_cost": unit.estimate_energy_cost(nights, kwh_per_night),
                    "carbon_kg": unit.estimate_carbon_footprint(nights, kwh_per_night),
                }
            )
        return sorted(rows, key=lambda r: r["stay_fee"])

    # --- Persistensi ---
    def save_data(self) -> None:
        if self._storage is not None:
            self._storage.save_all(
                units=self._units,
                guests=self._guests,
                concierges=self._concierges,
                reservations=self._reservations,
            )

    def load_data(self) -> None:
        if self._storage is not None:
            units, guests, concierges, reservations = self._storage.load_all()
            self._units = units
            self._guests = guests
            self._concierges = concierges
            self._reservations = reservations
            self._log_event("LOAD data permanen dari penyimpanan JSON")

    def seed_default_data(self) -> None:
        """Mengisi data awal contoh Smart Eco-Resort (Manado & Bunaken)."""
        if self._units:
            return
        prev_auto = self._auto_save
        self._auto_save = False
        try:
            self.register_unit(
                SolarEcoUnit(
                    unit_id="SE-001",
                    unit_code="ECO-101 A",
                    name="Bunaken Solar Garden Villa",
                    tier="Deluxe",
                    nightly_rate=1_250_000.0,
                    max_guests=2,
                    solar_kwp=5.5,
                    battery_kwh=12.0,
                    rainwater_harvest_pct=50.0,
                )
            )
            self.register_unit(
                SolarEcoUnit(
                    unit_id="SE-002",
                    unit_code="ECO-102 B",
                    name="Tomohon Highland Eco Lodge",
                    tier="Executive",
                    nightly_rate=1_750_000.0,
                    max_guests=4,
                    solar_kwp=7.5,
                    battery_kwh=18.0,
                    rainwater_harvest_pct=60.0,
                )
            )
            self.register_unit(
                StandardGridUnit(
                    unit_id="GH-001",
                    unit_code="STD-201 A",
                    name="Manado Bay Superior Room",
                    tier="Standard",
                    nightly_rate=850_000.0,
                    max_guests=2,
                    hvac_btu=12_000,
                    power_factor=0.84,
                    genset_liters_per_hour=0.8,
                )
            )
            self.register_unit(
                StandardGridUnit(
                    unit_id="GH-002",
                    unit_code="STD-202 B",
                    name="Boulevard Executive Suite",
                    tier="Executive",
                    nightly_rate=1_600_000.0,
                    max_guests=3,
                    hvac_btu=24_000,
                    power_factor=0.86,
                    genset_liters_per_hour=1.4,
                )
            )
            self.register_unit(
                SolarEcoUnit.create_presidential_suite(
                    unit_id="SE-PRES-01",
                    unit_code="VLA-901 P",
                    name="Bunaken Sunset Eco Presidential",
                )
            )
            self.register_unit(
                StandardGridUnit.create_presidential_suite(
                    unit_id="GH-PRES-01",
                    unit_code="STD-902 P",
                    name="Klabat Sky Presidential Suite",
                )
            )
            self.register_guest(
                Guest(
                    person_id="GST-001",
                    full_name="Natanael Malangkaemba",
                    phone="081243001122",
                    identity_no="7171021203050001",
                    deposit_balance=15_000_000.0,
                )
            )
            self.register_guest(
                Guest(
                    person_id="GST-002",
                    full_name="Clarissa Sondakh",
                    phone="085240998877",
                    identity_no="7171055508040003",
                    deposit_balance=8_000_000.0,
                )
            )
            self.register_concierge(
                Concierge(
                    person_id="CNC-001",
                    full_name="Daniel Rantung",
                    phone="081355667788",
                    certification_code="HOSP-MANADO-01",
                    daily_service_fee=250_000.0,
                )
            )
            self.register_concierge(
                Concierge(
                    person_id="CNC-002",
                    full_name="Feiby Lumempow",
                    phone="081244559900",
                    certification_code="HOSP-MANADO-02",
                    daily_service_fee=300_000.0,
                )
            )
        finally:
            self._auto_save = prev_auto
        if self._auto_save and self._storage is not None:
            self.save_data()
