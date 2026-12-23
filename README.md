# Smart Eco-Resort & Hospitality Reservation Management System

**Capstone Project — Pemrograman Berorientasi Objek (CSP2171)**
- **Nama:** Natanael Malangkaemba
- **NIM:** 250211060110
- **Program Studi:** Teknik Informatika, Fakultas Teknik, Universitas Sam Ratulangi (Manado, 2026)

## Arsitektur Modular (`Separation of Concerns`)

```text
capstone_eco_resort/
├── models/
│   ├── __init__.py          # Ekspor publik paket models
│   ├── base.py              # Kelas abstrak ABC (AccommodationUnit, FacilitySpec, Person)
│   ├── domain.py            # SolarEcoUnit, StandardGridUnit, SolarPowerSpec, GridHVACSpec, Guest, Concierge, Reservation
│   └── services.py          # ResortBookingService (Service Layer + try-except-else-finally + rollback)
├── exceptions/
│   ├── __init__.py          # Ekspor publik paket exceptions
│   └── custom_exceptions.py # Hirarki Custom Exception bertingkat (ResortManagementError)
├── storage/
│   ├── __init__.py          # Ekspor publik paket storage
│   └── persistence.py       # JsonResortStorage (atomic write .tmp -> replace, ekspor CSV)
├── data/
│   ├── app_data.json        # Persistensi permanen antarsesi
│   └── reservations_report.csv # Ekspor laporan reservasi CSV
├── tests/
│   └── test_suite.py        # Pengujian otomatis 14 skenario fungsional & edge cases
└── main.py                  # Entry point CLI interaktif (0–9) & mode --demo
```

## Pemetaan 7 Pilar / Persyaratan Teknis PBO

1. **Abstraksi:** `AccommodationUnit(ABC)`, `FacilitySpec(ABC)`, `Person(ABC)` dengan `@abstractmethod`.
2. **Pewarisan & Delegasi:** `SolarEcoUnit` & `StandardGridUnit` mewarisi `AccommodationUnit`; `Guest` & `Concierge` mewarisi `Person`; `SolarPowerSpec` & `GridHVACSpec` mewarisi `FacilitySpec` via `super().__init__()`.
3. **Relasi Antarobjek:** *Composition* (`SolarPowerSpec` & `GridHVACSpec` dibuat internal di konstruktor unit) & *Aggregation* (`Reservation` menerima referensi `Guest`, `Concierge`, `AccommodationUnit` yang tetap hidup mandiri).
4. **Enkapsulasi Data:** Atribut private Name Mangling (`__nightly_rate`, `__total_nights_occupied`, `__deposit_balance`) dengan `@property` & Setter tervalidasi.
5. **Spektrum Metode:** Instance method (`record_stay`, `complete`), `@classmethod` (`create_presidential_suite`, `from_dict`), `@staticmethod` (`validate_unit_code`, `calculate_required_deposit`).
6. **Penanganan Eksepsi:** 19 kelas `Custom Exception` (termasuk root `ResortManagementError`) dengan blok `try-except-else-finally` dan *rollback* atomik.
7. **Persistensi Data:** Penyimpanan atomik JSON (`pathlib.Path` + `.json.tmp` → `replace()`), rekonstruksi identitas *Aggregation* pasca-reload, dan ekspor CSV.

## Cara Menjalankan

Membutuhkan **Python 3.12+** tanpa pustaka pihak ketiga (100% *standard library*).

```bash
# 1. Jalankan Laboratorium Demonstrasi 7 Pilar PBO (mode otomatis)
python main.py --demo

# 2. Jalankan aplikasi CLI interaktif (menu 0–9)
python main.py

# 3. Jalankan pengujian otomatis 14 skenario & edge cases
python tests/test_suite.py
```

## Diagram Kelas (Mermaid)

```mermaid
classDiagram
    class AccommodationUnit {
        <<abstract>>
        -__nightly_rate: float
        -__total_nights_occupied: int
        -__deposit_balance: float
        +calculate_stay_fee(nights)* float
        +calculate_energy_score()* float
        +validate_unit_code(code)$ bool
        +create_presidential_suite()$ AccommodationUnit
    }
    class FacilitySpec {
        <<abstract>>
        +get_spec_type()* str
        +get_spec_summary()* str
        +to_dict()* dict
    }
    class Person {
        <<abstract>>
        #_person_id: str
        #_full_name: str
        +get_role_label()* str
        +to_dict()* dict
    }
    AccommodationUnit <|-- SolarEcoUnit
    AccommodationUnit <|-- StandardGridUnit
    FacilitySpec <|-- SolarPowerSpec
    FacilitySpec <|-- GridHVACSpec
    Person <|-- Guest
    Person <|-- Concierge
    SolarEcoUnit *-- SolarPowerSpec : Composition
    StandardGridUnit *-- GridHVACSpec : Composition
    Reservation o-- Guest : Aggregation
    Reservation o-- Concierge : Aggregation
    Reservation o-- AccommodationUnit : Aggregation
    ResortBookingService --> JsonResortStorage : Persistence
```
