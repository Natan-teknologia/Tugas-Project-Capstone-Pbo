"""Persistensi atomik JSON (pathlib.Path) dan ekspor laporan transaksi CSV."""

from __future__ import annotations

import csv
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from exceptions.custom_exceptions import DataCorruptionError, StorageIOError
from models.base import AccommodationUnit
from models.domain import (
    Concierge,
    Guest,
    Reservation,
    SolarEcoUnit,
    StandardGridUnit,
)

SCHEMA_VERSION: str = "1.0"


class JsonResortStorage:
    """Mengelola penyimpanan atomik JSON, rekonstruksi Aggregation, & ekspor CSV."""

    def __init__(self, file_path: Path | str) -> None:
        self._file_path: Path = Path(file_path)
        self._last_operation_log: str = "Belum ada operasi penyimpanan."

    @property
    def file_path(self) -> Path:
        return self._file_path

    @property
    def last_operation_log(self) -> str:
        return self._last_operation_log

    def save_all(
        self,
        units: dict[str, AccommodationUnit],
        guests: dict[str, Guest],
        concierges: dict[str, Concierge],
        reservations: dict[str, Reservation],
    ) -> Path:
        """Menyimpan seluruh status objek secara atomik via berkas sementara .tmp."""
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._file_path.with_suffix(".json.tmp")

        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "units": [unit.to_dict() for unit in units.values()],
            "guests": [guest.to_dict() for guest in guests.values()],
            "concierges": [concierge.to_dict() for concierge in concierges.values()],
            "reservations": [res.to_dict() for res in reservations.values()],
        }

        try:
            with temp_path.open("w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
            temp_path.replace(self._file_path)
            self._last_operation_log = (
                f"Berhasil menyimpan {len(units)} unit, {len(guests)} tamu, "
                f"{len(reservations)} reservasi ke {self._file_path.name}."
            )
            return self._file_path
        except OSError as exc:
            raise StorageIOError(str(self._file_path), str(exc)) from exc
        finally:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass

    def load_all(
        self,
    ) -> tuple[
        dict[str, AccommodationUnit],
        dict[str, Guest],
        dict[str, Concierge],
        dict[str, Reservation],
    ]:
        """Memuat JSON dan merekonstruksi identitas referensi objek Aggregation."""
        if not self._file_path.exists():
            return {}, {}, {}, {}

        try:
            raw_text = self._file_path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise DataCorruptionError(str(self._file_path), f"Format JSON rusak: {exc}") from exc
        except OSError as exc:
            raise StorageIOError(str(self._file_path), str(exc)) from exc

        if not isinstance(payload, dict):
            raise DataCorruptionError(str(self._file_path), "Akar dokumen harus berupa objek JSON.")

        required_keys = {"schema_version", "units", "guests", "concierges", "reservations"}
        missing = required_keys - set(payload.keys())
        if missing:
            raise DataCorruptionError(
                str(self._file_path), f"Kunci wajib hilang: {', '.join(sorted(missing))}."
            )

        units: dict[str, AccommodationUnit] = {}
        guests: dict[str, Guest] = {}
        concierges: dict[str, Concierge] = {}
        reservations: dict[str, Reservation] = {}

        try:
            for item in payload["units"]:
                u_type = item.get("unit_type")
                if u_type == "solar_eco":
                    unit: AccommodationUnit = SolarEcoUnit.from_dict(item)
                elif u_type == "grid_hvac":
                    unit = StandardGridUnit.from_dict(item)
                else:
                    raise DataCorruptionError(
                        str(self._file_path), f"Tipe unit tidak dikenal: '{u_type}'."
                    )
                units[unit.unit_id] = unit

            for item in payload["guests"]:
                guest = Guest.from_dict(item)
                guests[guest.person_id] = guest

            for item in payload["concierges"]:
                concierge = Concierge.from_dict(item)
                concierges[concierge.person_id] = concierge

            for item in payload["reservations"]:
                g_id = item["guest_id"]
                u_id = item["unit_id"]
                c_id = item.get("concierge_id")
                if g_id not in guests or u_id not in units:
                    raise DataCorruptionError(
                        str(self._file_path),
                        f"Referensi reservasi '{item.get('reservation_id')}' tidak lengkap.",
                    )
                concierge_ref = concierges.get(c_id) if c_id is not None else None
                res = Reservation.from_dict(
                    item,
                    guest=guests[g_id],
                    unit=units[u_id],
                    concierge=concierge_ref,
                )
                reservations[res.reservation_id] = res
        except DataCorruptionError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise DataCorruptionError(
                str(self._file_path), f"Struktur entitas tidak valid: {exc}"
            ) from exc

        self._last_operation_log = (
            f"Berhasil memuat {len(units)} unit, {len(guests)} tamu, "
            f"{len(reservations)} reservasi."
        )
        return units, guests, concierges, reservations

    def export_reservations_csv(
        self,
        reservations: dict[str, Reservation],
        csv_path: Path | str,
    ) -> Path:
        """Mengekspor riwayat reservasi ke berkas CSV."""
        target = Path(csv_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "reservation_id",
            "guest_id",
            "guest_name",
            "unit_id",
            "unit_name",
            "unit_type",
            "concierge_id",
            "nights",
            "total_fee_rp",
            "deposit_held_rp",
            "damage_penalty_rp",
            "status",
            "created_at",
        ]
        try:
            with target.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                for res in reservations.values():
                    writer.writerow(
                        {
                            "reservation_id": res.reservation_id,
                            "guest_id": res.guest.person_id,
                            "guest_name": res.guest.full_name,
                            "unit_id": res.unit.unit_id,
                            "unit_name": res.unit.name,
                            "unit_type": res.unit.get_unit_type(),
                            "concierge_id": res.concierge.person_id if res.concierge else "-",
                            "nights": res.nights,
                            "total_fee_rp": f"{res.total_fee:.2f}",
                            "deposit_held_rp": f"{res.deposit_balance:.2f}",
                            "damage_penalty_rp": f"{res.damage_penalty:.2f}",
                            "status": res.status,
                            "created_at": res.created_at,
                        }
                    )
            return target
        except OSError as exc:
            raise StorageIOError(str(target), str(exc)) from exc
