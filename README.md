# 🗓️ Exam Scheduling & Management System

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white)
![React](https://img.shields.io/badge/React-CDN-61DAFB?logo=react&logoColor=black)

**[English](#english) · [Türkçe](#türkçe)**

> 💡 An extended version of this project, with PDF exports, Excel class-list import, proximity-based classroom assignment and an interactive onboarding guide, is available at **[Advanced-University-Exam-Scheduler](https://github.com/Ahmet-Erim/Advanced-University-Exam-Scheduler)**.

---

## English

A role-based web application that digitises university exam planning. Admins, department heads, instructors and students each get their own panel, and an automatic scheduling algorithm places exams into time slots and classrooms without student conflicts.

### Features

- **Four roles** with dedicated React panels: Admin, Department Head, Instructor and Student.
- **Automatic exam scheduling** (`schedule_exams`):
  - prevents a student from having two exams at the same time,
  - respects instructor availability,
  - splits large courses across several classrooms based on capacity,
  - limits exams per department per day (1 for finals, 3 for midterms),
  - uses daily slots at 09:00, 11:00, 13:00 and 15:00.
- **Classroom management**: capacity, availability and location info.
- **User and course management**, including bulk import of users and enrolments from Excel.
- **Exam schedule views and CSV export**, with classroom, invigilator and student-seat details for each exam.

### Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python, Flask |
| Database | MySQL (`mysql-connector-python`) |
| Frontend | Jinja templates, React (CDN), Bootstrap 5 |
| Files | `openpyxl` (Excel import), `csv` (export) |

### Getting Started

```bash
git clone https://github.com/Ahmet-Erim/exam-scheduling-management-system.git
cd exam-scheduling-management-system
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install flask mysql-connector-python openpyxl
```

1. Enter your MySQL credentials in `db_config.json` (the database is created automatically if it does not exist).
2. Run the app. All tables and a default admin account are created on first start.

```bash
python app.py   # http://127.0.0.1:5000
```

The default login and a detailed walkthrough of every panel are in the Turkish section below.

---

## Türkçe

> 💡 Bu projenin PDF dışa aktarma, Excel sınıf listesi içe aktarma, yakınlığa göre derslik atama ve etkileşimli tanıtım rehberi eklenmiş genişletilmiş sürümü: **[Advanced-University-Exam-Scheduler](https://github.com/Ahmet-Erim/Advanced-University-Exam-Scheduler)**

Bu proje, üniversite düzeyinde **sınav planlama ve yönetimi** sürecini dijitalleştirmek için geliştirilmiş bir web uygulamasıdır. Sistem; **Admin**, **Bölüm Başkanı**, **Öğretim Üyesi** ve **Öğrenci** rollerine sahip, çok rollü bir yapı sunar.

---

### Özellikler

- **Çok rollü kullanıcı yapısı**
  - Admin
  - Bölüm Başkanı (bolum_yetkilisi)
  - Öğretim Üyesi (ogretim_uyesi)
  - Öğrenci (ogrenci)
- **Rol bazlı paneller (React + Flask)**
  - Admin paneli: fakülte/bölüm yönetimi, kullanıcı yönetimi, otomatik sınav planlama
  - Bölüm Başkanı paneli: ders tanımlama, öğretim üyesi/öğrenci ve ders kayıtları, derslik/müsaitlik yönetimi
  - Öğretim Üyesi paneli: kendi derslerini ve gözetmenlik yaptığı sınavları görme (JSON API üzerinden)
  - Öğrenci paneli: kayıtlı derslerini ve sınav programını görme
- **Otomatik sınav planlama algoritması** (`schedule_exams`)
  - Öğrenci çakışmalarını engelleme
  - Derslik kapasitesine göre çoklu derslik atama
  - Öğretim üyesi müsaitliklerine uyum
  - Fakülte ve bölüm bazlı günlük sınav sayısı kısıtları
- **Derslik yönetimi**
  - Kapasite, kullanılabilirlik ve konum bilgisi (near_info)
  - JSON API ve form tabanlı ekleme/silme/güncelleme
- **Kullanıcı ve rol yönetimi**
  - Admin tarafından kullanıcı oluşturma ve rol atama
  - Bölüm Başkanı tarafından kendi bölümüne bağlı öğretim üyesi/öğrenci oluşturma
  - Excel’den toplu kullanıcı ve ders kaydı içe aktarma (`/api/bolum/users/import`)
- **Sınav programı görüntüleme ve dışa aktarma**
  - Fakülte/bölüm bazlı sınav listesi (JSON)
  - CSV olarak sınav programı dışa aktarma (`/exams/schedule/export`)
  - Sınav başına derslik, gözetmen ve öğrenci dağılımı detayları

---

### Teknolojiler

- **Backend**: Python, Flask
- **Veritabanı**: MySQL
- **ORM / Bağlantı**: `mysql-connector-python`
- **Frontend**:
  - Flask template sistemi (Jinja) ile temel HTML
  - React (CDN üzerinden) ile Admin / Bölüm Başkanı / Öğrenci panelleri
  - Bootstrap 5, Google Fonts (Poppins)
- **Dosya işlemleri**:
  - `openpyxl` ile Excel okuma (kullanıcı/ders içe aktarma)
  - `csv` ile sınav programını dışa aktarma

---

### Proje Yapısı

- `app.py` — Flask uygulaması, rota ve iş mantığının tamamı
- `db_config.json` — MySQL bağlantı ayarları
- `templates/`
  - `login.html` — React tabanlı giriş ekranı
  - `admin_panel.html` — Admin React paneli
  - `bolum_panel.html` — Bölüm Başkanı React paneli
  - `ogrenci_panel.html` — Öğrenci React paneli
  - `ogretim_panel.html` — (varsa) Öğretim Üyesi React paneli
  - `base.html` — Klasik Flask tabanlı sayfalar için temel şablon
- `static/`
  - `css/styles.css`, `css/dashboard.css` — Genel stil ve panel tasarımları
  - `js/login.js` — Giriş ekranı React kodu
  - `js/admin.js` — Admin paneli React kodu
  - `js/department_head.js` — Bölüm Başkanı paneli React kodu
  - `js/student.js` — Öğrenci paneli React kodu
  - `js/instructor.js` — (varsa) Öğretim Üyesi paneli React kodu

Not: React bileşenleri tek sayfalık HTML şablonlarda (ör. `admin_panel.html`) `#root` elemanına render edilir.

---

### Kurulum

#### 1. Gereksinimler

- Python 3.9+ (3.10 önerilir)
- MySQL sunucusu (lokal veya uzak)
- pip (Python paket yöneticisi)

#### 2. Depoyu / Projeyi İndirme

Projeyi klonlayıp klasörüne gir:

```bash
# Örnek
git clone https://github.com/Ahmet-Erim/exam-scheduling-management-system.git
cd exam-scheduling-management-system
```

#### 3. Sanal Ortam (Opsiyonel ama Önerilir)

```bash
python -m venv venv
venv\Scripts\activate
```

#### 4. Python Bağımlılıklarını Yükleme

Projede hazır bir `requirements.txt` olmasa da aşağıdaki paketler gereklidir:

```bash
pip install flask mysql-connector-python openpyxl
```

İsteğe bağlı (geliştirme sırasında işinize yarayabilir):

```bash
pip install python-dotenv
```

> Güvenlik açısından `app.secret_key` ve veritabanı bilgilerini ileride `.env` dosyasına taşımanız tavsiye edilir.

#### 5. Veritabanı Yapılandırması

`db_config.json` içinde MySQL bilgilerinizi düzenleyin:

```json
{
  "host": "localhost",
  "user": "root",
  "password": "",
  "database": "sinav_sistemi"
}
```

- `user` ve `password` alanlarını kendi MySQL kullanıcı bilgilerinizle güncelleyin.
- `database` adı yoksa uygulama ilk çalıştırmada otomatik oluşturur.

#### 6. Veritabanını Oluşturma ve Uygulamayı Çalıştırma

`app.py` doğrudan çalıştırıldığında:

- `init_db()` fonksiyonu ile gerekli tüm tablolar, tetikleyiciler ve **varsayılan admin kullanıcı** oluşturulur.
- Ardından Flask geliştirme sunucusu başlatılır.

```bash
python app.py
```

Varsayılan admin kullanıcı:

- Kullanıcı adı: `admin1`
- Şifre: `1234`

Uygulama varsayılan olarak `http://127.0.0.1:5000/` adresinde çalışır.

---

### Rol Bazlı Kullanım

#### 1. Giriş

- Giriş sayfası: `/` (veya `/login`)
- Giriş ekranı `login.html` üzerinden React ile çalışır.
- Başarılı giriş sonrası kullanıcı rolüne göre ilgili panele yönlendirilir (frontend tarafı `/api/auth/me` endpoint’inden rol bilgisini alır).

#### 2. Admin

- Panel: `/admin`
- Önemli işlevler:
  - Fakülte/bölüm ekleme/güncelleme/silme
    - `GET/POST /api/admin/faculties`
    - `GET/POST /api/admin/departments`
  - Bölüm yetkilisi atama
    - `GET/POST /api/admin/department_officials` veya `/api/admin/officials`
  - Kullanıcı oluşturma (bölüm yetkilisi / öğretim üyesi / öğrenci)
    - `POST /api/admin/users`
  - Kullanıcı listelerini ve detaylarını yönetme
    - `GET /api/admin/user-tables`
    - `PUT/DELETE /api/admin/instructors/<id>`
    - `PUT/DELETE /api/admin/students/<id>`
    - `PUT/DELETE /api/admin/officials/<id>`
  - Otomatik sınav planlama
    - HTML formu üzerinden: `/admin/schedule`
    - JSON API üzerinden: `POST /api/admin/schedule`
  - Sınav programını görüntüleme ve dışa aktarma
    - `GET /api/exams/schedule`
    - `GET /exams/schedule/export`

#### 3. Bölüm Başkanı (bolum_yetkilisi)

- Panel: `/bolum`
- Başlıca yetkiler:
  - Kendi bölümüne ait **dersler**i yönetmek
    - `GET/POST /api/bolum/courses`
    - `PUT/DELETE /api/bolum/courses/<id>`
  - Kendi bölümüne bağlı **öğretim üyesi** ve **öğrenci** kullanıcılarını oluşturmak
    - `POST /api/bolum/users`
    - `POST /api/bolum/users/import` ile Excel’den toplu içe aktarma
  - Öğretim üyeleri / öğrenciler / ders kayıtlarını listelemek ve güncellemek
    - `GET /api/bolum/users-list`
    - `GET/POST /api/bolum/student-courses`
    - `PUT/DELETE /api/bolum/instructors/<id>`
    - `PUT/DELETE /api/bolum/students/<id>`
  - Derslik yönetimi (genel)
    - `GET/POST /api/classrooms`
    - `PUT/DELETE /api/classrooms/<id>`
  - Öğretim üyesi **müsaitlik** aralıklarını yönetmek
    - `GET/POST /api/bolum/availabilities`
    - `DELETE /api/bolum/availabilities/<id>`
  - Kendi bölümüne ait sınav programını görmek
    - `GET /api/exams/schedule` (rol bazlı filtre uygulanır)

#### 4. Öğretim Üyesi

- Panel (React): `/ogretim`
- JSON API üzerinden bilgi:
  - `GET /api/instructor/info`
    - Kendi kimlik bilgileri ve bölümü
    - Verdiği dersler
    - Gözetmen olarak atandığı sınavlar ve derslikleri

#### 5. Öğrenci

- Panel (React): `/ogrenci`
- JSON API üzerinden bilgi:
  - `GET /api/student/info`
    - Kendi kimlik bilgileri ve bölümü
    - Kayıtlı olduğu dersler
    - Ders başına sınav tarihi, saati ve atanmış derslik bilgisi

---

### Otomatik Sınav Planlama Mantığı (Özet)

`app.py` içinde yer alan `schedule_exams(start_date, end_date, exam_kind)` fonksiyonu:

- Veritabanından:
  - Sınav yapılabilir derslikleri (`classrooms`)
  - Sınav gerektiren ve henüz sınavı olmayan dersleri (`courses`)
  - Öğrenci–ders ilişkilerini (`student_courses`)
  - Öğretim üyesi müsaitliklerini (`instructor_availabilities`)
  - Fakülte ve bölüm bilgilerini alır.
- Daha sonra, verilen tarih aralığında günlük ve saatlik slotlar (`09:00`, `11:00`, `13:00`, `15:00`) üzerinde dolaşarak:
  - Aynı öğrencinin aynı anda birden fazla sınava girmesini engeller.
  - Aynı fakülte içinde çakışan sınavları azaltmak için kısıt uygular.
  - Derslik kapasitesini dikkate alarak gerekirse **birden fazla dersliği** aynı sınav için kullanır.
  - Bölüm türüne göre sınav tipi için günlük sınav sayısını sınırlar:
    - `donem_sonu`: bölüm başına günde en fazla 1 sınav
    - `ara_sinav`: bölüm başına günde en fazla 3 sınav
- Atama sonrası:
  - `exams` tablosuna sınav kaydı,
  - `exam_classrooms` tablosuna sınav–derslik ilişkileri,
  - `exam_student_classrooms` tablosuna öğrenci–sınav–derslik atamaları,
  - `exam_invigilators` tablosuna gözetmen atamaları yapılır.

Bu fonksiyon hem HTML formu üzerinden (`/admin/schedule`) hem de JSON API üzerinden (`/api/admin/schedule`) tetiklenebilir.

---

### Güvenlik ve Geliştirme Notları

- Şu an için kullanıcı şifreleri **düz metin** olarak saklanmaktadır. Gerçek bir üretim ortamında:
  - Şifrelerin `bcrypt` veya benzeri bir kütüphane ile hash’lenmesi gerekir.
  - `app.secret_key` değeri `.env` dosyasından alınmalı ve repoda tutulmamalıdır.
- `db_config.json` içindeki veritabanı şifresinin de `.env` veya güvenli bir yapılandırma servisine taşınması önerilir.
- MySQL tablolarında `ON DELETE CASCADE` ilişkileri yoğun olarak kullanılmaktadır; kullanıcı silme işlemleri zincirleme kayıt siler, bu sebeple Admin panelinde silme işlemlerine dikkat edilmelidir.

---

### Geliştirme / Katkı

- Yeni API uçları eklemek için `app.py` içinde ilgili rol altına yeni route’lar tanımlayabilirsiniz.
- React tarafında geliştirme yapmak isterseniz, mevcut JS dosyaları (`static/js/*.js`) içinde bileşenleri güncelleyebilir veya bundler (Vite/Webpack) ile ayrı bir modern frontend yapısına taşıyabilirsiniz.
- Test amacıyla, küçük bir örnek veri seti oluşturmak için:
  - Önce bazı fakülte ve bölümler ekleyin (Admin).
  - Bölüm yetkilisi atayın.
  - Derslikleri ve öğretim üyelerini ekleyin.
  - Öğrencileri ve ders kayıtlarını Excel veya panel üzerinden tanımlayın.
  - Son olarak sınavları otomatik planlayın.

---
