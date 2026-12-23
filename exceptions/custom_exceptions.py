"""Hirarki Custom Exception bertingkat untuk Smart Eco-Resort Management System."""

from __future__ import annotations


class ResortManagementError(Exception):
    """Eksepsi dasar (root) untuk seluruh kesalahan domain sistem eco-resort."""

    error_code: str = "RESORT_ERROR"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        self.message: str = message
        if error_code is not None:
            self.error_code = error_code

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"


# --- Kategori 1: Validasi Data ---
class ValidationError(ResortManagementError):
    """Kesalahan validasi masukan data atau aturan bisnis dasar."""

    error_code: str = "VALIDATION_ERROR"


class InvalidUnitCodeError(ValidationError):
    """Format kode unit akomodasi tidak memenuhi pola resmi."""

    error_code: str = "INVALID_UNIT_CODE"

    def __init__(self, code: str) -> None:
        super().__init__(
            f"Kode unit '{code}' tidak valid. Gunakan format: "
            "ECO-01..99 atau STD-01..99 (contoh: 'ECO-101 A', 'STD-204 B')."
        )
        self.unit_code: str = code


class NegativeValueError(ValidationError):
    """Nilai numerik tidak boleh bernilai negatif (atau nol bila dilarang)."""

    error_code: str = "NEGATIVE_VALUE"

    def __init__(self, field_name: str, value: float, allow_zero: bool = False) -> None:
        comparator = "negatif (< 0)" if allow_zero else "nol atau negatif (<= 0)"
        super().__init__(
            f"Nilai '{field_name}' tidak boleh {comparator}; diterima: {value}."
        )
        self.field_name: str = field_name
        self.value: float = value


class InvalidNightCountRollbackError(ValidationError):
    """Jumlah malam tercatat pada unit/reservasi tidak boleh berkurang."""

    error_code: str = "NIGHT_COUNT_ROLLBACK"

    def __init__(self, current_nights: int, attempted_nights: int) -> None:
        super().__init__(
            f"Manipulasi mundur terdeteksi! Malam tercatat saat ini {current_nights}, "
            f"tidak dapat diturunkan menjadi {attempted_nights}."
        )
        self.current_nights: int = current_nights
        self.attempted_nights: int = attempted_nights


# --- Kategori 2: Entitas Tidak Ditemukan ---
class EntityNotFoundError(ResortManagementError):
    """Entitas yang diminta tidak ditemukan di dalam repositori layanan."""

    error_code: str = "ENTITY_NOT_FOUND"


class UnitNotFoundError(EntityNotFoundError):
    """Unit akomodasi tidak ditemukan."""

    error_code: str = "UNIT_NOT_FOUND"

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"Unit akomodasi dengan ID '{unit_id}' tidak ditemukan.")


class GuestNotFoundError(EntityNotFoundError):
    """Data tamu tidak ditemukan."""

    error_code: str = "GUEST_NOT_FOUND"

    def __init__(self, guest_id: str) -> None:
        super().__init__(f"Tamu dengan ID '{guest_id}' tidak ditemukan.")


class ConciergeNotFoundError(EntityNotFoundError):
    """Data concierge / staf layanan tidak ditemukan."""

    error_code: str = "CONCIERGE_NOT_FOUND"

    def __init__(self, concierge_id: str) -> None:
        super().__init__(f"Concierge dengan ID '{concierge_id}' tidak ditemukan.")


class ReservationNotFoundError(EntityNotFoundError):
    """Data reservasi tidak ditemukan."""

    error_code: str = "RESERVATION_NOT_FOUND"

    def __init__(self, reservation_id: str) -> None:
        super().__init__(f"Reservasi dengan ID '{reservation_id}' tidak ditemukan.")


# --- Kategori 3: Duplikasi ---
class DuplicateEntityError(ResortManagementError):
    """Percobaan mendaftarkan entitas dengan ID atau kode unik yang sudah ada."""

    error_code: str = "DUPLICATE_ENTITY"

    def __init__(self, entity_type: str, identifier: str) -> None:
        super().__init__(
            f"Duplikasi terdeteksi: {entity_type} dengan pengenal '{identifier}' "
            "sudah terdaftar di sistem."
        )


# --- Kategori 4: Kesalahan Reservasi ---
class ReservationError(ResortManagementError):
    """Kesalahan logika bisnis pada siklus hidup transaksi reservasi."""

    error_code: str = "RESERVATION_ERROR"


class UnitUnavailableError(ReservationError):
    """Unit akomodasi sedang ditempati atau tidak tersedia untuk dipesan."""

    error_code: str = "UNIT_UNAVAILABLE"

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"Unit '{unit_id}' sedang tidak tersedia (terisi/reservasi aktif).")


class ConciergeUnavailableError(ReservationError):
    """Concierge sedang bertugas pada reservasi lain."""

    error_code: str = "CONCIERGE_UNAVAILABLE"

    def __init__(self, concierge_id: str) -> None:
        super().__init__(f"Concierge '{concierge_id}' sedang bertugas pada tamu lain.")


class InsufficientDepositError(ReservationError):
    """Saldo deposit tamu tidak mencukupi ketentuan jaminan minimum."""

    error_code: str = "INSUFFICIENT_DEPOSIT"

    def __init__(self, required: float, available: float) -> None:
        super().__init__(
            f"Saldo deposit tidak mencukupi. Dibutuhkan Rp {required:,.0f}, "
            f"tersedia Rp {available:,.0f}."
        )
        self.required: float = required
        self.available: float = available


class InvalidReservationStateError(ReservationError):
    """Transisi status reservasi tidak diizinkan."""

    error_code: str = "INVALID_RESERVATION_STATE"

    def __init__(self, reservation_id: str, current_status: str, action: str) -> None:
        super().__init__(
            f"Aksi '{action}' tidak dapat dilakukan pada reservasi '{reservation_id}' "
            f"karena berstatus '{current_status}'."
        )


# --- Kategori 5: Persistensi Data ---
class PersistenceError(ResortManagementError):
    """Kesalahan saat membaca atau menulis data permanen."""

    error_code: str = "PERSISTENCE_ERROR"


class DataCorruptionError(PersistenceError):
    """Struktur berkas JSON rusak atau skema tidak valid."""

    error_code: str = "DATA_CORRUPTION"

    def __init__(self, path: str, detail: str) -> None:
        super().__init__(f"Berkas data '{path}' rusak atau tidak valid: {detail}")


class StorageIOError(PersistenceError):
    """Kesalahan I/O sistem berkas saat menyimpan atau mengekspor laporan."""

    error_code: str = "STORAGE_IO_ERROR"

    def __init__(self, path: str, detail: str) -> None:
        super().__init__(f"Gagal melakukan operasi berkas pada '{path}': {detail}")
