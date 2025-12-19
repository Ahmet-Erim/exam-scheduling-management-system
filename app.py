from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, make_response
import mysql.connector
import json
import os
import csv
import io
import random
from datetime import datetime, date, time, timedelta
from openpyxl import load_workbook


app = Flask(__name__)
app.secret_key = "super-secret-key"  # Geliştirmede basit bir key, projede .env'e alınmalı


# ----------------------
# MySQL BAĞLANTI AYARLARI (JSON'DAN)
# ----------------------

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "db_config.json")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
	db_config = json.load(f)


def get_connection():
	return mysql.connector.connect(**db_config)


def init_db():
	"""Veritabanını ve örnek kullanıcıları oluşturur (yoksa)."""
	db_name = db_config["database"]

	# Veritabanı server'ına bağlan (veritabanı ismi olmadan)
	conn = mysql.connector.connect(
		host=db_config["host"],
		user=db_config["user"],
		password=db_config["password"],
	)
	cur = conn.cursor()

	# Veritabanı yoksa oluştur
	cur.execute(
		f"CREATE DATABASE IF NOT EXISTS {db_name} "
		"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
	)
	cur.close()
	conn.close()

	# Oluşturulan/verili veritabanına bağlan
	conn = get_connection()
	cur = conn.cursor()

	# ----------------------
	# TEMEL KULLANICI TABLOSU
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS users (
			id INT AUTO_INCREMENT PRIMARY KEY,
			username VARCHAR(50) UNIQUE NOT NULL,
			password VARCHAR(100) NOT NULL,
			role ENUM('admin','bolum_yetkilisi','ogretim_uyesi','ogrenci') NOT NULL,
			full_name VARCHAR(100)
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)
	
	# Mevcut users tablosuna full_name kolonu ekle (eğer yoksa)
	try:
		cur.execute("ALTER TABLE users ADD COLUMN full_name VARCHAR(100)")
	except mysql.connector.Error:
		pass  # Kolon zaten varsa hata verme

	# ----------------------
	# FAKÜLTE / BÖLÜM
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS faculties (
			id INT AUTO_INCREMENT PRIMARY KEY,
			name VARCHAR(100) NOT NULL
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS departments (
			id INT AUTO_INCREMENT PRIMARY KEY,
			faculty_id INT NOT NULL,
			name VARCHAR(100) NOT NULL,
			FOREIGN KEY (faculty_id) REFERENCES faculties(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# ----------------------
	# DERSLİKLER
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS classrooms (
			id INT AUTO_INCREMENT PRIMARY KEY,
			name VARCHAR(50) NOT NULL,
			capacity INT NOT NULL,
			is_available TINYINT(1) NOT NULL DEFAULT 1,
			near_info VARCHAR(255) NULL
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# ----------------------
	# ÖĞRETİM ÜYELERİ
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS instructors (
			id INT AUTO_INCREMENT PRIMARY KEY,
			user_id INT NOT NULL,
			department_id INT NOT NULL,
			full_name VARCHAR(100) NOT NULL,
			FOREIGN KEY (user_id) REFERENCES users(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (department_id) REFERENCES departments(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# ----------------------
	# DERSLER
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS courses (
			id INT AUTO_INCREMENT PRIMARY KEY,
			name VARCHAR(150) NOT NULL,
			department_id INT NOT NULL,
			instructor_id INT NOT NULL,
			student_count INT NOT NULL DEFAULT 0,
			exam_duration VARCHAR(10) DEFAULT '60',
			exam_type ENUM('yazili','uygulama','proje','diger') DEFAULT 'yazili',
			exam_exists TINYINT(1) NOT NULL DEFAULT 1,
			special_notes TEXT NULL,
			FOREIGN KEY (department_id) REFERENCES departments(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (instructor_id) REFERENCES instructors(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# Eski veritabanlarında exam_duration ENUM olarak tanımlı olabilir; serbest dakika değeri için VARCHAR'a çevir
	try:
		cur.execute(
			"""
			ALTER TABLE courses
			MODIFY COLUMN exam_duration VARCHAR(10) DEFAULT '60'
			"""
		)
	except mysql.connector.Error:
		pass

	# ----------------------
	# ÖĞRENCİLER
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS students (
			id INT AUTO_INCREMENT PRIMARY KEY,
			user_id INT NOT NULL,
			department_id INT NOT NULL,
			full_name VARCHAR(100) NOT NULL,
			FOREIGN KEY (user_id) REFERENCES users(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (department_id) REFERENCES departments(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS student_courses (
			id INT AUTO_INCREMENT PRIMARY KEY,
			student_id INT NOT NULL,
			course_id INT NOT NULL,
			FOREIGN KEY (student_id) REFERENCES students(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (course_id) REFERENCES courses(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# Öğrenci ders kaydı değişince dersin öğrenci sayısını otomatik güncelleyen tetikleyiciler
	# (Her başlangıçta var olan tetikleyiciler düşürülür, sonra yeniden oluşturulur.)
	cur.execute("DROP TRIGGER IF EXISTS trg_student_courses_after_insert")
	cur.execute(
		"""
		CREATE TRIGGER trg_student_courses_after_insert
		AFTER INSERT ON student_courses
		FOR EACH ROW
			UPDATE courses
			SET student_count = student_count + 1
			WHERE id = NEW.course_id
		"""
	)
	cur.execute("DROP TRIGGER IF EXISTS trg_student_courses_after_delete")
	cur.execute(
		"""
		CREATE TRIGGER trg_student_courses_after_delete
		AFTER DELETE ON student_courses
		FOR EACH ROW
			UPDATE courses
			SET student_count = GREATEST(student_count - 1, 0)
			WHERE id = OLD.course_id
		"""
	)

	# ----------------------
	# BÖLÜM YETKİLİLERİ
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS department_officials (
			id INT AUTO_INCREMENT PRIMARY KEY,
			user_id INT NOT NULL,
			department_id INT NOT NULL,
			FOREIGN KEY (user_id) REFERENCES users(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (department_id) REFERENCES departments(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# ----------------------
	# ÖĞRETİM ÜYESİ MÜSAİTLİKLERİ
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS instructor_availabilities (
			id INT AUTO_INCREMENT PRIMARY KEY,
			instructor_id INT NOT NULL,
			day_of_week ENUM('Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar') NOT NULL,
			start_time TIME NOT NULL,
			end_time TIME NOT NULL,
			FOREIGN KEY (instructor_id) REFERENCES instructors(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# ----------------------
	# SINAVLAR VE DERSLİK ATAMALARI
	# ----------------------
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS exams (
			id INT AUTO_INCREMENT PRIMARY KEY,
			course_id INT NOT NULL,
			exam_date DATE NOT NULL,
			start_time TIME NOT NULL,
			end_time TIME NOT NULL,
			exam_type ENUM('yazili','uygulama','proje','diger') DEFAULT 'yazili',
			FOREIGN KEY (course_id) REFERENCES courses(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS exam_classrooms (
			id INT AUTO_INCREMENT PRIMARY KEY,
			exam_id INT NOT NULL,
			classroom_id INT NOT NULL,
			assigned_student_count INT NOT NULL DEFAULT 0,
			FOREIGN KEY (exam_id) REFERENCES exams(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (classroom_id) REFERENCES classrooms(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# Öğrencilerin sınav için atandığı derslikleri tutan tablo
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS exam_student_classrooms (
			id INT AUTO_INCREMENT PRIMARY KEY,
			exam_id INT NOT NULL,
			student_id INT NOT NULL,
			classroom_id INT NOT NULL,
			FOREIGN KEY (exam_id) REFERENCES exams(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (student_id) REFERENCES students(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (classroom_id) REFERENCES classrooms(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# Gözetmen öğretim üyeleri (sınav başına birden fazla öğretim üyesi atanabilir)
	cur.execute(
		"""
		CREATE TABLE IF NOT EXISTS exam_invigilators (
			id INT AUTO_INCREMENT PRIMARY KEY,
			exam_id INT NOT NULL,
			instructor_id INT NOT NULL,
			classroom_id INT NULL,
			FOREIGN KEY (exam_id) REFERENCES exams(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (instructor_id) REFERENCES instructors(id)
				ON DELETE CASCADE ON UPDATE CASCADE,
			FOREIGN KEY (classroom_id) REFERENCES classrooms(id)
				ON DELETE CASCADE ON UPDATE CASCADE
		) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
		"""
	)

	# Mevcut veritabanlarında classroom_id kolonu yoksa ekle
	try:
		cur.execute(
			"""
			ALTER TABLE exam_invigilators
			ADD COLUMN classroom_id INT NULL,
			ADD CONSTRAINT fk_exam_invigilators_classroom
				FOREIGN KEY (classroom_id) REFERENCES classrooms(id)
				ON DELETE CASCADE ON UPDATE CASCADE
			"""
		)
	except mysql.connector.Error:
		pass

	# ----------------------
	# ADMIN KULLANICISI (Sadece admin1 otomatik eklenir)
	# ----------------------
	cur.execute("SELECT id FROM users WHERE username=%s", ("admin1",))
	if cur.fetchone() is None:
		cur.execute(
			"INSERT INTO users (username, password, role, full_name) VALUES (%s, %s, %s, %s)",
			("admin1", "1234", "admin", "Sistem Yöneticisi"),
		)

	conn.commit()
	cur.close()
	conn.close()


 # HTML şablonları artık templates klasöründe tutuluyor


# ----------------------
# YARDIMCI FONKSİYONLAR
# ----------------------

def login_required(roles=None):
		"""Basit role-based decorator benzeri kontrol fonksiyonu."""

		def wrapper(view_func):
				def inner(*args, **kwargs):
						if "username" not in session:
								flash("Lütfen önce giriş yapın.")
								return redirect(url_for("login"))

						if roles is not None and session.get("role") not in roles:
								flash("Bu sayfaya erişim yetkiniz yok.")
								return redirect(url_for("login"))

						return view_func(*args, **kwargs)

				# Flask için gerekli
				inner.__name__ = view_func.__name__
				return inner

		return wrapper


# ----------------------
# OTOMATİK PLANLAMA YARDIMCI FONKSİYONU
# ----------------------


TURKISH_WEEKDAYS = [
		"Pazartesi",
		"Salı",
		"Çarşamba",
		"Perşembe",
		"Cuma",
		"Cumartesi",
		"Pazar",
]

SLOT_START_TIMES = [
		"09:00",
		"11:00",
		"13:00",
		"15:00",
]


def schedule_exams(start_date: date, end_date: date, exam_kind: str = "donem_sonu"):
		"""Basit bir greedy algoritma ile sınavları tarih/saat/dersliklere yerleştirir.

		Kısıtlar:
		- Her ders için en fazla bir sınav oluşturulur (zaten mevcut sınavı olan dersler atlanır).
		- Aynı anda aynı öğrencinin iki sınavı olmaz (öğrenci-çakışma kontrolü).
		- Aynı anda aynı derslikte iki sınav olmaz.
		- Kapasite yetersizse birden fazla derslik birleştirilir.
		- Hocanın müsaitlikleri tanımlıysa, sadece o aralıklarda sınav atanır.
		- Sınav türüne göre bölüm başına günlük sınav limiti uygulanır:
		  * "donem_sonu": aynı bölüm için günde en fazla 1 sınav
		  * "ara_sinav": aynı bölüm için günde en fazla 3 sınav
		"""

		# Geçersiz değer gelirse güvenli bir varsayılan kullan
		if not exam_kind:
				exam_kind = "donem_sonu"
		elif exam_kind not in ("donem_sonu", "ara_sinav"):
				exam_kind = "donem_sonu"

		conn = get_connection()
		cur = conn.cursor(dictionary=True, buffered=True)

		# Uygun derslikler (sınav yapılabilir derslikler)
		cur.execute(
				"SELECT id, name, capacity FROM classrooms WHERE is_available = 1 ORDER BY capacity DESC"
		)
		classrooms = cur.fetchall()
		if not classrooms:
				cur.close()
				conn.close()
				return {"scheduled": [], "unscheduled": ["Hiç uygun derslik tanımlı değil."]}

		# Sınav gerektiren ve henüz sınavı olmayan dersler
		cur.execute(
				"""
				SELECT c.*, i.full_name AS instructor_name,
				       d.name AS department_name,
				       f.id AS faculty_id,
				       f.name AS faculty_name
				FROM courses c
				JOIN instructors i ON c.instructor_id = i.id
				JOIN departments d ON c.department_id = d.id
				JOIN faculties f ON d.faculty_id = f.id
				WHERE c.exam_exists = 1
				  AND NOT EXISTS (SELECT 1 FROM exams e WHERE e.course_id = c.id)
				"""
		)
		courses = cur.fetchall()
		if not courses:
				cur.close()
				conn.close()
				return {"scheduled": [], "unscheduled": ["Planlanacak ders bulunmuyor (tüm sınavlar atanmış veya sınavı olmayan dersler)."]}

		# Öğretim üyesi müsaitliklerini önceden al
		cur.execute("SELECT * FROM instructor_availabilities")
		rows = cur.fetchall()
		avail_map = {}
		for r in rows:
				avail_map.setdefault(r["instructor_id"], []).append(r)

		# Fakülte bazında öğretim üyeleri listesi (gözetmen dağıtımı için)
		cur.execute(
				"""
				SELECT i.id AS instructor_id, d.faculty_id
				FROM instructors i
				JOIN departments d ON i.department_id = d.id
				"""
		)
		rows = cur.fetchall()
		faculty_instructors = {}
		for r in rows:
				fid = r.get("faculty_id")
				if fid is not None:
						faculty_instructors.setdefault(fid, []).append(r["instructor_id"])

		results_scheduled = []
		results_unscheduled = []

		# Çok öğrencili dersleri önce yerleştirmek için sırala
		courses_sorted = sorted(courses, key=lambda c: c["student_count"], reverse=True)

		for course in courses_sorted:
				placed = False
				course_id = course["id"]
				student_count = course["student_count"] or 0
				exam_duration_minutes = int(course["exam_duration"] or 60)
				instructor_id = course["instructor_id"]
				faculty_id = course.get("faculty_id")
				instructor_avails = avail_map.get(instructor_id, [])
				primary_has_avails = bool(instructor_avails)

				day_count = (end_date - start_date).days + 1
				for day_offset in range(day_count):
						current_date = start_date + timedelta(days=day_offset)
						weekday_name = TURKISH_WEEKDAYS[current_date.weekday()]

						# Gün seçimi:
						# - Eğer dersi veren hocanın müsaitlik kaydı varsa, sadece onun çalıştığı günler
						# - Eğer hiç müsaitlik kaydı yoksa, aynı fakültedeki diğer hocalardan
						#   en az birinin çalıştığı günler kullanılabilir.
						if primary_has_avails:
								day_has_avail = any(av["day_of_week"] == weekday_name for av in instructor_avails)
						else:
								day_has_avail = False
								if faculty_id is not None:
										for iid in faculty_instructors.get(faculty_id, []):
												other_avails = avail_map.get(iid, [])
												if any(av["day_of_week"] == weekday_name for av in other_avails):
														day_has_avail = True
														break
						if not day_has_avail:
							continue

						# Sınav türüne göre bölüm başına günlük sınav sayısı limiti
						department_id = course["department_id"]
						cur.execute(
								"""
								SELECT COUNT(*) AS cnt
								FROM exams e
								JOIN courses c2 ON c2.id = e.course_id
								WHERE e.exam_date = %s AND c2.department_id = %s
								""",
								(current_date, department_id),
						)
						row_dept = cur.fetchone()
						dept_exam_count = row_dept["cnt"] if row_dept and row_dept["cnt"] is not None else 0

						# Bölüm başına günlük sınav limiti
						if exam_kind == "donem_sonu" and dept_exam_count >= 1:
								continue
						if exam_kind == "ara_sinav" and dept_exam_count >= 3:
								continue

						for slot_str in SLOT_START_TIMES:
								start_h, start_m = map(int, slot_str.split(":"))
								start_t = time(start_h, start_m)
								end_dt = datetime.combine(date.today(), start_t) + timedelta(
										minutes=exam_duration_minutes
								)
								end_t = end_dt.time()

								# Aynı fakülte içindeki bölümlerin sınavları aynı anda olmasın
								if faculty_id is not None:
										cur.execute(
												"""
												SELECT COUNT(*) AS cnt
												FROM exams e
												JOIN courses c2 ON c2.id = e.course_id
												JOIN departments d2 ON d2.id = c2.department_id
												WHERE e.exam_date = %s
												  AND d2.faculty_id = %s
												  AND NOT (e.end_time <= %s OR e.start_time >= %s)
												""",
												(current_date, faculty_id, start_t, end_t),
										)
										row_fac = cur.fetchone()
										if row_fac and row_fac["cnt"] > 0:
												continue  # Bu fakültede aynı anda başka sınav var

								# Aynı fakülte içindeki bölümlerin sınavları aynı anda olmasın
								if faculty_id is not None:
										cur.execute(
												"""
												SELECT COUNT(*) AS cnt
												FROM exams e
												JOIN courses c2 ON c2.id = e.course_id
												JOIN departments d2 ON d2.id = c2.department_id
												WHERE e.exam_date = %s
												  AND d2.faculty_id = %s
												  AND NOT (e.end_time <= %s OR e.start_time >= %s)
												""",
												(current_date, faculty_id, start_t, end_t),
										)
										row_fac = cur.fetchone()
										if row_fac and row_fac["cnt"] > 0:
												continue  # Bu fakültede aynı anda başka sınav var

								# Öğrenci çakışması kontrolü (herhangi bir zaman aralığı çakışması)
								cur.execute(
										"""
										SELECT COUNT(DISTINCT sc1.student_id) AS cnt
										FROM exams e
										JOIN student_courses sc1 ON sc1.course_id = e.course_id
										JOIN student_courses sc2 ON sc2.student_id = sc1.student_id AND sc2.course_id = %s
										WHERE e.exam_date = %s
										  AND NOT (e.end_time <= %s OR e.start_time >= %s)
										""",
										(course_id, current_date, start_t, end_t),
								)
								row_conf = cur.fetchone()
								if row_conf and row_conf["cnt"] > 0:
										continue  # Bu slotta öğrenci çakışması var

								# Bu tarih/saat aralığında kullanılan derslikleri bul (herhangi bir çakışma)
								cur.execute(
										"""
										SELECT ec.classroom_id
										FROM exams e
										JOIN exam_classrooms ec ON e.id = ec.exam_id
										WHERE e.exam_date = %s
										  AND NOT (e.end_time <= %s OR e.start_time >= %s)
										""",
										(current_date, start_t, end_t),
								)
								used_rooms = {r["classroom_id"] for r in cur.fetchall()}

								free_rooms = [r for r in classrooms if r["id"] not in used_rooms]
								if not free_rooms:
										continue

								# Kapasite kontrolü – gerekirse birden fazla derslik birleştir
								total_cap = 0
								selected_rooms = []
								for room in free_rooms:
										selected_rooms.append(room)
										total_cap += room["capacity"]
										if total_cap >= student_count:
												break

								if total_cap < student_count:
										continue  # Bu slotta kapasite yetmiyor

								# Bu noktada sınavı yerleştirebiliriz
								cur.execute(
										"""
										INSERT INTO exams (course_id, exam_date, start_time, end_time, exam_type)
										VALUES (%s, %s, %s, %s, %s)
										""",
										(course_id, current_date, start_t, end_t, course["exam_type"]),
								)
								exam_id = cur.lastrowid

								# Öğrencileri dersliklere paylaştır
								# Önce bu dersi alan öğrencilerin listesini al
								cur.execute(
									"""
									SELECT sc.student_id
									FROM student_courses sc
									WHERE sc.course_id = %s
									ORDER BY sc.student_id
									""",
									(course_id,),
								)
								student_rows = cur.fetchall()
								student_ids = [r["student_id"] for r in student_rows]
								# Güvenlik için: sayım uyuşmazsa yine de listedeki öğrenci sayısını kullan
								total_students = len(student_ids)
								remaining = total_students
								idx = 0
								for room in selected_rooms:
									if remaining <= 0:
										break
									capacity = room["capacity"]
									assign = min(capacity, remaining)
									# exam_classrooms kaydını oluştur
									cur.execute(
										"""
										INSERT INTO exam_classrooms (exam_id, classroom_id, assigned_student_count)
										VALUES (%s, %s, %s)
										""",
										(exam_id, room["id"], assign),
									)
									# Bu dersliğe atanacak öğrencileri exam_student_classrooms tablosuna yaz
									for _ in range(assign):
										if idx >= total_students:
											break
										student_id_for_room = student_ids[idx]
										idx += 1
										cur.execute(
											"""
											INSERT INTO exam_student_classrooms (exam_id, student_id, classroom_id)
											VALUES (%s, %s, %s)
											""",
											(exam_id, student_id_for_room, room["id"]),
										)
									remaining -= assign

								# Gözetmen öğretim üyelerini ata: kullanılan derslik sayısı kadar
								room_count = len(selected_rooms)
								if room_count > 0:
									invigilator_ids = []
									# Önce dersi veren hocayı ekle (sadece herhangi bir müsaitlik kaydı varsa)
									if instructor_id is not None and primary_has_avails:
										invigilator_ids.append(instructor_id)
									# Aynı fakültedeki diğer öğretim üyelerini ekle
									if faculty_id is not None:
										for iid in faculty_instructors.get(faculty_id, []):
											# Aynı hocayı iki kez ekleme
											if iid == instructor_id:
												continue
											# Bu hocanın o gün için çalışma kaydı var mı?
											other_avails = avail_map.get(iid, [])
											if not other_avails:
												continue
											if not any(av["day_of_week"] == weekday_name for av in other_avails):
												continue
											invigilator_ids.append(iid)
									# Yeterli hoca yoksa, en az mevcut sayıda gözetmen ata
									room_ids = [room["id"] for room in selected_rooms]
									needed = min(len(room_ids), len(invigilator_ids))
									if needed > 0:
										# Hangi hocanın hangi sınıfa gideceğini rastgele belirle
										random.shuffle(room_ids)
										random.shuffle(invigilator_ids)
										for idx in range(needed):
											classroom_id = room_ids[idx]
											instructor_for_room = invigilator_ids[idx]
											cur.execute(
												"""
												INSERT INTO exam_invigilators (exam_id, instructor_id, classroom_id)
												VALUES (%s, %s, %s)
												""",
												(exam_id, instructor_for_room, classroom_id),
											)

								conn.commit()
								results_scheduled.append(
										{
												"course_name": course["name"],
												"department_name": course["department_name"],
												"exam_date": current_date.isoformat(),
												"start_time": start_t.strftime("%H:%M"),
												"end_time": end_t.strftime("%H:%M"),
										}
								)
								placed = True
								break

						if placed:
								break

				if not placed:
						results_unscheduled.append(
								f"Ders yerleştirilemedi: {course['name']} ({course['department_name']})"
						)

		cur.close()
		conn.close()
		return {"scheduled": results_scheduled, "unscheduled": results_unscheduled}


# ----------------------
# ROUTE'LAR
# ----------------------


@app.route("/", methods=["GET", "POST"])
def login():
		# React tabanlı login arayüzünü döner
		return render_template("login.html")


@app.route("/api/auth/login", methods=["POST"])
def api_login():
		data = request.get_json(silent=True) or {}
		username = data.get("username")
		password = data.get("password")

		if not username or not password:
				return jsonify({"message": "Kullanıcı adı ve şifre zorunlu."}), 400

		conn = get_connection()
		cur = conn.cursor(dictionary=True, buffered=True)
		cur.execute(
				"SELECT * FROM users WHERE username=%s AND password=%s",
				(username, password),
		)
		user = cur.fetchone()
		cur.close()
		conn.close()

		if not user:
				return jsonify({"message": "Kullanıcı adı veya şifre hatalı."}), 401

		# Oturum bilgilerini kaydet
		session["user_id"] = user["id"]
		session["username"] = user["username"]
		session["role"] = user["role"]

		# Veritabanı rolünü frontend'in beklediği Türkçe role çevir
		role_map = {
				"admin": "Admin",
				"bolum_yetkilisi": "Bölüm Başkanı",
				"ogretim_uyesi": "Öğretim Üyesi",
				"ogrenci": "Öğrenci",
		}
		frontend_role = role_map.get(user["role"], user["role"])

		return jsonify({
				"user": {
						"username": user["username"],
						"role": frontend_role,
				}
		})


@app.route("/api/auth/me", methods=["GET"])
def api_auth_me():
		"""Oturumdaki kullanıcının bilgilerini JSON olarak döner.

		Frontend'in beklediği gibi rol isimleri Türkçe döndürülür.
		"""
		user_id = session.get("user_id")
		username = session.get("username")
		role = session.get("role")

		if not user_id or not username or not role:
				return jsonify({"message": "Oturum bulunamadı."}), 401

		role_map = {
				"admin": "Admin",
				"bolum_yetkilisi": "Bölüm Başkanı",
				"ogretim_uyesi": "Öğretim Üyesi",
				"ogrenci": "Öğrenci",
		}
		frontend_role = role_map.get(role, role)

		# Varsayılan olarak kullanıcı adını kullan
		full_name = username

		# Tüm kullanıcılar için users tablosundan full_name'i al, yoksa ilgili tablolardan
		try:
			conn = get_connection()
			cur = conn.cursor(dictionary=True)
			
			# Önce users tablosundan full_name'i kontrol et
			cur.execute("SELECT full_name FROM users WHERE id=%s", (user_id,))
			row = cur.fetchone()
			if row and row.get("full_name"):
				full_name = row["full_name"]
			# Eğer users'da yoksa ve ogretim_uyesi veya ogrenci ise ilgili tablodan al
			elif role == "ogretim_uyesi":
				cur.execute("SELECT full_name FROM instructors WHERE user_id=%s", (user_id,))
				row = cur.fetchone()
				if row and row.get("full_name"):
					full_name = row["full_name"]
			elif role == "ogrenci":
				cur.execute("SELECT full_name FROM students WHERE user_id=%s", (user_id,))
				row = cur.fetchone()
				if row and row.get("full_name"):
					full_name = row["full_name"]
		finally:
			try:
				cur.close()
				conn.close()
			except Exception:
				pass

		# React panelleri /api/auth/me sonucunda doğrudan
		# { username, role, full_name } yapısını bekliyor.
		return jsonify({
			"username": username,
			"role": frontend_role,
			"full_name": full_name,
		})
@app.route("/logout")
def logout():
		session.clear()
		flash("Başarıyla çıkış yapıldı.")
		return redirect(url_for("login"))


@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
		"""JSON tabanlı çıkış endpoint'i (React paneller için)."""
		session.clear()
		return jsonify({"message": "Çıkış yapıldı."})


@app.route("/admin")
@login_required(roles=["admin"])
def admin_panel():
		return render_template("admin_panel.html", title="Admin Paneli")


@app.route("/admin/schedule", methods=["POST"])
@login_required(roles=["admin"])
def run_schedule():
		start_date_str = request.form.get("start_date")
		end_date_str = request.form.get("end_date")

		if not start_date_str or not end_date_str:
				flash("Başlangıç ve bitiş tarihleri zorunludur.")
				return redirect(url_for("admin_panel"))

		try:
				start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
				end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
		except ValueError:
				flash("Tarih formatı geçersiz.")
				return redirect(url_for("admin_panel"))

		if end_date < start_date:
				flash("Bitiş tarihi başlangıç tarihinden önce olamaz.")
				return redirect(url_for("admin_panel"))

		# Mevcut sınav programını temizle (HTML formu da React API ile aynı davransın)
		conn = get_connection()
		cur = conn.cursor()
		try:
				# Önce ilişki tablolarını, sonra sınavları sil
				cur.execute("DELETE FROM exam_student_classrooms")
				cur.execute("DELETE FROM exam_classrooms")
				cur.execute("DELETE FROM exam_invigilators")
				cur.execute("DELETE FROM exams")
				conn.commit()
		except Exception:
				conn.rollback()
		finally:
				cur.close()
				conn.close()

		# Eski HTML formu için varsayılan olarak dönem sonu sınavı kabul edilir
		result = schedule_exams(start_date, end_date, exam_kind="donem_sonu")
		scheduled = result.get("scheduled", [])
		unscheduled = result.get("unscheduled", [])

		# Tüm dersler yerleşemediyse kullanıcıya uyarı ver
		if unscheduled:
				flash("Bazı dersler sınav programına eklenemedi. Ayrıntıları listede görebilirsiniz.")

		if not scheduled and not unscheduled:
				flash("Planlanacak ders bulunamadı.")

		return render_template(
				"admin_panel.html",
				title="Admin Paneli",
				scheduled=scheduled,
				unscheduled=unscheduled,
		)


@app.route("/admin/structure")
@login_required(roles=["admin"])
def admin_structure():
		# Eski HTML route - artık admin paneline yönlendiriliyor
		return redirect(url_for("admin_panel"))


@app.route("/admin/faculties/add", methods=["POST"])
@login_required(roles=["admin"])
def admin_add_faculty():
		name = request.form.get("name")
		if not name:
				flash("Fakülte adı zorunludur.")
				return redirect(url_for("admin_structure"))

		conn = get_connection()
		cur = conn.cursor()
		cur.execute("INSERT INTO faculties (name) VALUES (%s)", (name,))
		conn.commit()
		cur.close()
		conn.close()
		flash("Fakülte eklendi.")
		return redirect(url_for("admin_structure"))


@app.route("/admin/departments/add", methods=["POST"])
@login_required(roles=["admin"])
def admin_add_department():
		name = request.form.get("name")
		faculty_id = request.form.get("faculty_id", type=int)
		if not name or not faculty_id:
				flash("Bölüm adı ve fakülte zorunludur.")
				return redirect(url_for("admin_structure"))

		conn = get_connection()
		cur = conn.cursor()
		cur.execute(
				"INSERT INTO departments (faculty_id, name) VALUES (%s, %s)",
				(faculty_id, name),
		)
		conn.commit()
		cur.close()
		conn.close()
		flash("Bölüm eklendi.")
		return redirect(url_for("admin_structure"))


@app.route("/admin/departments/assign_official", methods=["POST"])
@login_required(roles=["admin"])
def admin_assign_department_official():
		department_id = request.form.get("department_id", type=int)
		user_id = request.form.get("user_id", type=int)
		if not department_id or not user_id:
				flash("Bölüm ve kullanıcı seçilmelidir.")
				return redirect(url_for("admin_structure"))

		conn = get_connection()
		cur = conn.cursor()
		# Önce mevcut atamayı sil
		cur.execute(
				"DELETE FROM department_officials WHERE department_id=%s", (department_id,)
		)
		# Yeni atamayı ekle
		cur.execute(
				"INSERT INTO department_officials (user_id, department_id) VALUES (%s, %s)",
				(user_id, department_id),
		)
		conn.commit()
		cur.close()
		conn.close()
		flash("Bölüm yetkilisi ataması güncellendi.")
		return redirect(url_for("admin_structure"))


@app.route("/admin/instructors")
@login_required(roles=["admin"])
def admin_instructors():
		# Bu proje tasarımında öğretim üyesi atamaları bölüm yetkilisi tarafından yönetiliyor.
		flash("Öğretim üyesi atamaları bölüm yetkilisi panelinden yapılmaktadır.")
		return redirect(url_for("admin_panel"))


@app.route("/bolum")
@login_required(roles=["bolum_yetkilisi"])
def bolum_panel():
		user_id = session.get("user_id")
		conn = get_connection()
		cur = conn.cursor(dictionary=True, buffered=True)

		# Bölüm yetkilisinin bölümü
		cur.execute(
				"SELECT department_id FROM department_officials WHERE user_id=%s",
				(user_id,),
		)
		row = cur.fetchone()
		if not row:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
				return redirect(url_for("login"))

		department_id = row["department_id"]

		# Ders listesi (sadece kendi bölümü)
		cur.execute(
				"""
				SELECT c.id, c.name, c.student_count, c.exam_duration, c.exam_type,
				       d.name AS department_name,
				       i.full_name AS instructor_name,
				       c.exam_exists
				FROM courses c
				JOIN departments d ON c.department_id = d.id
				JOIN instructors i ON c.instructor_id = i.id
				WHERE c.department_id = %s
				ORDER BY c.id DESC
				""",
				(department_id,),
		)
		courses = cur.fetchall()

		# Bölümler ve öğretim üyeleri (yeni ders ekleme formu için) – sadece kendi bölümü
		cur.execute("SELECT id, name FROM departments WHERE id=%s", (department_id,))
		departments = cur.fetchall()
		cur.execute(
				"SELECT id, full_name FROM instructors WHERE department_id=%s ORDER BY full_name",
				(department_id,),
		)
		instructors = cur.fetchall()

		cur.close()
		conn.close()

		return render_template(
				"bolum_panel.html",
				title="Bölüm Yetkilisi Paneli",
				courses=courses,
				departments=departments,
				instructors=instructors,
		)


@app.route("/exams/schedule")
@login_required(roles=["admin", "bolum_yetkilisi"])
def exam_schedule():
		# Eski HTML route - ilgili panele yönlendiriliyor
		if session.get("role") == "admin":
				return redirect(url_for("admin_panel"))
		else:
				return redirect(url_for("bolum_panel"))


@app.route("/exams/schedule/export")
@login_required(roles=["admin", "bolum_yetkilisi"])
def export_exam_schedule():
		faculty_id = request.args.get("faculty_id", type=int)
		department_id = request.args.get("department_id", type=int)

		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		query = """
		SELECT e.exam_date, e.start_time, e.end_time, e.exam_type,
		       c.name AS course_name,
		       GROUP_CONCAT(DISTINCT COALESCE(i2.full_name, i.full_name) SEPARATOR ', ') AS instructor_name,
		       d.name AS department_name,
		       f.name AS faculty_name,
		       GROUP_CONCAT(DISTINCT cl.name SEPARATOR ', ') AS classroom_names
		FROM exams e
		JOIN courses c ON e.course_id = c.id
		JOIN instructors i ON c.instructor_id = i.id
		JOIN departments d ON c.department_id = d.id
		JOIN faculties f ON d.faculty_id = f.id
		LEFT JOIN exam_classrooms ec ON e.id = ec.exam_id
		LEFT JOIN classrooms cl ON ec.classroom_id = cl.id
		LEFT JOIN exam_invigilators ei ON e.id = ei.exam_id
		LEFT JOIN instructors i2 ON ei.instructor_id = i2.id
		"""

		conditions = []
		params = []
		if faculty_id:
				conditions.append("f.id = %s")
				params.append(faculty_id)
		if department_id:
				conditions.append("d.id = %s")
				params.append(department_id)

		if conditions:
				query += " WHERE " + " AND ".join(conditions)

		query += (
				" GROUP BY e.id, e.exam_date, e.start_time, e.end_time, e.exam_type, "
				"c.name, d.name, f.name "
				"ORDER BY e.exam_date, e.start_time, f.name, d.name"
		)

		cur.execute(query, params)
		exams = cur.fetchall()

		cur.close()
		conn.close()

		output = io.StringIO()
		writer = csv.writer(output)
		writer.writerow([
				"Tarih",
				"Başlangıç Saati",
				"Bitiş Saati",
				"Fakülte",
				"Bölüm",
				"Ders",
				"Öğretim Üyesi",
				"Derslikler",
				"Sınav Türü",
		])

		for e in exams:
				writer.writerow([
						str(e["exam_date"]),
						e["start_time"].strftime("%H:%M") if e["start_time"] else "",
						e["end_time"].strftime("%H:%M") if e["end_time"] else "",
						e["faculty_name"],
						e["department_name"],
						e["course_name"],
						e["instructor_name"],
						e.get("classroom_names") or "",
						e["exam_type"],
				])

		response = make_response(output.getvalue())
		response.headers["Content-Type"] = "text/csv; charset=utf-8"
		response.headers["Content-Disposition"] = "attachment; filename=sinav_programi.csv"
		return response


@app.route("/bolum/course/add", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def add_course():
		user_id = session.get("user_id")
		name = request.form.get("name")
		instructor_id = request.form.get("instructor_id")
		# Yeni sistemde öğrenci sayısı formdan alınmaz; başlangıçta 0 ve otomatik güncellenir
		student_count = 0
		exam_duration = request.form.get("exam_duration") or "60"
		exam_type = request.form.get("exam_type") or "yazili"
		exam_exists = 1 if request.form.get("exam_exists") == "on" else 0
		special_notes = request.form.get("special_notes") or None

		if not name or not instructor_id:
				flash("Ders adı ve öğretim üyesi zorunludur.")
				return redirect(url_for("bolum_panel"))

		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		# Bölüm yetkilisinin bölümü
		cur.execute(
				"SELECT department_id FROM department_officials WHERE user_id=%s",
				(user_id,),
		)
		row = cur.fetchone()
		if not row:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
				return redirect(url_for("login"))

		department_id = row["department_id"]

		cur = conn.cursor()
		cur.execute(
				"""
				INSERT INTO courses
				(name, department_id, instructor_id, student_count, exam_duration, exam_type, exam_exists, special_notes)
				VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
				""",
				(name, department_id, instructor_id, student_count, exam_duration, exam_type, exam_exists, special_notes),
		)
		conn.commit()
		cur.close()
		conn.close()

		flash("Ders başarıyla eklendi.")
		return redirect(url_for("bolum_panel"))


@app.route("/bolum/course/delete/<int:course_id>", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def delete_course(course_id):
		conn = get_connection()
		cur = conn.cursor()
		cur.execute("DELETE FROM courses WHERE id=%s", (course_id,))
		conn.commit()
		cur.close()
		conn.close()

		flash("Ders silindi.")
		return redirect(url_for("bolum_panel"))


# ----------------------
# DERSLİK YÖNETİMİ (BÖLÜM YETKİLİSİ)
# ----------------------


@app.route("/bolum/classrooms")
@login_required(roles=["bolum_yetkilisi", "admin"])
def manage_classrooms():
		"""Eski HTML tabanlı derslik sayfası.

		Yeni React arayüzü JSON API kullanacağı için, bu route
		artık doğrudan JSON dönebilir veya ileride kaldırılabilir.
		Şimdilik basit bir JSON liste döndürüyoruz.
		"""
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		cur.execute("SELECT id, name, capacity, is_available, near_info FROM classrooms ORDER BY name")
		classrooms = cur.fetchall()
		cur.close()
		conn.close()
		return jsonify(classrooms)


@app.route("/bolum/classrooms/add", methods=["POST"])
@login_required(roles=["bolum_yetkilisi", "admin"])
def add_classroom():
		name = request.form.get("name")
		capacity = request.form.get("capacity") or 0
		is_available = 1 if request.form.get("is_available") == "on" else 0
		near_info = request.form.get("near_info") or None

		if not name:
				flash("Derslik adı zorunludur.")
				return redirect(url_for("manage_classrooms"))

		try:
				capacity = int(capacity)
		except ValueError:
				capacity = 0

		conn = get_connection()
		cur = conn.cursor()
		cur.execute(
				"INSERT INTO classrooms (name, capacity, is_available, near_info) VALUES (%s, %s, %s, %s)",
				(name, capacity, is_available, near_info),
		)
		conn.commit()
		cur.close()
		conn.close()
		# React tarafı JSON bekleyebilir; form post'u da hata almadan çalışsın diye
		if request.accept_mimetypes.best == "application/json" or request.is_json:
				return jsonify({"message": "Derslik eklendi."}), 201
		flash("Derslik eklendi.")
		return redirect(url_for("manage_classrooms"))


@app.route("/bolum/classrooms/delete/<int:classroom_id>", methods=["POST"])
@login_required(roles=["bolum_yetkilisi", "admin"])
def delete_classroom(classroom_id):
		conn = get_connection()
		cur = conn.cursor()
		cur.execute("DELETE FROM classrooms WHERE id=%s", (classroom_id,))
		conn.commit()
		cur.close()
		conn.close()
		if request.accept_mimetypes.best == "application/json" or request.is_json:
				return jsonify({"message": "Derslik silindi."})
		flash("Derslik silindi.")
		return redirect(url_for("manage_classrooms"))


@app.route("/api/classrooms", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi", "admin"])
def api_classrooms():
		"""Derslikler için JSON tabanlı listeleme/ekleme API'si."""
		if request.method == "GET":
				conn = get_connection()
				cur = conn.cursor(dictionary=True)
				cur.execute(
						"SELECT id, name, capacity, is_available, near_info FROM classrooms ORDER BY name"
				)
				rows = cur.fetchall()
				cur.close()
				conn.close()
				return jsonify(rows)

		# POST
		data = request.get_json(silent=True) or {}
		name = data.get("name")
		capacity = data.get("capacity") or 0
		is_available = 1 if data.get("is_available", True) else 0
		near_info = data.get("near_info") or None

		if not name:
				return jsonify({"message": "Derslik adı zorunludur."}), 400

		try:
				capacity = int(capacity)
		except (TypeError, ValueError):
				capacity = 0

		conn = get_connection()
		cur = conn.cursor()
		cur.execute(
				"INSERT INTO classrooms (name, capacity, is_available, near_info) VALUES (%s, %s, %s, %s)",
				(name, capacity, is_available, near_info),
		)
		conn.commit()
		new_id = cur.lastrowid
		cur.close()
		conn.close()
		return jsonify(
				{
						"id": new_id,
						"name": name,
						"capacity": capacity,
						"is_available": bool(is_available),
						"near_info": near_info,
				}
		), 201


@app.route("/api/classrooms/<int:classroom_id>", methods=["PUT", "DELETE"])
@login_required(roles=["bolum_yetkilisi", "admin"])
def api_classroom_detail(classroom_id):
		"""Derslik guncelleme / silme için JSON API."""
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		if request.method == "DELETE":
				cur.execute("DELETE FROM classrooms WHERE id=%s", (classroom_id,))
				conn.commit()
				cur.close()
				conn.close()
				return jsonify({"message": "Derslik silindi."})

		# PUT - update
		data = request.get_json(silent=True) or {}
		name = data.get("name")
		capacity = data.get("capacity") or 0
		is_available = 1 if data.get("is_available", True) else 0
		near_info = data.get("near_info") or None

		if not name:
				cur.close()
				conn.close()
				return jsonify({"message": "Derslik adı zorunludur."}), 400

		try:
				capacity = int(capacity)
		except (TypeError, ValueError):
				capacity = 0

		cur.execute(
				"UPDATE classrooms SET name=%s, capacity=%s, is_available=%s, near_info=%s WHERE id=%s",
				(name, capacity, is_available, near_info, classroom_id),
		)
		conn.commit()
		cur.close()
		conn.close()
		return jsonify(
				{
						"id": classroom_id,
						"name": name,
						"capacity": capacity,
						"is_available": bool(is_available),
						"near_info": near_info,
				}
		)


# ----------------------
# JSON API: FAKÜLTE / BÖLÜM YÖNETİMİ
# ----------------------


@app.route("/api/admin/faculties", methods=["GET", "POST"])
@login_required(roles=["admin"])
def api_admin_faculties():
	"""Fakülte listeleme ve ekleme."""
	if request.method == "GET":
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		cur.execute("SELECT id, name FROM faculties ORDER BY name")
		rows = cur.fetchall()
		cur.close()
		conn.close()
		return jsonify(rows)

	# POST
	data = request.get_json(silent=True) or {}
	name = data.get("name")
	if not name:
		return jsonify({"message": "Fakülte adı zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute("INSERT INTO faculties (name) VALUES (%s)", (name,))
	conn.commit()
	new_id = cur.lastrowid
	cur.close()
	conn.close()
	return jsonify({"message": "Fakülte eklendi.", "id": new_id, "name": name}), 201


@app.route("/api/admin/faculties/<int:faculty_id>", methods=["PUT", "DELETE"])
@login_required(roles=["admin"])
def api_admin_faculty_detail(faculty_id):
	"""Tek bir fakültenin adını güncelle veya fakülteyi sil."""
	if request.method == "DELETE":
		conn = get_connection()
		cur = conn.cursor()
		cur.execute("DELETE FROM faculties WHERE id=%s", (faculty_id,))
		conn.commit()
		cur.close()
		conn.close()
		return jsonify({"message": "Fakülte silindi."})

	data = request.get_json(silent=True) or {}
	name = data.get("name")
	if not name:
		return jsonify({"message": "Fakülte adı zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute("UPDATE faculties SET name=%s WHERE id=%s", (name, faculty_id))
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Fakülte güncellendi.", "id": faculty_id, "name": name})


@app.route("/api/admin/departments", methods=["GET", "POST"])
@login_required(roles=["admin"])
def api_admin_departments():
	"""Bölüm listeleme ve ekleme."""
	if request.method == "GET":
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		cur.execute(
			"""
			SELECT d.id, d.name AS department_name, d.faculty_id, f.name AS faculty_name,
			       u.username AS official_username
			FROM departments d
			JOIN faculties f ON d.faculty_id = f.id
			LEFT JOIN department_officials dof ON dof.department_id = d.id
			LEFT JOIN users u ON dof.user_id = u.id
			ORDER BY f.name, d.name
			"""
		)
		rows = cur.fetchall()
		cur.close()
		conn.close()
		return jsonify(rows)

	# POST
	data = request.get_json(silent=True) or {}
	name = data.get("name")
	faculty_id = data.get("faculty_id")
	if not name or not faculty_id:
		return jsonify({"message": "Bölüm adı ve fakülte zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute(
		"INSERT INTO departments (faculty_id, name) VALUES (%s, %s)",
		(faculty_id, name),
	)
	conn.commit()
	new_id = cur.lastrowid
	cur.close()
	conn.close()
	return jsonify({"id": new_id, "name": name, "faculty_id": faculty_id}), 201


@app.route("/api/admin/departments/<int:department_id>", methods=["PUT", "DELETE"])
@login_required(roles=["admin"])
def api_admin_department_detail(department_id):
	"""Tek bir bölümün adını/fakültesini güncelle veya bölümü sil."""
	if request.method == "DELETE":
		conn = get_connection()
		cur = conn.cursor()
		cur.execute("DELETE FROM departments WHERE id=%s", (department_id,))
		conn.commit()
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm silindi."})

	data = request.get_json(silent=True) or {}
	name = data.get("name")
	faculty_id = data.get("faculty_id")
	if not name or not faculty_id:
		return jsonify({"message": "Bölüm adı ve fakülte zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute(
		"UPDATE departments SET name=%s, faculty_id=%s WHERE id=%s",
		(name, faculty_id, department_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Bölüm güncellendi.", "id": department_id, "name": name, "faculty_id": faculty_id})


@app.route("/api/admin/department_officials", methods=["GET", "POST"])
@app.route("/api/admin/officials", methods=["GET", "POST"])
@login_required(roles=["admin"])
def api_admin_department_officials():
	"""Bölüm yetkilisi atamaları."""
	if request.method == "GET":
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		
		# Bölüm Başkanı rolündeki kullanıcıları listele
		cur.execute(
			"SELECT id, username, full_name FROM users WHERE role='bolum_yetkilisi' ORDER BY full_name, username"
		)
		users = cur.fetchall()
		
		# Mevcut atamaları da getir (officials listesi için)
		cur.execute(
			"""
			SELECT dof.id, d.name, d.faculty_id, f.name AS faculty_name,
			       u.full_name AS user_name
			FROM department_officials dof
			JOIN departments d ON dof.department_id = d.id
			JOIN faculties f ON d.faculty_id = f.id
			LEFT JOIN users u ON dof.user_id = u.id
			ORDER BY f.name, d.name
			"""
		)
		officials = cur.fetchall()
		
		cur.close()
		conn.close()
		return jsonify({"users": users, "officials": officials})

	# POST: Bölüm yetkilisi ata
	data = request.get_json(silent=True) or {}
	department_id = data.get("department_id")
	user_id = data.get("user_id")
	if not department_id or not user_id:
		return jsonify({"message": "Bölüm ve kullanıcı seçilmelidir."}), 400

	conn = get_connection()
	cur = conn.cursor()
	# Önce mevcut atamayı sil
	cur.execute("DELETE FROM department_officials WHERE department_id=%s", (department_id,))
	# Yeni atamayı ekle
	cur.execute(
		"INSERT INTO department_officials (user_id, department_id) VALUES (%s, %s)",
		(user_id, department_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Bölüm yetkilisi ataması güncellendi."})


@app.route("/api/admin/users", methods=["POST"])
@login_required(roles=["admin"])
def api_admin_create_user():
	"""Admin paneli: Yeni kullanıcı oluştur."""
	data = request.get_json(silent=True) or {}
	username = data.get("username", "").strip()
	password = data.get("password", "").strip()
	full_name = data.get("full_name", "").strip()
	department_id = data.get("department_id")
	role = data.get("role", "").strip()
	
	# Bölüm yetkilisi için department_id gerekmez, diğerleri için gerekli
	if not username or not password or not full_name or not role:
		return jsonify({"message": "Kullanıcı adı, şifre, ad soyad ve rol zorunludur."}), 400
	
	if role in ["ogretim_uyesi", "ogrenci"] and not department_id:
		return jsonify({"message": "Öğretim üyesi ve öğrenci için bölüm seçimi zorunludur."}), 400
	
	if role not in ["bolum_yetkilisi", "ogretim_uyesi", "ogrenci"]:
		return jsonify({"message": "Geçersiz rol."}), 400

	conn = get_connection()
	cur = conn.cursor()
	
	try:
		# 1. Kullanıcı adının mevcut olup olmadığını kontrol et
		cur.execute("SELECT id FROM users WHERE username=%s", (username,))
		if cur.fetchone():
			cur.close()
			conn.close()
			return jsonify({"message": "Bu kullanıcı adı zaten kullanılıyor."}), 400
		
		# 2. Yeni kullanıcı oluştur
		cur.execute(
			"INSERT INTO users (username, password, role, full_name) VALUES (%s, %s, %s, %s)",
			(username, password, role, full_name),
		)
		user_id = cur.lastrowid
		
		# 3. Role göre ek tablolara kayıt ekle
		# Bölüm yetkilisi için department_officials'a ekleme yapılmaz, sadece users'a eklenir
		# Admin bölüm ataması yaptığında department_officials'a eklenecek
		if role == "ogretim_uyesi":
			# Seçilen bölüme ata
			cur.execute(
				"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
				(user_id, department_id, full_name),
			)
		elif role == "ogrenci":
			# Seçilen bölüme ata
			cur.execute(
				"INSERT INTO students (user_id, department_id, full_name) VALUES (%s, %s, %s)",
				(user_id, department_id, full_name),
			)
		
		conn.commit()
		cur.close()
		conn.close()
		
		role_names = {
			"bolum_yetkilisi": "Bölüm Yetkilisi",
			"ogretim_uyesi": "Öğretim Üyesi",
			"ogrenci": "Öğrenci"
		}
		return jsonify({"message": f"{role_names[role]} başarıyla oluşturuldu."})
	except mysql.connector.Error as e:
		conn.rollback()
		cur.close()
		conn.close()
		return jsonify({"message": f"Hata: {str(e)}"}), 500


# Kullanıcı Listeleri API (Bölüm Yetkilileri, Öğretim Üyeleri, Öğrenciler)
@app.route("/api/admin/user-tables")
@login_required(roles=["admin"])
def api_admin_user_tables():
	conn = get_connection()
	cur = conn.cursor(dictionary=True)
	# Bölüm yetkilileri
	cur.execute(
		"""
		SELECT dof.id, u.full_name, u.username, d.name AS department
		FROM department_officials dof
		JOIN users u ON dof.user_id = u.id
		JOIN departments d ON dof.department_id = d.id
		"""
	)
	officials = cur.fetchall()
	# Öğretim üyeleri
	cur.execute(
		"""
		SELECT i.id, i.full_name, u.username, d.name AS department
		FROM instructors i
		JOIN departments d ON i.department_id = d.id
		JOIN users u ON i.user_id = u.id
		"""
	)
	instructors = cur.fetchall()
	# Öğrenciler
	cur.execute(
		"""
		SELECT s.id, s.full_name, u.username, d.name AS department
		FROM students s
		JOIN departments d ON s.department_id = d.id
		JOIN users u ON s.user_id = u.id
		"""
	)
	students = cur.fetchall()
	cur.close()
	conn.close()
	return jsonify(
		{
			"officials": officials,
			"instructors": instructors,
			"students": students,
		}
	)


@app.route("/api/admin/instructors/<int:instructor_id>", methods=["PUT", "DELETE"])
@login_required(roles=["admin"])
def api_admin_update_instructor(instructor_id):
	"""Admin: Öğretim üyesi güncelleme veya silme."""
	if request.method == "DELETE":
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		cur.execute("SELECT user_id FROM instructors WHERE id=%s", (instructor_id,))
		row = cur.fetchone()
		if not row:
			cur.close()
			conn.close()
			return jsonify({"message": "Kayıt bulunamadı."}), 404
		user_id = row["user_id"]
		cur.close()
		cur = conn.cursor()
		# Kullanıcıyı silmek, ilgili instructor ve ilişkili kayıtları da kaldırır (ON DELETE CASCADE)
		cur.execute("DELETE FROM users WHERE id=%s", (user_id,))
		conn.commit()
		cur.close()
		conn.close()
		return jsonify({"message": "Öğretim üyesi ve ilişkili kullanıcı silindi."})

	data = request.get_json(silent=True) or {}
	full_name = (data.get("full_name") or "").strip()
	department_id = data.get("department_id")
	if not full_name or not department_id:
		return jsonify({"message": "Ad soyad ve bölüm zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute(
		"UPDATE instructors SET full_name=%s, department_id=%s WHERE id=%s",
		(full_name, department_id, instructor_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Öğretim üyesi güncellendi."})


@app.route("/api/admin/students/<int:student_id>", methods=["PUT", "DELETE"])
@login_required(roles=["admin"])
def api_admin_update_student(student_id):
	"""Admin: Öğrenci güncelleme veya silme."""
	if request.method == "DELETE":
		conn = get_connection()
		cur = conn.cursor(dictionary=True)
		cur.execute("SELECT user_id FROM students WHERE id=%s", (student_id,))
		row = cur.fetchone()
		if not row:
			cur.close()
			conn.close()
			return jsonify({"message": "Kayıt bulunamadı."}), 404
		user_id = row["user_id"]
		cur.close()
		cur = conn.cursor()
		cur.execute("DELETE FROM users WHERE id=%s", (user_id,))
		conn.commit()
		cur.close()
		conn.close()
		return jsonify({"message": "Öğrenci ve ilişkili kullanıcı silindi."})

	data = request.get_json(silent=True) or {}
	full_name = (data.get("full_name") or "").strip()
	department_id = data.get("department_id")
	if not full_name or not department_id:
		return jsonify({"message": "Ad soyad ve bölüm zorunludur."}), 400

	conn = get_connection()
	cur = conn.cursor()
	cur.execute(
		"UPDATE students SET full_name=%s, department_id=%s WHERE id=%s",
		(full_name, department_id, student_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Öğrenci güncellendi."})


@app.route("/api/admin/officials/<int:official_id>", methods=["PUT", "DELETE"])
@login_required(roles=["admin"])
def api_admin_update_official(official_id):
	"""Admin: Bölüm yetkilisi güncelleme veya silme."""
	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# İlgili kullanıcıyı bul
	cur.execute(
		"SELECT user_id FROM department_officials WHERE id=%s",
		(official_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Kayıt bulunamadı."}), 404

	user_id = row["user_id"]

	if request.method == "DELETE":
		cur.close()
		cur = conn.cursor()
		# Kullanıcıyı sil, bölüm yetkilisi kaydı da ON DELETE CASCADE ile silinir
		cur.execute("DELETE FROM users WHERE id=%s", (user_id,))
		conn.commit()
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi ve ilişkili kullanıcı silindi."})

	data = request.get_json(silent=True) or {}
	full_name = (data.get("full_name") or "").strip()  # burada username olarak tutuluyor
	department_id = data.get("department_id")
	if not full_name or not department_id:
		cur.close()
		conn.close()
		return jsonify({"message": "Ad soyad/kullanıcı adı ve bölüm zorunludur."}), 400

	cur.close()
	cur = conn.cursor()
	try:
		# Kullanıcının ad soyad bilgisini güncelle (username değil, full_name)
		cur.execute("UPDATE users SET full_name=%s WHERE id=%s", (full_name, user_id))
		# Bölüm yetkilisinin bölümünü güncelle
		cur.execute(
			"UPDATE department_officials SET department_id=%s WHERE id=%s",
			(department_id, official_id),
		)
		conn.commit()
	except mysql.connector.Error as e:
		conn.rollback()
		cur.close()
		conn.close()
		return jsonify({"message": f"Hata: {str(e)}"}), 500

	cur.close()
	conn.close()
	return jsonify({"message": "Bölüm yetkilisi güncellendi."})


# Bölüm Yetkilisi: Öğretim Üyesi / Öğrenci Kullanıcı Oluşturma
@app.route("/api/bolum/users", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_create_user():
	"""Bölüm yetkilisi paneli: Kendi bölümü için öğretim üyesi veya öğrenci kullanıcı oluştur."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	data = request.get_json(silent=True) or {}
	username = (data.get("username") or "").strip()
	password = (data.get("password") or "").strip()
	full_name = (data.get("full_name") or "").strip()
	role = (data.get("role") or "").strip()

	if not username or not password or not full_name or not role:
		cur.close()
		conn.close()
		return jsonify({"message": "Kullanıcı adı, şifre, ad soyad ve rol zorunludur."}), 400

	if role not in ["ogretim_uyesi", "ogrenci"]:
		cur.close()
		conn.close()
		return jsonify({"message": "Bu panelden sadece öğretim üyesi veya öğrenci oluşturabilirsiniz."}), 400

	# Kullanıcı adının benzersiz olduğunu kontrol et
	cur.execute("SELECT id FROM users WHERE username=%s", (username,))
	if cur.fetchone():
		cur.close()
		conn.close()
		return jsonify({"message": "Bu kullanıcı adı zaten kullanılıyor."}), 400

	# Yeni kullanıcıyı ve bağlı kaydı oluştur
	cur_write = conn.cursor()
	try:
		cur_write.execute(
			"INSERT INTO users (username, password, role, full_name) VALUES (%s, %s, %s, %s)",
			(username, password, role, full_name),
		)
		user_new_id = cur_write.lastrowid

		if role == "ogretim_uyesi":
			# Öğretim üyesi kaydı ve tüm günler için varsayılan müsaitlik
			cur_write.execute(
				"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
				(user_new_id, department_id, full_name),
			)
			instructor_id = cur_write.lastrowid
			for day_name in TURKISH_WEEKDAYS:
				cur_write.execute(
					"""
					INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
					VALUES (%s, %s, %s, %s)
					""",
					(instructor_id, day_name, "00:00:00", "23:59:59"),
				)
		elif role == "ogrenci":
			cur_write.execute(
				"INSERT INTO students (user_id, department_id, full_name) VALUES (%s, %s, %s)",
				(user_new_id, department_id, full_name),
			)

		conn.commit()
	finally:
		cur_write.close()
		cur.close()
		conn.close()

	role_names = {"ogretim_uyesi": "Öğretim Üyesi", "ogrenci": "Öğrenci"}
	return jsonify({"message": f"{role_names[role]} başarıyla oluşturuldu."})


@app.route("/api/bolum/users/import", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_import_users():
	"""Bölüm yetkilisi paneli: Excel'den kullanıcı (öğretim üyesi / öğrenci) içe aktar.

	Beklenen Excel şablonu (ilk satır başlık):
	- username
	- password
	- full_name
	- role ("ogretim_uyesi" veya "ogrenci")
	- course_ids (opsiyonel, sadece öğrenciler için; örn: "8,9" veya "8, 9, 10")

	Her satırda role="ogrenci" ise ve course_ids doluysa, ilgili öğrencinin
	student_courses kayıtları da oluşturulur.
	"""

	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	upload = request.files.get("file")
	if not upload:
		cur.close()
		conn.close()
		return jsonify({"message": "Dosya bulunamadı."}), 400

	try:
		# Dosyayı belleğe al ve openpyxl ile oku
		file_bytes = upload.read()
		if not file_bytes:
			cur.close()
			conn.close()
			return jsonify({"message": "Boş dosya yüklendi."}), 400

		wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
		ws = wb.active
	except Exception as e:
		cur.close()
		conn.close()
		return jsonify({"message": f"Excel dosyası okunamadı: {str(e)}"}), 400

	# Başlık satırını oku
	headers = {}
	first_row = True
	for row_values in ws.iter_rows(values_only=True):
		if first_row:
			for idx, val in enumerate(row_values or []):
				name = str(val or "").strip().lower()
				if name:
					headers[name] = idx
			first_row = False
			break

	required_cols = ["username", "password", "full_name", "role"]
	missing = [c for c in required_cols if c not in headers]
	if missing:
		cur.close()
		conn.close()
		return jsonify({"message": "Excel başlıklarında eksik alanlar var: " + ", ".join(missing)}), 400

	# course_ids için desteklenen başlık isimleri
	course_header = None
	for cname in ["course_ids", "courses", "dersler", "ders_idler"]:
		if cname in headers:
			course_header = cname
			break

	created_count = 0
	updated_enroll_count = 0
	errors = []

	cur_write = conn.cursor()

	# Kalan satırları işle
	row_index = 1
	for row_values in ws.iter_rows(min_row=2, values_only=True):
		row_index += 1
		if not row_values or all(v is None or str(v).strip() == "" for v in row_values):
			continue

		def _get(col_name):
			idx = headers.get(col_name)
			if idx is None or idx >= len(row_values):
				return ""
			val = row_values[idx]
			return str(val).strip() if val is not None else ""

		username = _get("username")
		password = _get("password")
		full_name = _get("full_name")
		role = _get("role").lower()
		course_ids_raw = _get(course_header) if course_header else ""

		if not username or not password or not full_name or not role:
			# Zorunlu alanlar eksikse bu satırı atla
			continue

		if role not in ("ogretim_uyesi", "ogrenci"):
			# Geçersiz rol, satırı atla
			continue

		row_created = 0
		row_enroll = 0
		try:
			# Kullanıcı zaten var mı?
			cur.execute("SELECT id, role FROM users WHERE username=%s", (username,))
			user_row = cur.fetchone()

			# Eğer bu username daha önce eklenmişse bu satırı tamamen atla
			if user_row:
				continue
			else:
				# Yeni kullanıcı oluştur
				cur_write.execute(
					"INSERT INTO users (username, password, role, full_name) VALUES (%s, %s, %s, %s)",
					(username, password, role, full_name),
				)
				user_new_id = cur_write.lastrowid
				row_created += 1

			student_id = None
			if role == "ogrenci":
				# Öğrenci kaydı var mı?
				cur.execute(
					"SELECT id FROM students WHERE user_id=%s AND department_id=%s",
					(user_new_id, department_id),
				)
				stu = cur.fetchone()
				if stu:
					student_id = stu["id"]
				else:
					cur_write.execute(
						"INSERT INTO students (user_id, department_id, full_name) VALUES (%s, %s, %s)",
						(user_new_id, department_id, full_name),
					)
					student_id = cur_write.lastrowid

				# Bu satır için ders atamaları
				if course_ids_raw:
					# Önce mevcut ders kayıtlarını sil (yeniden oluşturma mantığı)
					cur_write.execute("DELETE FROM student_courses WHERE student_id=%s", (student_id,))

					for part in course_ids_raw.replace(";", ",").split(","):
						cid_str = part.strip()
						if not cid_str:
							continue
						try:
							cid = int(cid_str)
						except ValueError:
							continue

						# İlgili ders bu bölüme ait mi?
						cur.execute(
							"SELECT id FROM courses WHERE id=%s AND department_id=%s",
							(cid, department_id),
						)
						course_row = cur.fetchone()
						if not course_row:
							continue

						# Aynı kayıt zaten var mı kontrol et (tekrarı engelle)
						cur.execute(
							"SELECT id FROM student_courses WHERE student_id=%s AND course_id=%s",
							(student_id, cid),
						)
						if cur.fetchone():
							continue

						cur_write.execute(
							"INSERT INTO student_courses (student_id, course_id) VALUES (%s, %s)",
							(student_id, cid),
						)
						row_enroll += 1
			elif role == "ogretim_uyesi":
				# Öğretim üyesi kaydı var mı? Yoksa oluştur ve tüm günleri müsait yap
				cur.execute(
					"SELECT id FROM instructors WHERE user_id=%s AND department_id=%s",
					(user_new_id, department_id),
				)
				inst = cur.fetchone()
				if not inst:
					cur_write.execute(
						"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
						(user_new_id, department_id, full_name),
					)
					instructor_id = cur_write.lastrowid
					for day_name in TURKISH_WEEKDAYS:
						cur_write.execute(
							"""
							INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
							VALUES (%s, %s, %s, %s)
							""",
							(instructor_id, day_name, "00:00:00", "23:59:59"),
						)

			# Satır başarılıysa commit edip sayaçlara ekle
			conn.commit()
			created_count += row_created
			updated_enroll_count += row_enroll

		except Exception as e:  # Satır bazlı hata yakala, devam et
			conn.rollback()
			errors.append(f"Satır {row_index}: {str(e)}")

	# Tüm satırlar işlendi
	cur_write.close()
	cur.close()
	conn.close()

	msg = f"{created_count} kullanıcı oluşturuldu. {updated_enroll_count} ders kaydı güncellendi."
	if errors:
		msg += f" Hatalı satırlar atlandı: {len(errors)}."
	return jsonify({"message": msg, "errors": errors})


@app.route("/api/bolum/users/<int:edit_user_id>", methods=["PUT"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_update_user(edit_user_id):
	"""Bölüm yetkilisi: kendi bölümündeki öğretim üyesi / öğrencinin kullanıcı bilgilerini güncelle."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
			cur.close()
			conn.close()
			return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	data = request.get_json(silent=True) or {}
	new_username = (data.get("username") or "").strip()
	new_password = (data.get("password") or "").strip()
	new_full_name = (data.get("full_name") or "").strip()
	new_role = (data.get("role") or "").strip()

	if not new_username or not new_full_name or not new_role:
			cur.close()
			conn.close()
			return jsonify({"message": "Kullanıcı adı, ad soyad ve rol zorunludur."}), 400

	if new_role not in ["ogretim_uyesi", "ogrenci"]:
			cur.close()
			conn.close()
			return jsonify({"message": "Geçersiz rol."}), 400

	# Kullanıcının bu bölümde olup olmadığını ve mevcut rolünü kontrol et
	cur.execute(
		"""
		SELECT u.id AS user_id, u.username, u.role,
		       i.id AS instructor_id, i.department_id AS inst_dept,
		       s.id AS student_id, s.department_id AS stu_dept
		FROM users u
		LEFT JOIN instructors i ON i.user_id = u.id
		LEFT JOIN students s ON s.user_id = u.id
		WHERE u.id=%s
		""",
		(edit_user_id,),
	)
	user_row = cur.fetchone()
	if not user_row:
			cur.close()
			conn.close()
			return jsonify({"message": "Kullanıcı bulunamadı."}), 404

	old_role = user_row["role"]
	inst_id = user_row["instructor_id"]
	inst_dept = user_row["inst_dept"]
	stu_id = user_row["student_id"]
	stu_dept = user_row["stu_dept"]

	# Bu kullanıcı bölüm yetkilisinin bölümüne bağlı mı?
	if old_role == "ogretim_uyesi" and (inst_dept != department_id):
			cur.close()
			conn.close()
			return jsonify({"message": "Bu öğretim üyesi bu bölüme ait değil."}), 403
	if old_role == "ogrenci" and (stu_dept != department_id):
			cur.close()
			conn.close()
			return jsonify({"message": "Bu öğrenci bu bölüme ait değil."}), 403

	# Kullanıcı adı benzersiz mi? (kendisi hariç)
	cur.execute("SELECT id FROM users WHERE username=%s AND id<>%s", (new_username, edit_user_id))
	if cur.fetchone():
			cur.close()
			conn.close()
			return jsonify({"message": "Bu kullanıcı adı zaten kullanılıyor."}), 400

	cur_write = conn.cursor()
	try:
			# users tablosunu güncelle (full_name dahil)
			if new_password:
					cur_write.execute(
						"UPDATE users SET username=%s, password=%s, role=%s, full_name=%s WHERE id=%s",
						(new_username, new_password, new_role, new_full_name, edit_user_id),
					)
			else:
					cur_write.execute(
						"UPDATE users SET username=%s, role=%s, full_name=%s WHERE id=%s",
						(new_username, new_role, new_full_name, edit_user_id),
					)

			# Rol değişikliğine göre instructors / students tablolarını güncelle
			if old_role == "ogretim_uyesi" and new_role == "ogretim_uyesi":
					cur_write.execute(
						"UPDATE instructors SET full_name=%s WHERE id=%s AND department_id=%s",
						(new_full_name, inst_id, department_id),
					)
			elif old_role == "ogrenci" and new_role == "ogrenci":
					cur_write.execute(
						"UPDATE students SET full_name=%s WHERE id=%s AND department_id=%s",
						(new_full_name, stu_id, department_id),
					)
			elif old_role == "ogretim_uyesi" and new_role == "ogrenci":
					# Instructors kaydını sil, students'e ekle
					cur_write.execute(
						"DELETE FROM instructors WHERE id=%s AND department_id=%s",
						(inst_id, department_id),
					)
					cur_write.execute(
						"INSERT INTO students (user_id, department_id, full_name) VALUES (%s, %s, %s)",
						(edit_user_id, department_id, new_full_name),
					)
			elif old_role == "ogrenci" and new_role == "ogretim_uyesi":
					# Students kaydını sil, instructors'a ekle
					cur_write.execute(
						"DELETE FROM students WHERE id=%s AND department_id=%s",
						(stu_id, department_id),
					)
					cur_write.execute(
						"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
						(edit_user_id, department_id, new_full_name),
					)

			conn.commit()
	finally:
			cur_write.close()
			cur.close()
			conn.close()

	return jsonify({"message": "Kullanıcı güncellendi."})


# ----------------------
# JSON API: DERS YÖNETİMİ (BÖLÜM YETKİLİSİ)
# ----------------------


@app.route("/api/bolum/courses", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_courses():
	"""Bölüm yetkilisinin kendi bölümündeki dersler."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "GET":
		# Dersler
		cur.execute(
			"""
			SELECT c.id, c.name, c.student_count, c.exam_duration, c.exam_type,
			       c.exam_exists, c.special_notes,
			       d.name AS department_name,
			       i.full_name AS instructor_name, i.id AS instructor_id
			FROM courses c
			JOIN departments d ON c.department_id = d.id
			JOIN instructors i ON c.instructor_id = i.id
			WHERE c.department_id = %s
			ORDER BY c.id DESC
			""",
			(department_id,),
		)
		courses = cur.fetchall()
		
		# Öğretim üyeleri
		cur.execute(
			"""
			SELECT i.id, i.full_name, i.user_id
			FROM instructors i
			WHERE i.department_id = %s
			ORDER BY i.full_name
			""",
			(department_id,),
		)
		instructors = cur.fetchall()
		
		cur.close()
		conn.close()
		return jsonify({"courses": courses, "instructors": instructors})

	# POST
	data = request.get_json(silent=True) or {}
	name = data.get("name")
	instructor_id = data.get("instructor_id")
	exam_duration = data.get("exam_duration", "60")
	exam_type = data.get("exam_type", "yazili")
	exam_exists = 1 if data.get("exam_exists", True) else 0
	special_notes = data.get("special_notes") or None

	if not name or not instructor_id:
		cur.close()
		conn.close()
		return jsonify({"message": "Ders adı ve öğretim üyesi zorunludur."}), 400

	cur_insert = conn.cursor()
	cur_insert.execute(
		"""
		INSERT INTO courses
		(name, department_id, instructor_id, exam_duration, exam_type, exam_exists, special_notes)
		VALUES (%s, %s, %s, %s, %s, %s, %s)
		""",
		(name, department_id, instructor_id, exam_duration, exam_type, exam_exists, special_notes),
	)
	conn.commit()
	new_id = cur_insert.lastrowid
	cur_insert.close()
	cur.close()
	conn.close()
	return jsonify({"id": new_id, "name": name, "message": "Ders eklendi."}), 201


@app.route("/api/bolum/courses/<int:course_id>", methods=["PUT", "DELETE"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_course_detail(course_id):
	"""Ders güncelleme ve silme."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "DELETE":
		cur_del = conn.cursor()
		cur_del.execute("DELETE FROM courses WHERE id=%s AND department_id=%s", (course_id, department_id))
		conn.commit()
		cur_del.close()
		cur.close()
		conn.close()
		return jsonify({"message": "Ders silindi."})

	# PUT
	data = request.get_json(silent=True) or {}
	name = data.get("name")
	instructor_id = data.get("instructor_id")
	exam_duration = data.get("exam_duration", "60")
	exam_type = data.get("exam_type", "yazili")
	exam_exists = 1 if data.get("exam_exists", True) else 0
	special_notes = data.get("special_notes") or None

	if not name or not instructor_id:
		cur.close()
		conn.close()
		return jsonify({"message": "Ders adı ve öğretim üyesi zorunludur."}), 400

	cur_upd = conn.cursor()
	cur_upd.execute(
		"""
		UPDATE courses
		SET name=%s, instructor_id=%s, exam_duration=%s,
		    exam_type=%s, exam_exists=%s, special_notes=%s
		WHERE id=%s AND department_id=%s
		""",
		(name, instructor_id, exam_duration, exam_type, exam_exists, special_notes, course_id, department_id),
	)
	conn.commit()
	cur_upd.close()
	cur.close()
	conn.close()
	return jsonify({"message": "Ders güncellendi."})


@app.route("/api/bolum/instructors", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_instructors():
	"""Bölüm yetkilisinin kendi bölümündeki öğretim üyeleri."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "GET":
			# Mevcut öğretim üyeleri
			cur.execute(
				"""
				SELECT i.id, i.full_name, u.username, i.user_id
				FROM instructors i
				JOIN users u ON i.user_id = u.id
				WHERE i.department_id = %s
				ORDER BY i.full_name
				""",
				(department_id,),
			)
			instructors = cur.fetchall()

			# Bölüme ait öğrenciler
			cur.execute(
				"""
				SELECT s.id, s.full_name, u.username, s.user_id
				FROM students s
				JOIN users u ON s.user_id = u.id
				WHERE s.department_id = %s
				ORDER BY s.full_name
				""",
				(department_id,),
			)
			students = cur.fetchall()

			# Henüz atanmamış öğretim üyesi kullanıcıları (eski fonksiyonaliteyi koru)
			cur.execute(
				"""
				SELECT u.id, u.username
				FROM users u
				WHERE u.role = 'ogretim_uyesi'
				AND NOT EXISTS (SELECT 1 FROM instructors i WHERE i.user_id = u.id)
				ORDER BY u.username
				"""
			)
			available_users = cur.fetchall()
			cur.close()
			conn.close()
			return jsonify({"instructors": instructors, "students": students, "available_users": available_users})

	# POST
	data = request.get_json(silent=True) or {}
	selected_user_id = data.get("user_id")
	full_name = data.get("full_name")

	if not selected_user_id or not full_name:
		cur.close()
		conn.close()
		return jsonify({"message": "Kullanıcı ve ad-soyad zorunludur."}), 400

	# Seçilen kullanıcının gerçekten öğretim üyesi rolüne sahip olduğunu doğrula
	cur.execute("SELECT role FROM users WHERE id=%s", (selected_user_id,))
	user_row = cur.fetchone()
	if not user_row or user_row["role"] != "ogretim_uyesi":
		cur.close()
		conn.close()
		return jsonify({"message": "Seçilen kullanıcı geçerli bir öğretim üyesi değildir."}), 400

	# Bu kullanıcı için zaten instructor kaydı var mı?
	cur.execute("SELECT id FROM instructors WHERE user_id=%s", (selected_user_id,))
	if cur.fetchone() is not None:
		cur.close()
		conn.close()
		return jsonify({"message": "Bu kullanıcı zaten bir öğretim üyesi olarak tanımlı."}), 400

	cur_insert = conn.cursor()
	cur_insert.execute(
		"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
		(selected_user_id, department_id, full_name),
	)
	new_id = cur_insert.lastrowid
	# Yeni öğretim üyesi için tüm günleri varsayılan olarak çalışılabilir yap
	for day_name in TURKISH_WEEKDAYS:
		cur_insert.execute(
			"""
			INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
			VALUES (%s, %s, %s, %s)
			""",
			(new_id, day_name, "00:00:00", "23:59:59"),
		)
	conn.commit()
	cur_insert.close()
	cur.close()
	conn.close()
	return jsonify({"id": new_id, "message": "Öğretim üyesi eklendi."}), 201


@app.route("/api/bolum/users-list", methods=["GET"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_users_list():
	"""Bölüm yetkilisi: öğretim üyeleri, öğrenciler ve ders kayıt bilgilerini getir."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	# Öğretim üyeleri
	cur.execute(
		"""
		SELECT i.id, i.full_name, u.username, i.user_id
		FROM instructors i
		JOIN users u ON i.user_id = u.id
		WHERE i.department_id = %s
		ORDER BY i.full_name
		""",
		(department_id,),
	)
	instructors = cur.fetchall()

	# Öğrenciler
	cur.execute(
		"""
		SELECT s.id, s.full_name, u.username, s.user_id
		FROM students s
		JOIN users u ON s.user_id = u.id
		WHERE s.department_id = %s
		ORDER BY s.full_name
		""",
		(department_id,),
	)
	students = cur.fetchall()

	# Dersler
	cur.execute(
		"""
		SELECT c.id, c.name
		FROM courses c
		WHERE c.department_id = %s AND c.exam_exists = 1
		ORDER BY c.name
		""",
		(department_id,),
	)
	courses = cur.fetchall()

	# Bölümün fakültesini bul
	cur.execute("SELECT faculty_id FROM departments WHERE id=%s", (department_id,))
	row_fac = cur.fetchone()
	faculty_other_courses = []
	if row_fac and row_fac.get("faculty_id") is not None:
		faculty_id = row_fac["faculty_id"]
		# Aynı fakültedeki diğer bölümlerin sınavı olan dersleri getir
		cur.execute(
			"""
			SELECT c.id, c.name, d.name AS department_name
			FROM courses c
			JOIN departments d ON d.id = c.department_id
			WHERE d.faculty_id = %s
			  AND c.department_id <> %s
			  AND c.exam_exists = 1
			ORDER BY d.name, c.name
			""",
			(faculty_id, department_id),
		)
		faculty_other_courses = cur.fetchall()

	# Öğrenci -> ders id listesi haritası
	cur.execute(
		"""
		SELECT sc.student_id, sc.course_id
		FROM student_courses sc
		JOIN students s ON sc.student_id = s.id
		WHERE s.department_id = %s
		""",
		(department_id,),
	)
	rows_sc = cur.fetchall()
	student_course_map = {}
	for r in rows_sc:
		student_course_map.setdefault(r["student_id"], []).append(r["course_id"])

	cur.close()
	conn.close()
	return jsonify({
		"instructors": instructors,
		"students": students,
		"courses": courses,
		"faculty_other_courses": faculty_other_courses,
		"student_course_map": student_course_map
	})


@app.route("/api/bolum/student-courses", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_student_courses():
	"""Bölüm yetkilisi: öğrencilerin ders kayıtlarını gör/güncelle."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
			cur.close()
			conn.close()
			return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "GET":
			# İlgili bölümdeki öğrenciler ve dersleri
			cur.execute(
				"""
				SELECT s.id, s.full_name, u.username
				FROM students s
				JOIN users u ON s.user_id = u.id
				WHERE s.department_id = %s
				ORDER BY s.full_name
				""",
				(department_id,),
			)
			students = cur.fetchall()

			cur.execute(
				"""
				SELECT c.id, c.name
				FROM courses c
				WHERE c.department_id = %s AND c.exam_exists = 1
				ORDER BY c.name
				""",
				(department_id,),
			)
			courses = cur.fetchall()

			# Öğrenci -> ders id listesi haritası
			cur.execute(
				"""
				SELECT sc.student_id, sc.course_id
				FROM student_courses sc
				JOIN students s ON sc.student_id = s.id
				WHERE s.department_id = %s
				""",
				(department_id,),
			)
			rows_sc = cur.fetchall()
			student_course_map = {}
			for r in rows_sc:
					student_course_map.setdefault(r["student_id"], []).append(r["course_id"])

			cur.close()
			conn.close()
			return jsonify({
				"students": students,
				"courses": courses,
				"student_course_map": student_course_map,
			})

	# POST: Belirli bir öğrenci için ders kayıtlarını güncelle
	data = request.get_json(silent=True) or {}
	student_id = data.get("student_id")
	new_course_ids = data.get("course_ids") or []

	if not student_id or not isinstance(new_course_ids, list):
			cur.close()
			conn.close()
			return jsonify({"message": "Geçersiz istek."}), 400

	# Bu öğrenci gerçekten bu bölümde mi?
	cur.execute(
		"SELECT id FROM students WHERE id=%s AND department_id=%s",
		(student_id, department_id),
	)
	if not cur.fetchone():
			cur.close()
			conn.close()
			return jsonify({"message": "Bu öğrenci bu bölüme ait değil."}), 403

	cur_write = conn.cursor()
	try:
			# Önce mevcut kayıtları sil
			cur_write.execute("DELETE FROM student_courses WHERE student_id=%s", (student_id,))
			# Sonra yeni seçilen dersler için kayıt ekle
			for cid in new_course_ids:
					cur_write.execute(
						"INSERT INTO student_courses (student_id, course_id) VALUES (%s, %s)",
						(student_id, cid),
					)
			conn.commit()
	except Exception:
			conn.rollback()
			cur_write.close()
			cur.close()
			conn.close()
			return jsonify({"message": "Ders kayıtları güncellenemedi."}), 500

	cur_write.close()
	cur.close()
	conn.close()
	return jsonify({"message": "Ders kayıtları güncellendi."})


@app.route("/api/bolum/instructors/<int:instructor_id>", methods=["PUT", "DELETE"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_instructor_detail(instructor_id):
	"""Bölüm yetkilisi için öğretim üyesi güncelleme / silme."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "DELETE":
			# Önce ilgili öğretim üyesinin user_id'sini al
			cur.execute(
				"SELECT user_id FROM instructors WHERE id=%s AND department_id=%s",
				(instructor_id, department_id),
			)
			inst_row = cur.fetchone()
			if not inst_row:
					cur.close()
					conn.close()
					return jsonify({"message": "Öğretim üyesi bulunamadı."}), 404

			user_id_to_delete = inst_row["user_id"]
			# Kullanıcıyı sil; instructors kaydı FK ON DELETE CASCADE ile silinir
			cur.execute("DELETE FROM users WHERE id=%s", (user_id_to_delete,))
			conn.commit()
			cur.close()
			conn.close()
			return jsonify({"message": "Öğretim üyesi ve ilişkili kullanıcı silindi."})

	# PUT: sadece ad-soyad bilgisini güncelle
	data = request.get_json(silent=True) or {}
	full_name = (data.get("full_name") or "").strip()
	if not full_name:
			cur.close()
			conn.close()
			return jsonify({"message": "Ad soyad zorunludur."}), 400

	cur.execute(
		"UPDATE instructors SET full_name=%s WHERE id=%s AND department_id=%s",
		(full_name, instructor_id, department_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Öğretim üyesi güncellendi."})


@app.route("/api/bolum/students/<int:student_id>", methods=["PUT", "DELETE"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_student_detail(student_id):
	"""Bölüm yetkilisi için öğrenci güncelleme / silme."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
			cur.close()
			conn.close()
			return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "DELETE":
			# Önce ilgili öğrencinin user_id'sini al
			cur.execute(
				"SELECT user_id FROM students WHERE id=%s AND department_id=%s",
				(student_id, department_id),
			)
			stu_row = cur.fetchone()
			if not stu_row:
					cur.close()
					conn.close()
					return jsonify({"message": "Öğrenci bulunamadı."}), 404

			user_id_to_delete = stu_row["user_id"]
			# Kullanıcıyı sil; students kaydı FK ON DELETE CASCADE ile silinir
			cur.execute("DELETE FROM users WHERE id=%s", (user_id_to_delete,))
			conn.commit()
			cur.close()
			conn.close()
			return jsonify({"message": "Öğrenci ve ilişkili kullanıcı silindi."})

	# PUT: sadece ad-soyad bilgisini güncelle
	data = request.get_json(silent=True) or {}
	full_name = (data.get("full_name") or "").strip()
	if not full_name:
			cur.close()
			conn.close()
			return jsonify({"message": "Ad soyad zorunludur."}), 400

	cur.execute(
		"UPDATE students SET full_name=%s WHERE id=%s AND department_id=%s",
		(full_name, student_id, department_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Öğrenci güncellendi."})


@app.route("/api/bolum/availabilities", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_availabilities():
	"""Öğretim üyesi müsaitlikleri."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	if request.method == "GET":
		# Instructor ID parametresi
		instructor_id = request.args.get("instructor_id", type=int)

		if instructor_id:
			# Belirli bir öğretim üyesinin müsaitlikleri
			cur.execute(
				"""
				SELECT ia.id, ia.day_of_week, ia.start_time, ia.end_time
				FROM instructor_availabilities ia
				JOIN instructors i ON ia.instructor_id = i.id
				WHERE ia.instructor_id = %s AND i.department_id = %s
				ORDER BY FIELD(day_of_week,'Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar'), ia.start_time
				""",
				(instructor_id, department_id),
			)
			avails = cur.fetchall()
			# TIME alanlarını JSON serileştirilebilir stringlere çevir
			from datetime import timedelta
			for a in avails:
				st = a.get("start_time")
				et = a.get("end_time")
				if isinstance(st, timedelta):
					total_seconds = int(st.total_seconds())
					h = total_seconds // 3600
					m = (total_seconds % 3600) // 60
					a["start_time"] = f"{h:02d}:{m:02d}"
				if isinstance(et, timedelta):
					total_seconds = int(et.total_seconds())
					h = total_seconds // 3600
					m = (total_seconds % 3600) // 60
					a["end_time"] = f"{h:02d}:{m:02d}"
			cur.close()
			conn.close()
			return jsonify(avails)
		else:
			# Tüm öğretim üyelerinin müsaitlikleri
			cur.execute(
				"""
				SELECT i.id AS instructor_id, i.full_name,
				       ia.id AS avail_id, ia.day_of_week, ia.start_time, ia.end_time
				FROM instructors i
				LEFT JOIN instructor_availabilities ia ON i.id = ia.instructor_id
				WHERE i.department_id = %s
				ORDER BY i.full_name, FIELD(ia.day_of_week,'Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar'), ia.start_time
				""",
				(department_id,),
			)
			rows = cur.fetchall()
			from datetime import timedelta
			for r in rows:
				st = r.get("start_time")
				et = r.get("end_time")
				if isinstance(st, timedelta):
					total_seconds = int(st.total_seconds())
					h = total_seconds // 3600
					m = (total_seconds % 3600) // 60
					r["start_time"] = f"{h:02d}:{m:02d}"
				if isinstance(et, timedelta):
					total_seconds = int(et.total_seconds())
					h = total_seconds // 3600
					m = (total_seconds % 3600) // 60
					r["end_time"] = f"{h:02d}:{m:02d}"
			cur.close()
			conn.close()
			return jsonify(rows)

	# POST
	data = request.get_json(silent=True) or {}
	instructor_id = data.get("instructor_id")
	day_of_week = data.get("day_of_week")
	start_time = data.get("start_time")
	end_time = data.get("end_time")

	if not instructor_id or not day_of_week or not start_time or not end_time:
		cur.close()
		conn.close()
		return jsonify({"message": "Tüm alanlar zorunludur."}), 400

	# Öğretim üyesinin bu bölüme ait olduğunu doğrula
	cur.execute(
		"SELECT id FROM instructors WHERE id=%s AND department_id=%s",
		(instructor_id, department_id),
	)
	if not cur.fetchone():
		cur.close()
		conn.close()
		return jsonify({"message": "Geçersiz öğretim üyesi."}), 400

	# Aynı hocanın aynı gün için önceki kayıtlarını sil (aynı gün için tek kayıt tutalım)
	cur.execute(
		"DELETE FROM instructor_availabilities WHERE instructor_id=%s AND day_of_week=%s",
		(instructor_id, day_of_week),
	)

	# Günü çalışılabilir olarak işaretlemek için tüm günü kapsayan bir aralık ekle
	cur_insert = conn.cursor()
	cur_insert.execute(
		"""
		INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
		VALUES (%s, %s, %s, %s)
		""",
		(instructor_id, day_of_week, start_time or "00:00:00", end_time or "23:59:59"),
	)
	conn.commit()
	new_id = cur_insert.lastrowid
	cur_insert.close()
	cur.close()
	conn.close()
	return jsonify({"id": new_id, "message": "Müsaitlik aralığı eklendi."}), 201


@app.route("/api/bolum/availabilities/<int:availability_id>", methods=["DELETE"])
@login_required(roles=["bolum_yetkilisi"])
def api_bolum_delete_availability(availability_id):
	"""Müsaitlik silme."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True, buffered=True)

	# Bölüm yetkilisinin bölümü
	cur.execute(
		"SELECT department_id FROM department_officials WHERE user_id=%s",
		(user_id,),
	)
	row = cur.fetchone()
	if not row:
		cur.close()
		conn.close()
		return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403

	department_id = row["department_id"]

	# Sadece kendi bölümüne ait müsaitliği silebilsin
	cur.execute(
		"""
		DELETE ia FROM instructor_availabilities ia
		JOIN instructors i ON ia.instructor_id = i.id
		WHERE ia.id = %s AND i.department_id = %s
		""",
		(availability_id, department_id),
	)
	conn.commit()
	cur.close()
	conn.close()
	return jsonify({"message": "Müsaitlik kaydı silindi."})


# ----------------------
# JSON API: SINAV PROGRAMI GÖRÜNTÜLEME
# ----------------------


@app.route("/api/exams/schedule", methods=["GET"])
@login_required(roles=["admin", "bolum_yetkilisi"])
def api_exam_schedule():
	"""Sınav programı JSON olarak."""
	role = session.get("role")
	user_id = session.get("user_id")
	faculty_id = request.args.get("faculty_id", type=int)
	department_id = request.args.get("department_id", type=int)

	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	dept_info = None
	if role == "bolum_yetkilisi":
		# Bölüm yetkilisi ise, department_officials tablosundan kendi bölümünü bul
		cur.execute(
			"""
			SELECT d.id AS department_id, f.id AS faculty_id
			FROM department_officials dof
			JOIN departments d ON dof.department_id = d.id
			JOIN faculties f ON d.faculty_id = f.id
			WHERE dof.user_id = %s
			""",
			(user_id,),
		)
		dept_info = cur.fetchone()
		if not dept_info:
			cur.close()
			conn.close()
			return jsonify({"message": "Bölüm yetkilisi kaydı bulunamadı."}), 403
		# Bölüm yetkilisi sadece kendi bölümündeki sınavları görebilsin
		department_id = dept_info["department_id"]
		if not faculty_id:
			faculty_id = dept_info["faculty_id"]

	query = """
	SELECT e.id, e.exam_date, e.start_time, e.end_time, e.exam_type,
	       c.name AS course_name,
	       GROUP_CONCAT(DISTINCT COALESCE(i2.full_name, i.full_name) SEPARATOR ', ') AS instructor_name,
	       d.id AS department_id,
	       d.name AS department_name,
	       f.id AS faculty_id,
	       f.name AS faculty_name,
	       GROUP_CONCAT(DISTINCT cl.name SEPARATOR ', ') AS classroom_names
	FROM exams e
	JOIN courses c ON e.course_id = c.id
	JOIN instructors i ON c.instructor_id = i.id
	JOIN departments d ON c.department_id = d.id
	JOIN faculties f ON d.faculty_id = f.id
	LEFT JOIN exam_classrooms ec ON e.id = ec.exam_id
	LEFT JOIN classrooms cl ON ec.classroom_id = cl.id
	LEFT JOIN exam_invigilators ei ON e.id = ei.exam_id
	LEFT JOIN instructors i2 ON ei.instructor_id = i2.id
	"""

	conditions = []
	params = []
	if faculty_id:
		conditions.append("f.id = %s")
		params.append(faculty_id)
	if department_id:
		conditions.append("d.id = %s")
		params.append(department_id)

	if conditions:
		query += " WHERE " + " AND ".join(conditions)

	query += (
		" GROUP BY e.id, e.exam_date, e.start_time, e.end_time, e.exam_type, "
		"c.name, d.id, d.name, f.id, f.name "
		"ORDER BY e.exam_date, e.start_time, f.name, d.name"
	)

	cur.execute(query, params)
	exams = cur.fetchall()

	# MySQL connector TIME alanlarını timedelta olarak, DATE alanlarını date olarak döndürür;
	# bunları JSON'a uygun stringlere dönüştürelim.
	from datetime import datetime as _dt_type, date as _date_type, time as _time_type, timedelta as _td_type
	for e in exams:
		d = e.get("exam_date")
		if isinstance(d, (_date_type, _dt_type)):
			e["exam_date"] = d.isoformat()
		for key in ("start_time", "end_time"):
			v = e.get(key)
			if isinstance(v, _time_type):
				e[key] = v.strftime("%H:%M")
			elif isinstance(v, _td_type):
				seconds = int(v.total_seconds())
				hours, rem = divmod(seconds, 3600)
				minutes, _ = divmod(rem, 60)
				e[key] = f"{hours:02d}:{minutes:02d}"

	# Fakülte ve bölüm listeleri (filtre için)
	if role == "bolum_yetkilisi" and dept_info:
		# Bölüm yetkilisi sadece kendi fakülte ve bölümünü filtrede görsün
		cur.execute("SELECT id, name FROM faculties WHERE id = %s ORDER BY name", (dept_info["faculty_id"],))
		faculties = cur.fetchall()
		cur.execute(
			"""
			SELECT d.id, d.name, f.name AS faculty_name
			FROM departments d
			JOIN faculties f ON d.faculty_id = f.id
			WHERE d.id = %s
			ORDER BY f.name, d.name
			""",
			(dept_info["department_id"],),
		)
		departments = cur.fetchall()
	else:
		cur.execute("SELECT id, name FROM faculties ORDER BY name")
		faculties = cur.fetchall()
		cur.execute(
			"""
			SELECT d.id, d.name, f.name AS faculty_name
			FROM departments d
			JOIN faculties f ON d.faculty_id = f.id
			ORDER BY f.name, d.name
			"""
		)
		departments = cur.fetchall()

	cur.close()
	conn.close()
	return jsonify({"exams": exams, "faculties": faculties, "departments": departments})


@app.route("/api/exams/<int:exam_id>/detail", methods=["GET"])
@login_required(roles=["admin", "bolum_yetkilisi"])
def api_exam_detail(exam_id: int):
	"""Tek bir sınavın detay bilgilerini (ders, saat, sınıf, gözetmenler, öğrenciler) döner."""
	role = session.get("role")
	user_id = session.get("user_id")

	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# Temel sınav bilgisi
	cur.execute(
		"""
		SELECT e.id,
		       e.exam_date,
		       e.start_time,
		       e.end_time,
		       e.exam_type,
		       c.name AS course_name,
		       c.exam_duration,
		       d.id AS department_id,
		       d.name AS department_name,
		       f.id AS faculty_id,
		       f.name AS faculty_name
		FROM exams e
		JOIN courses c ON e.course_id = c.id
		JOIN departments d ON c.department_id = d.id
		JOIN faculties f ON d.faculty_id = f.id
		WHERE e.id = %s
		""",
		(exam_id,),
	)
	exam = cur.fetchone()
	if not exam:
		cur.close()
		conn.close()
		return jsonify({"message": "Sınav bulunamadı."}), 404

	# Bölüm yetkilisi ise sadece kendi bölümündeki sınavın detayını görebilsin
	if role == "bolum_yetkilisi":
		cur.execute(
			"SELECT department_id FROM department_officials WHERE user_id=%s",
			(user_id,),
		)
		info = cur.fetchone()
		if not info or info.get("department_id") != exam.get("department_id"):
			cur.close()
			conn.close()
			return jsonify({"message": "Bu sınav için yetkiniz yok."}), 403

	# Tarih/saat alanlarını JSON stringe çevir
	from datetime import datetime as _dt_type, date as _date_type, time as _time_type, timedelta as _td_type
	d = exam.get("exam_date")
	if isinstance(d, (_date_type, _dt_type)):
		exam["exam_date"] = d.isoformat()
	for key in ("start_time", "end_time"):
		v = exam.get(key)
		if isinstance(v, _time_type):
			exam[key] = v.strftime("%H:%M")
		elif isinstance(v, _td_type):
			seconds = int(v.total_seconds())
			hours, rem = divmod(seconds, 3600)
			minutes, _ = divmod(rem, 60)
			exam[key] = f"{hours:02d}:{minutes:02d}"

	# Derslikler ve her derslik için gözetmenler
	cur.execute(
		"""
		SELECT ec.classroom_id,
		       cl.name AS classroom_name,
		       GROUP_CONCAT(DISTINCT i.full_name SEPARATOR ', ') AS invigilators
		FROM exam_classrooms ec
		JOIN classrooms cl ON ec.classroom_id = cl.id
		LEFT JOIN exam_invigilators ei
		       ON ei.exam_id = ec.exam_id
		      AND (ei.classroom_id = ec.classroom_id OR ei.classroom_id IS NULL)
		LEFT JOIN instructors i ON ei.instructor_id = i.id
		WHERE ec.exam_id = %s
		GROUP BY ec.classroom_id, cl.name
		ORDER BY cl.name
		""",
		(exam_id,),
	)
	rooms = cur.fetchall()
	room_map = {}
	for r in rooms:
		invigilators = []
		if r.get("invigilators"):
			invigilators = [name.strip() for name in r["invigilators"].split(",") if name.strip()]
		room_map[r["classroom_id"]] = {
			"classroom_id": r["classroom_id"],
			"classroom_name": r["classroom_name"],
			"invigilators": invigilators,
			"students": [],
		}

	# Öğrenciler (öğrenci–derslik eşlemesi üzerinden)
	cur.execute(
		"""
		SELECT esc.classroom_id,
		       s.id AS student_id,
		       s.full_name
		FROM exam_student_classrooms esc
		JOIN students s ON esc.student_id = s.id
		WHERE esc.exam_id = %s
		ORDER BY esc.classroom_id, s.full_name
		""",
		(exam_id,),
	)
	student_rows = cur.fetchall()
	for row in student_rows:
		cm = room_map.get(row["classroom_id"])
		if not cm:
			continue
		cm["students"].append({
			"student_id": row["student_id"],
			"full_name": row["full_name"],
		})

	cur.close()
	conn.close()
	return jsonify({"exam": exam, "classrooms": list(room_map.values())})


# ----------------------
# JSON API: ADMIN PLANLAMA TETİKLEME
# ----------------------


@app.route("/api/admin/schedule", methods=["POST"])
@login_required(roles=["admin"])
def api_admin_schedule():
	"""Otomatik sınav planlama JSON API.

	Beklenen gövde:
	{
		"start_date": "YYYY-MM-DD",
		"end_date": "YYYY-MM-DD",
		"exam_type": "donem_sonu" | "ara_sinav"
	}
	"""
	data = request.get_json(silent=True) or {}
	start_date_str = data.get("start_date")
	end_date_str = data.get("end_date")
	exam_type = data.get("exam_type") or "donem_sonu"

	if not start_date_str or not end_date_str:
			return jsonify({"message": "Başlangıç ve bitiş tarihleri zorunludur."}), 400

	try:
			start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
			end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
	except ValueError:
			return jsonify({"message": "Tarih formatı geçersiz."}), 400

	if end_date < start_date:
			return jsonify({"message": "Bitiş tarihi başlangıç tarihinden önce olamaz."}), 400

	if exam_type not in ("donem_sonu", "ara_sinav"):
			return jsonify({"message": "Geçersiz sınav tipi."}), 400

	# Önce mevcut sınav programını temizle ki kapasite / yapı değişiklikleri tam olarak yansısın
	conn = get_connection()
	cur = conn.cursor()
	try:
		# Önce ilişki tablolarını, sonra sınavları sil
		cur.execute("DELETE FROM exam_student_classrooms")
		cur.execute("DELETE FROM exam_invigilators")
		cur.execute("DELETE FROM exam_classrooms")
		cur.execute("DELETE FROM exams")
		conn.commit()
	finally:
		cur.close()
		conn.close()

	# Güncel verilerle sınavları yeniden planla (her zaman bölüm başına günlük limitler aktif)
	result = schedule_exams(start_date, end_date, exam_kind=exam_type)
	# Eğer bazı dersler yerleşemediyse, JSON cevabına uyarı mesajı ekle
	if result.get("unscheduled"):
		result["warning"] = "Bazı dersler sınav programına eklenemedi. Ayrıntıları listede görebilirsiniz."
	return jsonify(result)


# ----------------------
# JSON API: ÖĞRETİM ÜYESİ VE ÖĞRENCİ BİLGİLERİ
# ----------------------


@app.route("/api/instructor/info", methods=["GET"])
@login_required(roles=["ogretim_uyesi"])
def api_instructor_info():
	"""Öğretim üyesinin kendi bilgileri ve dersleri."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# Öğretim üyesi bilgisi
	cur.execute(
		"""
		SELECT i.id, i.full_name, d.name AS department_name
		FROM instructors i
		JOIN departments d ON i.department_id = d.id
		WHERE i.user_id = %s
		""",
		(user_id,),
	)
	instructor = cur.fetchone()
	if not instructor:
		cur.close()
		conn.close()
		return jsonify({"message": "Öğretim üyesi kaydı bulunamadı."}), 404

	instructor_id = instructor["id"]

	# Verdiği dersler
	cur.execute(
		"""
		SELECT c.id, c.name, c.student_count, c.exam_duration, c.exam_type, c.exam_exists,
		       d.name AS department_name
		FROM courses c
		JOIN departments d ON c.department_id = d.id
		WHERE c.instructor_id = %s
		ORDER BY c.name
		""",
		(instructor_id,),
	)
	courses = cur.fetchall()

	# Sınav programı: öğretim üyesinin gözetmen olduğu sınavlar ve atanmış dersliği
	cur.execute(
		"""
		SELECT e.id,
		       e.exam_date,
		       e.start_time,
		       e.end_time,
		       e.exam_type,
		       c.name AS course_name,
		       c.exam_duration,
		       cl.name AS classroom_names,
		       cl.near_info AS classroom_location
		FROM exam_invigilators ei
		JOIN exams e ON ei.exam_id = e.id
		JOIN courses c ON e.course_id = c.id
		LEFT JOIN classrooms cl ON ei.classroom_id = cl.id
		WHERE ei.instructor_id = %s
		ORDER BY e.exam_date, e.start_time
		""",
		(instructor_id,),
	)
	exams = cur.fetchall()

	# Tarih/saat alanlarını JSON string formatına çevir
	from datetime import datetime as _dt_type, date as _date_type, time as _time_type, timedelta as _td_type
	for e in exams:
		d = e.get("exam_date")
		if isinstance(d, (_date_type, _dt_type)):
			e["exam_date"] = d.isoformat()
		for key in ("start_time", "end_time"):
			v = e.get(key)
			if isinstance(v, _time_type):
				e[key] = v.strftime("%H:%M")
			elif isinstance(v, _td_type):
				seconds = int(v.total_seconds())
				hours, rem = divmod(seconds, 3600)
				minutes, _ = divmod(rem, 60)
				e[key] = f"{hours:02d}:{minutes:02d}"

	cur.close()
	conn.close()
	return jsonify({"instructor": instructor, "courses": courses, "exams": exams})


@app.route("/api/student/info", methods=["GET"])
@login_required(roles=["ogrenci"])
def api_student_info():
	"""Öğrencinin kendi bilgileri, dersler ve sınav programı."""
	user_id = session.get("user_id")
	conn = get_connection()
	cur = conn.cursor(dictionary=True)

	# Öğrenci bilgisi
	cur.execute(
		"""
		SELECT s.id, s.full_name, d.name AS department_name
		FROM students s
		JOIN departments d ON s.department_id = d.id
		WHERE s.user_id = %s
		""",
		(user_id,),
	)
	student = cur.fetchone()
	if not student:
		cur.close()
		conn.close()
		return jsonify({"message": "Öğrenci kaydı bulunamadı."}), 404

	student_id = student["id"]

	# Kayıtlı dersler
	cur.execute(
		"""
		SELECT c.id, c.name, c.exam_duration, c.exam_type, c.exam_exists,
		       i.full_name AS instructor_name
		FROM student_courses sc
		JOIN courses c ON sc.course_id = c.id
		JOIN instructors i ON c.instructor_id = i.id
		WHERE sc.student_id = %s
		ORDER BY c.name
		""",
		(student_id,),
	)
	courses = cur.fetchall()

	# Sınav programı: öğrencinin her sınav için atanmış tek dersliğini getir
	cur.execute(
		"""
		SELECT e.id,
		       e.exam_date,
		       e.start_time,
		       e.end_time,
		       e.exam_type,
		       c.name AS course_name,
		       c.exam_duration,
		       cl.name AS classroom_names,
		       cl.near_info AS classroom_location
		FROM exam_student_classrooms esc
		JOIN exams e ON esc.exam_id = e.id
		JOIN courses c ON e.course_id = c.id
		LEFT JOIN classrooms cl ON esc.classroom_id = cl.id
		WHERE esc.student_id = %s
		ORDER BY e.exam_date, e.start_time
		""",
		(student_id,),
	)
	exams = cur.fetchall()

	# Tarih/saat alanlarını JSON string formatına çevir
	from datetime import datetime as _dt_type, date as _date_type, time as _time_type, timedelta as _td_type
	for e in exams:
		d = e.get("exam_date")
		if isinstance(d, (_date_type, _dt_type)):
			e["exam_date"] = d.isoformat()
		for key in ("start_time", "end_time"):
			v = e.get(key)
			if isinstance(v, _time_type):
				e[key] = v.strftime("%H:%M")
			elif isinstance(v, _td_type):
				seconds = int(v.total_seconds())
				hours, rem = divmod(seconds, 3600)
				minutes, _ = divmod(rem, 60)
				e[key] = f"{hours:02d}:{minutes:02d}"

	cur.close()
	conn.close()
	return jsonify({"student": student, "courses": courses, "exams": exams})


# Eski HTML route - artık redirect yapılıyor
@app.route("/bolum/instructors")
@login_required(roles=["bolum_yetkilisi"])
def manage_instructors_old():
	return redirect(url_for("bolum_panel"))


@app.route("/bolum/instructors/add", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def add_instructor():
		user_id = session.get("user_id")
		selected_user_id = request.form.get("user_id", type=int)
		full_name = request.form.get("full_name")

		if not selected_user_id or not full_name:
				flash("Kullanıcı ve ad-soyad zorunludur.")
				return redirect(url_for("manage_instructors"))

		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		# Bölüm yetkilisinin bölümü
		cur.execute(
				"SELECT department_id FROM department_officials WHERE user_id=%s",
				(user_id,),
		)
		row = cur.fetchone()
		if not row:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
				return redirect(url_for("login"))

		department_id = row["department_id"]

		# Seçilen kullanıcının gerçekten öğretim üyesi rolüne sahip olduğunu doğrula
		cur.execute("SELECT role FROM users WHERE id=%s", (selected_user_id,))
		user_row = cur.fetchone()
		if not user_row or user_row["role"] != "ogretim_uyesi":
				cur.close()
				conn.close()
				flash("Seçilen kullanıcı geçerli bir öğretim üyesi değildir.")
				return redirect(url_for("manage_instructors"))

		# Bu kullanıcı için zaten instructor kaydı var mı?
		cur.execute("SELECT id FROM instructors WHERE user_id=%s", (selected_user_id,))
		if cur.fetchone() is not None:
				cur.close()
				conn.close()
				flash("Bu kullanıcı zaten bir öğretim üyesi olarak tanımlı.")
				return redirect(url_for("manage_instructors"))

		cur_insert = conn.cursor()
		cur_insert.execute(
				"INSERT INTO instructors (user_id, department_id, full_name) VALUES (%s, %s, %s)",
				(selected_user_id, department_id, full_name),
		)
		new_id = cur_insert.lastrowid
		# Yeni öğretim üyesi için tüm günleri varsayılan olarak çalışılabilir yap
		for day_name in TURKISH_WEEKDAYS:
				cur_insert.execute(
						"""
						INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
						VALUES (%s, %s, %s, %s)
						""",
						(new_id, day_name, "00:00:00", "23:59:59"),
				)
		conn.commit()
		cur_insert.close()
		cur.close()
		conn.close()
		flash("Öğretim üyesi eklendi.")
		return redirect(url_for("manage_instructors"))


@app.route("/bolum/instructors/delete/<int:instructor_id>", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def delete_instructor(instructor_id):
		user_id = session.get("user_id")
		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		# Bölüm yetkilisinin bölümü
		cur.execute(
				"SELECT department_id FROM department_officials WHERE user_id=%s",
				(user_id,),
		)
		row = cur.fetchone()
		if not row:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
				return redirect(url_for("login"))

		department_id = row["department_id"]

		# Sadece kendi bölümüne ait öğretim üyesini silebilsin
		cur.execute(
				"DELETE FROM instructors WHERE id=%s AND department_id=%s",
				(instructor_id, department_id),
		)
		conn.commit()
		cur.close()
		conn.close()
		flash("Öğretim üyesi silindi.")
		return redirect(url_for("manage_instructors"))


# ----------------------
# ÖĞRETİM ÜYESİ MÜSAİTLİKLERİ (BÖLÜM YETKİLİSİ)
# ----------------------


@app.route("/bolum/availabilities")
@login_required(roles=["bolum_yetkilisi"])
def manage_availabilities():
		selected_instructor_id = request.args.get("instructor_id", type=int)
		user_id = session.get("user_id")
		conn = get_connection()
		cur = conn.cursor(dictionary=True, buffered=True)

		# Bölüm yetkilisinin bölümü
		cur.execute(
				"SELECT department_id FROM department_officials WHERE user_id=%s",
				(user_id,),
		)
		row = cur.fetchone()
		if not row:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
				return redirect(url_for("login"))

		department_id = row["department_id"]

		# Bu bölüme ait tüm öğretim üyeleri (seçim için)
		cur.execute(
				"""
				SELECT i.id, i.full_name, d.name AS department_name
				FROM instructors i
				JOIN departments d ON i.department_id = d.id
				WHERE i.department_id = %s
				ORDER BY d.name, i.full_name
				""",
				(department_id,),
		)
		instructors = cur.fetchall()

		if not instructors:
				cur.close()
				conn.close()
				flash("Bu bölüme ait tanımlı öğretim üyesi yok.")
				return redirect(url_for("bolum_panel"))

		# Seçili öğretim üyesini belirle
		if not selected_instructor_id:
				selected_instructor_id = instructors[0]["id"]

		cur.execute(
				"""
				SELECT ia.id, ia.day_of_week, ia.start_time, ia.end_time
				FROM instructor_availabilities ia
				WHERE ia.instructor_id = %s
				ORDER BY FIELD(day_of_week,'Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar'), start_time
				""",
				(selected_instructor_id,),
		)
		availabilities = cur.fetchall()

		cur.close()
		conn.close()

		# Eski HTML route - artık redirect yapılıyor
		return redirect(url_for("bolum_panel"))


@app.route("/bolum/availabilities/add", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def add_availability():
		instructor_id = request.form.get("instructor_id", type=int)
		day_of_week = request.form.get("day_of_week")
		start_time = request.form.get("start_time")
		end_time = request.form.get("end_time")

		if not instructor_id or not day_of_week or not start_time or not end_time:
				flash("Tüm alanlar zorunludur.")
				return redirect(url_for("manage_availabilities", instructor_id=instructor_id))

		conn = get_connection()
		cur = conn.cursor()
		cur.execute(
				"""
				INSERT INTO instructor_availabilities (instructor_id, day_of_week, start_time, end_time)
				VALUES (%s, %s, %s, %s)
				""",
				(instructor_id, day_of_week, start_time, end_time),
		)
		conn.commit()
		cur.close()
		conn.close()
		flash("Müsaitlik aralığı eklendi.")
		return redirect(url_for("manage_availabilities", instructor_id=instructor_id))


@app.route("/bolum/availabilities/delete/<int:availability_id>", methods=["POST"])
@login_required(roles=["bolum_yetkilisi"])
def delete_availability(availability_id):
		instructor_id = request.form.get("instructor_id", type=int)
		conn = get_connection()
		cur = conn.cursor()
		cur.execute("DELETE FROM instructor_availabilities WHERE id=%s", (availability_id,))
		conn.commit()
		cur.close()
		conn.close()
		flash("Müsaitlik kaydı silindi.")
		return redirect(url_for("manage_availabilities", instructor_id=instructor_id))


@app.route("/bolum/course/edit/<int:course_id>", methods=["GET", "POST"])
@login_required(roles=["bolum_yetkilisi"])
def edit_course(course_id):
		user_id = session.get("user_id")
		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		if request.method == "POST":
				name = request.form.get("name")
				# Bölüm yetkilisinin bölümü sabit; formdaki değer yerine bunu kullan
				cur_dep = conn.cursor(dictionary=True)
				cur_dep.execute(
						"SELECT department_id FROM department_officials WHERE user_id=%s",
						(user_id,),
				)
				row_dep = cur_dep.fetchone()
				cur_dep.close()
				if not row_dep:
						cur.close()
						conn.close()
						flash("Bu kullanıcıya bağlı bir bölüm yetkilisi kaydı bulunamadı.")
						return redirect(url_for("login"))

				department_id = row_dep["department_id"]
				instructor_id = request.form.get("instructor_id")
				# Öğrenci sayısı formdan alınmaz; kurs için sayı otomatik takip edilecek
				exam_duration = request.form.get("exam_duration") or "60"
				exam_type = request.form.get("exam_type") or "yazili"
				exam_exists = 1 if request.form.get("exam_exists") == "on" else 0
				special_notes = request.form.get("special_notes") or None

				if not name or not department_id or not instructor_id:
						flash("Ders adı, bölüm ve öğretim üyesi zorunludur.")
						cur.close()
						conn.close()
						return redirect(url_for("edit_course", course_id=course_id))

				cur_update = conn.cursor()
				cur_update.execute(
						"""
						UPDATE courses
						SET name=%s, department_id=%s, instructor_id=%s,
						    exam_duration=%s, exam_type=%s,
						    exam_exists=%s, special_notes=%s
						WHERE id=%s
						""",
						(name, department_id, instructor_id, exam_duration, exam_type, exam_exists, special_notes, course_id),
				)
				conn.commit()
				cur_update.close()
				cur.close()
				conn.close()

				flash("Ders güncellendi.")
				return redirect(url_for("bolum_panel"))

		# GET: form için mevcut ders, bölümler ve hocalar
		cur.execute(
				"""
				SELECT * FROM courses WHERE id=%s
				""",
				(course_id,),
		)
		course = cur.fetchone()
		if not course:
				cur.close()
				conn.close()
				flash("Ders bulunamadı.")
				return redirect(url_for("bolum_panel"))

		cur.execute("SELECT id, name FROM departments ORDER BY name")
		departments = cur.fetchall()
		cur.execute("SELECT id, full_name FROM instructors ORDER BY full_name")
		instructors = cur.fetchall()

		cur.close()
		conn.close()

		# Eski HTML route - artık redirect yapılıyor
		return redirect(url_for("bolum_panel"))


@app.route("/ogretim")
@login_required(roles=["ogretim_uyesi"])
def ogretim_panel():
		return render_template("ogretim_panel.html", title="Öğretim Üyesi Paneli")


@app.route("/ogrenci")
@login_required(roles=["ogrenci"])
def ogrenci_panel():
		user_id = session.get("user_id")
		conn = get_connection()
		cur = conn.cursor(dictionary=True)

		# Öğrenci kaydını bul
		cur.execute(
				"""
				SELECT s.id, s.full_name, d.name AS department_name
				FROM students s
				JOIN departments d ON s.department_id = d.id
				WHERE s.user_id = %s
				""",
				(user_id,),
		)
		student = cur.fetchone()
		if not student:
				cur.close()
				conn.close()
				flash("Bu kullanıcıya bağlı bir öğrenci kaydı bulunamadı.")
				return redirect(url_for("login"))

		student_id = student["id"]

		# Öğrencinin kayıtlı olduğu dersler
		cur.execute(
				"""
				SELECT c.id, c.name, c.exam_duration, c.exam_type,
				       i.full_name AS instructor_name
				FROM student_courses sc
				JOIN courses c ON sc.course_id = c.id
				JOIN instructors i ON c.instructor_id = i.id
				WHERE sc.student_id = %s
				ORDER BY c.name
				""",
				(student_id,),
		)
		courses = cur.fetchall()

		# Öğrencinin sınav programı
		cur.execute(
				"""
				SELECT e.id, e.exam_date, e.start_time, e.end_time, e.exam_type,
				       c.name AS course_name,
				       GROUP_CONCAT(cl.name SEPARATOR ', ') AS classroom_names
				FROM student_courses sc
				JOIN courses c ON sc.course_id = c.id
				JOIN exams e ON e.course_id = c.id
				LEFT JOIN exam_classrooms ec ON e.id = ec.exam_id
				LEFT JOIN classrooms cl ON ec.classroom_id = cl.id
				WHERE sc.student_id = %s
				GROUP BY e.id, e.exam_date, e.start_time, e.end_time, e.exam_type, c.name
				ORDER BY e.exam_date, e.start_time
				""",
				(student_id,),
		)
		exams = cur.fetchall()

		cur.close()
		conn.close()

		return render_template(
				"ogrenci_panel.html",
				title="Öğrenci Paneli",
				student=student,
				courses=courses,
				exams=exams,
		)


if __name__ == "__main__":
		# İlk çalıştırmada veritabanını ve örnek kullanıcıları hazırlar
		init_db()
		app.run(debug=True)

