"""Entry point CLI interaktif & Laboratorium Demonstrasi 7 Pilar PBO Smart Eco-Resort."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile

from exceptions.custom_exceptions import (
    DataCorruptionError,
    InsufficientDepositError,
    InvalidNightCountRollbackError,
    InvalidUnitCodeError,
    NegativeValueError,
    ResortManagementError,
    UnitUnavailableError,
)
from models.base import AccommodationUnit, FacilitySpec, Person
from models.domain import (
    Concierge,
    Guest,
    SolarEcoUnit,
    StandardGridUnit,
)
from models.services import ResortBookingService
from storage.persistence import JsonResortStorage

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "app_data.json"
CSV_REPORT_FILE = BASE_DIR / "data" / "reservations_report.csv"


def print_header(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def display_units(service: ResortBookingService) -> None:
    print_header("DAFTAR UNIT AKOMODASI SMART ECO-RESORT")
    for u in service.units.values():
        status = "TERSEDIA" if u.is_available else "TERISI"
        spec = u.power_spec.get_spec_summary() if isinstance(u, SolarEcoUnit) else u.hvac_spec.get_spec_summary()
        print(
            f"[{u.unit_id}] {u.name} ({u.tier}) | Kode: {u.unit_code} | "
            f"Rp {u.nightly_rate:,.0f}/malam | {status} | Skor Energi: {u.calculate_energy_score():.1f}"
        )
        print(f"       Komponen (Composition): {spec}")


def display_comparison(service: ResortBookingService, nights: int = 4, kwh_per_night: float = 18.0) -> None:
    print_header(f"KOMPARASI POLIMORFIK EFISIENSI UNIT ({nights} Malam, {kwh_per_night:.0f} kWh/malam)")
    rows = service.compare_unit_efficiency(nights=nights, kwh_per_night=kwh_per_night)
    header = f"{'ID':<10} {'Nama Unit':<32} {'Tipe':<10} {'Skor':>6} {'Biaya Inap':>14} {'Est. Energi':>12} {'CO2 (kg)':>9}"
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{r['unit_id']:<10} {r['name'][:30]:<32} {r['unit_type']:<10} "
            f"{r['energy_score']:>6.2f} Rp {r['stay_fee']:>11,.0f} "
            f"Rp {r['energy_cost']:>9,.0f} {r['carbon_kg']:>9.2f}"
        )


def run_pbo_demo() -> None:
    """Menjalankan Laboratorium Demonstrasi 7 Pilar PBO secara terisolasi."""
    print_header("LABORATORIUM DEMONSTRASI 7 PILAR PBO - SMART ECO-RESORT")

    # 1. Abstraksi (abc.ABC & @abstractmethod)
    print("[1] ABSTRAKSI (abc.ABC & @abstractmethod)")
    for cls in (AccommodationUnit, Person, FacilitySpec):
        try:
            cls()  # type: ignore[abstract, call-arg]
        except TypeError:
            print(f"    OK -> Instansiasi langsung kelas abstrak {cls.__name__} ditolak (TypeError).")

    # 2. Pewarisan, Polimorfisme, @classmethod & @staticmethod
    print("[2] PEWARISAN, POLIMORFISME, @classmethod, & @staticmethod")
    print(f"    @staticmethod validate_unit_code('ECO-101 A') -> {'VALID' if AccommodationUnit.validate_unit_code('ECO-101 A') else 'INVALID'}")
    print(f"    @staticmethod validate_unit_code('RM 01')     -> {'VALID' if AccommodationUnit.validate_unit_code('RM 01') else 'INVALID'}")
    eco_pres = SolarEcoUnit.create_presidential_suite("SE-DEMO", "VLA-999 P", "Eco Presidential Demo")
    grid_pres = StandardGridUnit.create_presidential_suite("GH-DEMO", "STD-999 P", "Grid Presidential Demo")
    print(
        f"    SolarEcoUnit     : Sewa 4 malam = Rp {eco_pres.calculate_stay_fee(4):,.0f} | "
        f"Skor {eco_pres.calculate_energy_score():.2f} | {eco_pres.estimate_carbon_footprint(4, 18.0):.2f} kg CO2"
    )
    print(
        f"    StandardGridUnit : Sewa 4 malam = Rp {grid_pres.calculate_stay_fee(4):,.0f} | "
        f"Skor {grid_pres.calculate_energy_score():.2f} | {grid_pres.estimate_carbon_footprint(4, 18.0):.2f} kg CO2"
    )

    # 3. Composition internal
    print("[3] RELASI COMPOSITION (SolarPowerSpec & GridHVACSpec)")
    print(f"    SolarEcoUnit.power_spec  -> {eco_pres.power_spec.get_spec_summary()}")
    print(f"    StandardGridUnit.hvac_spec -> {grid_pres.hvac_spec.get_spec_summary()}")

    # 4. Enkapsulasi & Name Mangling
    print("[4] ENKAPSULASI & NAME MANGLING (__total_nights_occupied & __deposit_balance)")
    try:
        _ = eco_pres.__total_nights_occupied  # type: ignore[attr-defined]
    except AttributeError:
        print("    OK -> Akses langsung eco_pres.__total_nights_occupied diblokir (AttributeError).")
    eco_pres.record_stay(5)
    try:
        eco_pres.total_nights_occupied = -2
    except NegativeValueError:
        print("    OK -> Setter menolak nilai malam negatif (NegativeValueError).")
    try:
        eco_pres.total_nights_occupied = 2
    except InvalidNightCountRollbackError:
        print("    OK -> Setter menolak rollback jumlah malam (InvalidNightCountRollbackError).")

    # 5. Relasi Aggregation & Custom Exception (try-except-else-finally)
    print("[5] RELASI AGGREGATION & CUSTOM EXCEPTION (try-except-else-finally)")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_json = Path(tmp_dir) / "demo_data.json"
        tmp_storage = JsonResortStorage(tmp_json)
        svc = ResortBookingService(storage=tmp_storage, auto_save=True)
        svc.register_unit(eco_pres)
        guest = Guest("GST-DEMO", "Natanael Malangkaemba", "081243001122", "7171021203050001", 20_000_000.0)
        concierge = Concierge("CNC-DEMO", "Daniel Rantung", "081355667788", "HOSP-01", 250_000.0)
        svc.register_guest(guest)
        svc.register_concierge(concierge)

        res = svc.create_reservation("GST-DEMO", "SE-DEMO", nights=4, concierge_id="CNC-DEMO")
        print(
            f"    Identitas Aggregation: guest_same={res.guest is guest}, "
            f"concierge_same={res.concierge is concierge}, unit_same={res.unit is eco_pres}"
        )
        for label, fn in (
            ("InvalidUnitCodeError", lambda: SolarEcoUnit("BAD", "RM-00", "Bad", "Std", 100_000, 2, 2, 4)),
            ("InsufficientDepositError", lambda: svc.create_reservation("GST-DEMO", "SE-DEMO", 2, deposit_override=100.0)),
            ("UnitUnavailableError", lambda: svc.create_reservation("GST-DEMO", "SE-DEMO", 2)),
        ):
            try:
                fn()
            except (InvalidUnitCodeError, InsufficientDepositError, UnitUnavailableError) as exc:
                print(f"    OK -> {type(exc).__name__} tertangkap ({exc.error_code})")

        # 6. Persistensi JSON (pathlib.Path + json) & Recovery Korupsi
        print("[6] PERSISTENSI JSON ATOMIK (pathlib.Path + json) & RECOVERY KORUPSI")
        reloaded = ResortBookingService(storage=tmp_storage, auto_save=False)
        reloaded.load_data()
        r_res = reloaded.get_reservation(res.reservation_id)
        same_ref = (
            r_res.guest is reloaded.get_guest("GST-DEMO")
            and r_res.unit is reloaded.get_unit("SE-DEMO")
            and r_res.concierge is reloaded.get_concierge("CNC-DEMO")
        )
        print(f"    Reload JSON sukses -> Aggregation terjaga: {same_ref} | Tipe: {type(r_res.unit).__name__}")

        corrupt_path = Path(tmp_dir) / "corrupt.json"
        corrupt_path.write_text("{json rusak!!!", encoding="utf-8")
        try:
            JsonResortStorage(corrupt_path).load_all()
        except DataCorruptionError as exc:
            print(f"    OK -> DataCorruptionError tertangkap saat berkas JSON rusak ({exc.error_code}).")

    print("[SELESAI] Seluruh 7 persyaratan teknis PBO terverifikasi berjalan stabil.")


def interactive_cli(service: ResortBookingService) -> None:
    while True:
        print_header("SMART ECO-RESORT & HOSPITALITY MANAGEMENT SYSTEM")
        print("  1. Lihat Daftar Unit Akomodasi")
        print("  2. Lihat Daftar Tamu & Concierge")
        print("  3. Tambah Unit Solar Eco Baru")
        print("  4. Tambah Tamu Baru / Top-Up Deposit")
        print("  5. Buat Reservasi Baru (Try-Except-Else-Finally)")
        print("  6. Check-Out / Selesaikan Reservasi")
        print("  7. Batalkan Reservasi")
        print("  8. Komparasi Polimorfik Efisiensi Energi & CO2")
        print("  9. Ekspor Laporan CSV & Lihat Log Audit")
        print("  0. Keluar & Simpan")
        choice = input("\nPilih menu (0-9): ").strip()
        try:
            if choice == "1":
                display_units(service)
            elif choice == "2":
                print("\n--- TAMU ---")
                for g in service.guests.values():
                    print(f"[{g.person_id}] {g.full_name} | Deposit: Rp {g.deposit_balance:,.0f}")
                print("\n--- CONCIERGE ---")
                for c in service.concierges.values():
                    st = "TERSEDIA" if c.is_available else "BERTUGAS"
                    print(f"[{c.person_id}] {c.full_name} | Rp {c.daily_service_fee:,.0f}/hari | {st}")
            elif choice == "3":
                uid = input("ID Unit (mis. SE-010): ").strip()
                code = input("Kode Unit (mis. ECO-301 A): ").strip()
                name = input("Nama Unit: ").strip()
                rate = float(input("Tarif per malam (Rp): ").strip())
                kwp = float(input("Kapasitas Panel Surya (kWp): ").strip())
                kwh = float(input("Kapasitas Baterai (kWh): ").strip())
                service.register_unit(SolarEcoUnit(uid, code, name, "Deluxe", rate, 2, kwp, kwh))
                print("Unit baru berhasil didaftarkan dan disimpan.")
            elif choice == "4":
                gid = input("ID Tamu (mis. GST-003): ").strip()
                if gid in service.guests:
                    amt = float(input("Nominal Top-Up Deposit (Rp): ").strip())
                    service.get_guest(gid).top_up_deposit(amt)
                    service.save_data()
                    print("Deposit berhasil ditambahkan.")
                else:
                    name = input("Nama Lengkap: ").strip()
                    phone = input("No. Telepon: ").strip()
                    nik = input("No. Identitas (NIK): ").strip()
                    dep = float(input("Saldo Deposit Awal (Rp): ").strip())
                    service.register_guest(Guest(gid, name, phone, nik, dep))
                    print("Tamu baru berhasil didaftarkan.")
            elif choice == "5":
                gid = input("ID Tamu: ").strip()
                uid = input("ID Unit: ").strip()
                nights = int(input("Jumlah Malam: ").strip())
                cid = input("ID Concierge (kosongkan bila tanpa concierge): ").strip() or None
                res = service.create_reservation(gid, uid, nights, concierge_id=cid)
                print(
                    f"Reservasi {res.reservation_id} BERHASIL! Total: Rp {res.total_fee:,.0f} | "
                    f"Deposit Ditahan: Rp {res.deposit_balance:,.0f}"
                )
            elif choice == "6":
                rid = input("ID Reservasi: ").strip()
                act = int(input("Jumlah Malam Aktual: ").strip())
                pen = float(input("Denda Kerusakan (Rp, 0 bila tidak ada): ").strip() or "0")
                refund = service.complete_reservation(rid, act, pen)
                print(f"Check-out selesai! Pengembalian deposit: Rp {refund:,.0f}")
            elif choice == "7":
                rid = input("ID Reservasi: ").strip()
                refund, pen = service.cancel_reservation(rid)
                print(f"Reservasi dibatalkan. Refund: Rp {refund:,.0f} | Denda: Rp {pen:,.0f}")
            elif choice == "8":
                nights = int(input("Simulasi jumlah malam [4]: ").strip() or "4")
                display_comparison(service, nights=nights)
            elif choice == "9":
                if service._storage is not None:
                    out = service._storage.export_reservations_csv(service.reservations, CSV_REPORT_FILE)
                    print(f"Laporan CSV diekspor ke: {out}")
                print("\n--- LOG AUDIT TERAKHIR ---")
                for line in service.audit_logs[-10:]:
                    print(" ", line)
            elif choice == "0":
                service.save_data()
                print("Data tersimpan. Terima kasih telah menggunakan Smart Eco-Resort System!")
                break
            else:
                print("Pilihan tidak valid.")
        except (ResortManagementError, ValueError) as exc:
            print(f"[ERROR] {exc}")


def main() -> None:
    if "--demo" in sys.argv:
        run_pbo_demo()
        storage = JsonResortStorage(DATA_FILE)
        service = ResortBookingService(storage=storage, auto_save=True)
        if DATA_FILE.exists():
            service.load_data()
        else:
            service.seed_default_data()
        display_comparison(service, nights=4, kwh_per_night=18.0)
        return

    storage = JsonResortStorage(DATA_FILE)
    service = ResortBookingService(storage=storage, auto_save=True)
    if DATA_FILE.exists():
        service.load_data()
    else:
        service.seed_default_data()
    interactive_cli(service)


if __name__ == "__main__":
    main()
