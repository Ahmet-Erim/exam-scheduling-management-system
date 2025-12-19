// Bolum Baskani paneli - Tam fonksiyonel React dashboard
function DepartmentHeadDashboard() {
	const [currentUser, setCurrentUser] = React.useState(null);
	const [loading, setLoading] = React.useState(true);
	const [activeTab, setActiveTab] = React.useState("courses");
	const [message, setMessage] = React.useState(null);

	// Courses
	const [courses, setCourses] = React.useState([]);
	const [instructors, setInstructors] = React.useState([]);
	const [courseForm, setCourseForm] = React.useState({ name: "", instructor_id: "", exam_duration: "60", manual_exam_duration: "", exam_type: "yazili", exam_exists: true, special_notes: "" });
	const [editingCourse, setEditingCourse] = React.useState(null);
	const [showCourseStudentsModal, setShowCourseStudentsModal] = React.useState(false);
	const [selectedCourseForStudents, setSelectedCourseForStudents] = React.useState(null);

	// Instructors & Students
	const [instructorsList, setInstructorsList] = React.useState([]);
	const [availableUsers, setAvailableUsers] = React.useState([]);
	const [instructorForm, setInstructorForm] = React.useState({ user_id: "", full_name: "" });
	const [newUserForm, setNewUserForm] = React.useState({ username: "", password: "", full_name: "", role: "ogretim_uyesi" });
	const [studentsList, setStudentsList] = React.useState([]);
	const [enrollmentStudents, setEnrollmentStudents] = React.useState([]);
	const [enrollmentCourses, setEnrollmentCourses] = React.useState([]);
	const [facultyOtherCourses, setFacultyOtherCourses] = React.useState([]);
	const [studentCourseMap, setStudentCourseMap] = React.useState({});
	const [selectedStudent, setSelectedStudent] = React.useState(null);
	const [showUserModal, setShowUserModal] = React.useState(false);
	const [isEditingUser, setIsEditingUser] = React.useState(false);
	const [editingUserMeta, setEditingUserMeta] = React.useState(null); // { user_id, type: 'ogretim_uyesi'|'ogrenci' }
	const excelUserInputRef = React.useRef(null);
	const [isImportingUsers, setIsImportingUsers] = React.useState(false);
	const [userSearchTerm, setUserSearchTerm] = React.useState("");
	const [enrollmentSearchTerm, setEnrollmentSearchTerm] = React.useState("");

	// Availabilities
	const [availabilities, setAvailabilities] = React.useState([]);
	const [selectedInstructor, setSelectedInstructor] = React.useState(null);
	const [availForm, setAvailForm] = React.useState({ instructor_id: "", day_of_week: "Pazartesi", start_time: "09:00", end_time: "11:00" });

	// Exam Schedule
	const [exams, setExams] = React.useState([]);
	const [showExamModal, setShowExamModal] = React.useState(false);
	const [examDetail, setExamDetail] = React.useState(null);
	const [examDetailLoading, setExamDetailLoading] = React.useState(false);

	// Initialize component
	React.useEffect(() => {
		fetch("/api/auth/me", { credentials: "include" })
			.then((res) => {
				if (!res.ok) throw new Error("Not authenticated");
				return res.json();
			})
			.then((data) => {
				if (data.role !== "Bölüm Başkanı") {
					alert("Bu sayfaya erisim yetkiniz yok!");
					window.location.href = "/";
					return;
				}
				setCurrentUser(data);
				loadAllData();
			})
			.catch(() => {
				window.location.href = "/";
			});
	}, []);

	// Helper functions
	const showMessage = (text) => {
		setMessage(text);
		setTimeout(() => setMessage(null), 3000);
	};

	const handleLogout = async () => {
		await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
		window.location.href = "/";
	};

	const loadCourses = async () => {
		try {
			const res = await fetch("/api/bolum/courses", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setCourses(data.courses || []);
				setInstructors(data.instructors || []);
			}
		} catch (e) { showMessage("Dersler yuklenemedi."); }
	};

	const loadInstructors = async () => {
		try {
			const res = await fetch("/api/bolum/users-list", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setInstructorsList(data.instructors || []);
				setStudentsList(data.students || []);
				setEnrollmentStudents(data.students || []);
				setEnrollmentCourses(data.courses || []);
				setFacultyOtherCourses(data.faculty_other_courses || []);
				setStudentCourseMap(data.student_course_map || {});
			}
		} catch (e) { showMessage("Kullanıcı listesi yuklenemedi."); }
	};

	const loadAllData = async () => {
		try {
			await Promise.all([ loadCourses(), loadInstructors(), loadExamSchedule() ]);
			setLoading(false);
		} catch (e) { setLoading(false); }
	};

	const handleInstructorSubmit = async (e) => {
		e.preventDefault();
		try {
			const res = await fetch("/api/bolum/instructors", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(instructorForm),
			});
			if (!res.ok) throw new Error();
			showMessage("Ogretim uyesi eklendi.");
			setInstructorForm({ user_id: "", full_name: "" });
			loadInstructors();
			loadCourses();
		} catch (e) { showMessage("Eklenemedi."); }
	};

	const handleBolumUserCreate = async (e) => {
		e.preventDefault();
		try {
			const url = isEditingUser && editingUserMeta ? `/api/bolum/users/${editingUserMeta.user_id}` : "/api/bolum/users";
			const method = isEditingUser ? "PUT" : "POST";
			const res = await fetch(url, {
				method,
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(newUserForm),
			});
			const data = await res.json();
			if (!res.ok) throw new Error(data.message || "Hata");
			showMessage(data.message || (isEditingUser ? "Kullanıcı güncellendi." : "Kullanıcı oluşturuldu."));
			setNewUserForm({ username: "", password: "", full_name: "", role: "ogretim_uyesi" });
			setIsEditingUser(false);
			setEditingUserMeta(null);
			setShowUserModal(false);
			loadInstructors();
			window.location.reload();
		} catch (e) { showMessage(isEditingUser ? "Kullanıcı güncellenemedi." : "Kullanıcı oluşturulamadı."); }
	};

	const handleInstructorDelete = async (id) => {
		if (!confirm("Silmek istediginizden emin misiniz?")) return;
		try {
			await fetch(`/api/bolum/instructors/${id}`, { method: "DELETE", credentials: "include" });
			showMessage("Ogretim uyesi silindi.");
			loadInstructors();
		} catch (e) {}
	};

	const handleStudentDelete = async (id) => {
		if (!confirm("Silmek istediginizden emin misiniz?")) return;
		try {
			await fetch(`/api/bolum/students/${id}`, { method: "DELETE", credentials: "include" });
			showMessage("Ogrenci silindi.");
			loadInstructors();
		} catch (e) {}
	};

	const handleUserExcelFileChange = async (e) => {
		const file = e.target.files[0];
		if (!file) return;
		setIsImportingUsers(true);
		const formData = new FormData();
		formData.append("file", file);
		try {
			const res = await fetch("/api/bolum/users/import", { method: "POST", credentials: "include", body: formData });
			const data = await res.json();
			if (!res.ok) throw new Error(data.message || "Import failed");
			showMessage(data.message || "Kullanıcılar başarıyla içe aktarıldı.");
			loadInstructors();
		} catch (e) { showMessage(e.message || "Excel dosyası yüklenemedi."); }
		finally { 
			setIsImportingUsers(false); 
			if (excelUserInputRef.current) excelUserInputRef.current.value = ""; 
		}
	};

	const handleCourseSubmit = async (e) => {
		e.preventDefault();
		try {
			const url = editingCourse ? `/api/bolum/courses/${editingCourse.id}` : "/api/bolum/courses";
			const method = editingCourse ? "PUT" : "POST";
			// Manuel sure secildiyse JSON'a giderken gercek dakika degerini yaz
			let payload = { ...courseForm };
			if (payload.exam_duration === "other") {
				const manualVal = parseInt(payload.manual_exam_duration, 10);
				if (!isNaN(manualVal) && manualVal > 0) {
					payload.exam_duration = String(manualVal);
				} else {
					payload.exam_duration = "60";
				}
			}
			delete payload.manual_exam_duration;
			const res = await fetch(url, {
				method,
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(payload),
			});
			if (!res.ok) throw new Error();
			showMessage(editingCourse ? "Ders guncellendi." : "Ders eklendi.");
			setEditingCourse(null);
			setCourseForm({ name: "", instructor_id: "", exam_duration: "60", manual_exam_duration: "", exam_type: "yazili", exam_exists: true, special_notes: "" });
			loadCourses();
		} catch (e) { showMessage("Ders kaydedilemedi."); }
	};

	const handleCourseDelete = async (id) => {
		if (!confirm("Silmek istediginizden emin misiniz?")) return;
		try {
			await fetch(`/api/bolum/courses/${id}`, { method: "DELETE", credentials: "include" });
			showMessage("Ders silindi.");
			loadCourses();
		} catch (e) { showMessage("Ders silinemedi."); }
	};

	const loadAvailabilities = async (instructorId) => {
		try {
			const res = await fetch(`/api/bolum/availabilities?instructor_id=${instructorId}`, { credentials: "include" });
			if (res.ok) setAvailabilities(await res.json());
		} catch (e) {}
	};

	const handleAvailSubmit = async (e) => {
		e.preventDefault();
		try {
			const res = await fetch("/api/bolum/availabilities", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(availForm),
			});
			if (!res.ok) throw new Error();
			showMessage("Musaitlik eklendi.");
			loadAvailabilities(availForm.instructor_id);
		} catch (e) { showMessage("Eklenemedi."); }
	};

	const handleAvailDelete = async (id) => {
		if (!confirm("Silmek istediginizden emin misiniz?")) return;
		try {
			await fetch(`/api/bolum/availabilities/${id}`, { method: "DELETE", credentials: "include" });
			showMessage("Musaitlik silindi.");
			loadAvailabilities(selectedInstructor);
		} catch (e) {}
	};

	const handleDayToggle = async (dayOfWeek, isWorking) => {
		if (!selectedInstructor) return;
		try {
			const existing = availabilities.find((a) => a.day_of_week === dayOfWeek);
			// İşaretli günler: çalıştığı günlerdir (kayıt varsa çalışıyor demek)
			if (isWorking) {
				// Gün işaretlendi ve henüz kayıt yoksa, ekle
				if (!existing) {
					await fetch("/api/bolum/availabilities", {
						method: "POST",
						headers: { "Content-Type": "application/json" },
						credentials: "include",
						body: JSON.stringify({ instructor_id: selectedInstructor, day_of_week: dayOfWeek, start_time: "00:00:00", end_time: "23:59:59" }),
					});
				}
			} else if (existing) {
				// Gün işareti kaldırıldıysa, o güne ait kaydı sil
				await fetch(`/api/bolum/availabilities/${existing.id}`, { method: "DELETE", credentials: "include" });
			}
			await loadAvailabilities(selectedInstructor);
			showMessage("Müsaitlik güncellendi.");
		} catch (e) { showMessage("Müsaitlik güncellenemedi."); }
	};

	const loadExamSchedule = async () => {
		try {
			const res = await fetch("/api/exams/schedule", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setExams(data.exams || []);
			}
		} catch (e) {}
	};

	const openCourseStudentsModal = (course) => {
		setSelectedCourseForStudents(course);
		setShowCourseStudentsModal(true);
	};

	const openExamDetail = async (examId) => {
		setShowExamModal(true);
		setExamDetail(null);
		setExamDetailLoading(true);
		try {
			const res = await fetch(`/api/exams/${examId}/detail`, { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setExamDetail(data);
			} else {
				setExamDetail({ error: "Detay yüklenemedi." });
			}
		} catch (e) {
			setExamDetail({ error: "Detay yüklenemedi." });
		} finally {
			setExamDetailLoading(false);
		}
	};

	// Yardımcı: Türkçe karakter destekli fontu jsPDF'ye yükleyip doc döner
	const createDocWithTurkishFont = async (JsPDFCtor) => {
		const doc = new JsPDFCtor("p", "pt", "a4");
		try {
			if (!window.__pdfTurkishFontLoaded) {
				const res = await fetch("/static/fonts/Poppins-Regular.ttf");
				if (res.ok) {
					const buf = await res.arrayBuffer();
					const bytes = new Uint8Array(buf);
					let binary = "";
					for (let i = 0; i < bytes.length; i++) {
						binary += String.fromCharCode(bytes[i]);
					}
					const base64 = btoa(binary);
					doc.addFileToVFS("Poppins-Regular.ttf", base64);
					doc.addFont("Poppins-Regular.ttf", "Poppins", "normal");
					window.__pdfTurkishFontLoaded = true;
				} else {
					console.warn("Poppins-Regular.ttf bulunamadı, varsayılan font kullanılacak.");
				}
			}
			doc.setFont("Poppins", "normal");
		} catch (e) {
			console.error("PDF font yükleme hatası", e);
		}
		return doc;
	};

	// PDF olarak sınav programını indir
	const downloadDeptSchedulePDF = async () => {
		const table = document.getElementById("dept-schedule-table");
		if (!table) return;

		const JsPDFCtor = (window.jspdf && window.jspdf.jsPDF) || window.jsPDF || null;
		if (!JsPDFCtor) {
			alert("PDF kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}

		const doc = await createDocWithTurkishFont(JsPDFCtor);

		// Bölüm adını başlık olarak kullan
		const departmentName = courses.length > 0 && courses[0].department_name 
			? `${courses[0].department_name} Bölümü Sınav Programı`
			: "Bölüm Sınav Programı";
		
		doc.setFontSize(14);
		doc.text(departmentName, 40, 40);

		if (typeof doc.autoTable !== "function") {
			alert("PDF tablo eklentisi (autoTable) yüklenemedi.");
			return;
		}

		const head = [[]];
		const body = [];
		const thead = table.tHead;
		if (thead && thead.rows.length > 0) {
			// Son "Detay" sütununu hariç tut (length - 1'e kadar al)
			const hCells = Array.from(thead.rows[0].cells)
				.slice(0, Math.max(0, thead.rows[0].cells.length - 1))
				.map((cell) => cell.innerText || "");
			head[0] = hCells;
		}
		for (const row of table.tBodies[0].rows) {
			const cells = Array.from(row.cells);
			const rowData = cells
				.slice(0, Math.max(0, cells.length - 1)) // son sütun "Detay" hariç
				.map((cell) => cell.innerText || "");
			body.push(rowData);
		}

		doc.autoTable({
			head,
			body,
			startY: 60,
			styles: { font: "Poppins", fontStyle: "normal" },
			headStyles: { font: "Poppins", fontStyle: "normal" },
			bodyStyles: { font: "Poppins", fontStyle: "normal" },
		});
		doc.save("sinav_programi_bolum.pdf");
	};

	// Yardımcı: tabloyu CSV olarak indir
	const exportDeptScheduleToCSV = () => {
		const table = document.getElementById("dept-schedule-table");
		if (!table) return;
		let csv = "\uFEFF"; // UTF-8 BOM
		for (const row of table.rows) {
			const cells = Array.from(row.cells);
			// Son sütunu (Detay) atla
			const dataCells = cells.slice(0, Math.max(0, cells.length - 1));
			const line = dataCells.map((cell) => '"' + (cell.innerText || "").replace(/"/g, '""') + '"');
			csv += line.join(";") + "\r\n";
		}
		const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
		const link = document.createElement("a");
		link.href = URL.createObjectURL(blob);
		link.download = "sinav_programi_bolum.csv";
		link.click();
	};

	// Yardımcı: bölüm sınav programını XLSX olarak indir (geniş sütunlar)
	const exportDeptScheduleToXLSX = () => {
		const table = document.getElementById("dept-schedule-table");
		if (!table) return;
		if (!window.XLSX || !XLSX.utils || !XLSX.writeFile) {
			alert("Excel kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}
		const wb = XLSX.utils.book_new();
		// HTML tablosundan, son sütunu (Detay) hariç tutarak 2D dizi oluştur
		const data = [];
		const thead = table.tHead;
		if (thead && thead.rows.length > 0) {
			const hCells = Array.from(thead.rows[0].cells)
				.slice(0, Math.max(0, thead.rows[0].cells.length - 1))
				.map((cell) => cell.innerText || "");
			data.push(hCells);
		}
		const tbody = table.tBodies[0];
		for (const row of tbody.rows) {
			const cells = Array.from(row.cells);
			const rowData = cells
				.slice(0, Math.max(0, cells.length - 1)) // son sütun "Detay" hariç
				.map((cell) => cell.innerText || "");
			data.push(rowData);
		}
		const ws = XLSX.utils.aoa_to_sheet(data);
		// Sütun genişlikleri (Tarih, Saat, Ders, Öğretim Üyesi, Derslikler)
		ws["!cols"] = [
			{ wch: 12 },
			{ wch: 18 },
			{ wch: 30 },
			{ wch: 30 },
			{ wch: 25 },
		];
		
		// Bölüm adına göre sheet adını belirle
		const departmentName = courses.length > 0 && courses[0].department_name 
			? `${courses[0].department_name} Sinav Programi`
			: "Sinav Programi";
		
		XLSX.utils.book_append_sheet(wb, ws, departmentName.substring(0, 31)); // Excel sheet name max 31 karakter
		XLSX.writeFile(wb, "sinav_programi_bolum.xlsx");
	};

	// --- RENDERS ---

	function renderCourses() {
		return React.createElement("div", { className: "card-modern" },
			React.createElement("h4", null, "Ders Yönetimi"),
			React.createElement("form", { className: "form-modern row g-3 mb-3", onSubmit: handleCourseSubmit },
				React.createElement("div", { className: "col-md-3" }, React.createElement("input", { className: "form-control", placeholder: "Ders Adi", value: courseForm.name, onChange: (e) => setCourseForm({ ...courseForm, name: e.target.value }), required: true })),
				React.createElement("div", { className: "col-md-2" },
					React.createElement("select", { className: "form-select", value: courseForm.instructor_id, onChange: (e) => setCourseForm({ ...courseForm, instructor_id: e.target.value }), required: true },
						React.createElement("option", { value: "" }, "Ögretim Uyesi"),
						instructors.map((i) => React.createElement("option", { key: i.id, value: i.id }, i.full_name))
					)
				),
				React.createElement("div", { className: "col-md-3" },
					React.createElement("div", { className: "d-flex gap-2" },
						React.createElement("select", {
							className: "form-select",
							value: courseForm.exam_duration,
							onChange: (e) => setCourseForm({ ...courseForm, exam_duration: e.target.value })
						},
							["30", "60", "90", "120"].map((d) => React.createElement("option", { key: d, value: d }, d + " dk")),
							React.createElement("option", { value: "other" }, "Diğer (dk)")
						),
						courseForm.exam_duration === "other" &&
							React.createElement("input", {
								type: "number",
								min: 1,
								className: "form-control",
								placeholder: "Dakika",
								value: courseForm.manual_exam_duration || "",
								onChange: (e) => setCourseForm({ ...courseForm, manual_exam_duration: e.target.value })
						})
					)
				),
				React.createElement("div", { className: "col-md-2" },
					React.createElement("select", { className: "form-select", value: courseForm.exam_type, onChange: (e) => setCourseForm({ ...courseForm, exam_type: e.target.value }) },
						React.createElement("option", { value: "yazili" }, "Yazılı"),
						React.createElement("option", { value: "uygulama" }, "Uygulama"),
						React.createElement("option", { value: "proje" }, "Proje"),
						React.createElement("option", { value: "diger" }, "Diğer")
					)
				),
				React.createElement("div", { className: "col-md-2" }, React.createElement("input", { type: "checkbox", className: "form-check-input me-2", checked: courseForm.exam_exists, onChange: (e) => setCourseForm({ ...courseForm, exam_exists: e.target.checked }) }), "Sinav var"),
				React.createElement("div", { className: "col-md-2" }, React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary w-100" }, editingCourse ? "Güncelle" : "Ekle"))
			),
			React.createElement("table", { className: "table table-modern" },
				React.createElement("thead", null, 
					React.createElement("tr", null, 
						React.createElement("th", null, "Ders"), 
						React.createElement("th", null, "Ogretim Uyesi"), 
						React.createElement("th", null, "Ogr. Sayisi"), 
						React.createElement("th", null, "Sınav Süresi"), 
						React.createElement("th", null, "Sınav Türü"), 
						React.createElement("th", null, "Sinav"), 
						React.createElement("th", null, "Islemler")
					)
				),
				React.createElement("tbody", null, 
					courses.map((c) => 
						React.createElement("tr", { key: c.id },
							React.createElement("td", null, c.name),
							React.createElement("td", null, c.instructor_name),
							React.createElement("td", null, c.student_count),
							React.createElement("td", null, c.exam_duration ? c.exam_duration + " dk" : "-"),
							React.createElement("td", null, 
								c.exam_type === "yazili" ? "Yazılı" :
								c.exam_type === "uygulama" ? "Uygulama" :
								c.exam_type === "proje" ? "Proje" :
								c.exam_type === "diger" ? "Diğer" : "-"
							),
							React.createElement("td", null, c.exam_exists ? "Evet" : "Hayir"),
							React.createElement("td", null, 
								React.createElement("button", {
									className: "btn btn-modern btn-primary me-1",
									onClick: () => openCourseStudentsModal(c)
								}, "Öğrenciler"),
								React.createElement("button", { 
									className: "btn btn-modern btn-warning me-1", 
									onClick: () => { 
										setEditingCourse(c); 
										const presetDurations = ["30", "60", "90", "120"]; 
										const isPreset = presetDurations.includes(String(c.exam_duration)); 
										setCourseForm({ 
											name: c.name, 
											instructor_id: c.instructor_id, 
											exam_duration: isPreset ? String(c.exam_duration) : "other", 
											manual_exam_duration: isPreset ? "" : String(c.exam_duration || ""), 
											exam_type: c.exam_type, 
											exam_exists: !!c.exam_exists, 
											special_notes: c.special_notes || "" 
										}); 
									} 
								}, "Düzenle"),
								React.createElement("button", { className: "btn btn-modern btn-danger", onClick: () => handleCourseDelete(c.id) }, "Sil")
							)
						)
					)
				)
			)
		);
	}

	const renderInstructors = () => {
		// Ortak kullanıcı arama filtresi (ad soyad veya kullanıcı adına göre)
		const term = userSearchTerm.trim().toLowerCase();
		const filteredInstructors = term
			? instructorsList.filter((i) =>
				(i.full_name || "").toLowerCase().includes(term) ||
				(i.username || "").toLowerCase().includes(term)
			)
			: instructorsList;
		const filteredStudents = term
			? studentsList.filter((s) =>
				(s.full_name || "").toLowerCase().includes(term) ||
				(s.username || "").toLowerCase().includes(term)
			)
			: studentsList;

		return React.createElement("div", { className: "card-modern" },
			React.createElement("div", { className: "d-flex justify-content-between align-items-center mb-3" },
				React.createElement("h4", { className: "mb-0" }, "Kullanıcı Oluştur"),
				React.createElement("div", { className: "d-flex align-items-center gap-2" },
					React.createElement("input", {
						type: "file",
						accept: ".xlsx,.xls",
						style: { display: "none" },
						ref: excelUserInputRef,
						onChange: handleUserExcelFileChange,
					}),
					React.createElement("button", {
						type: "button",
						className: "btn btn-modern btn-outline-secondary",
						onClick: () => {
							if (excelUserInputRef.current && !isImportingUsers) {
								excelUserInputRef.current.click();
							}
						},
						disabled: isImportingUsers,
					}, isImportingUsers ? "Excel Yükleniyor..." : "Excel'den Kullanıcı Yükle"),
					React.createElement("button", {
						className: "btn btn-modern btn-primary",
						onClick: () => {
							setIsEditingUser(false);
							setEditingUserMeta(null);
							setNewUserForm({ username: "", password: "", full_name: "", role: "ogretim_uyesi" });
							setShowUserModal(true);
						},
					}, "Yeni Kullanıcı Oluştur")
				)
			),
			// Ortak arama kutusu
			React.createElement("div", { className: "mb-3" },
				React.createElement("input", {
					type: "text",
					className: "form-control",
					placeholder: "Kullanıcı ara (ad soyad veya kullanıcı adı)",
					value: userSearchTerm,
					onChange: (e) => setUserSearchTerm(e.target.value),
				})
			),
			React.createElement("div", { className: "row" },
				React.createElement("div", { className: "col-md-6 mb-3" },
					React.createElement("h5", null, "Öğretim Üyeleri"),
					React.createElement("table", { className: "table table-modern" },
						React.createElement("thead", null,
							React.createElement("tr", null,
								React.createElement("th", null, "Ad Soyad"),
								React.createElement("th", null, "Kullanıcı Adı"),
								React.createElement("th", null, "İşlemler")
							)
						),
						React.createElement("tbody", null,
								filteredInstructors.map((i) =>
								React.createElement("tr", { key: i.id },
									React.createElement("td", null, i.full_name),
									React.createElement("td", null, i.username),
									React.createElement("td", null,
										React.createElement("button", {
											className: "btn btn-modern btn-warning me-2",
											onClick: () => {
												setIsEditingUser(true);
												setEditingUserMeta({ user_id: i.user_id, type: "ogretim_uyesi" });
												setNewUserForm({ username: i.username, password: "", full_name: i.full_name, role: "ogretim_uyesi" });
												setShowUserModal(true);
											},
										}, "Düzenle"),
										React.createElement("button", {
											className: "btn btn-modern btn-danger",
											onClick: () => handleInstructorDelete(i.id)
										}, "Sil")
									)
								)
							)
						)
					)
				),
				React.createElement("div", { className: "col-md-6 mb-3" },
					React.createElement("h5", null, "Öğrenciler"),
					React.createElement("table", { className: "table table-modern" },
						React.createElement("thead", null,
							React.createElement("tr", null,
								React.createElement("th", null, "Ad Soyad"),
								React.createElement("th", null, "Kullanıcı Adı"),
								React.createElement("th", null, "İşlemler")
							)
						),
						React.createElement("tbody", null,
							filteredStudents.map((s) =>
								React.createElement("tr", { key: s.id },
									React.createElement("td", null, s.full_name),
									React.createElement("td", null, s.username),
									React.createElement("td", null,
										React.createElement("button", {
											className: "btn btn-modern btn-warning me-2",
											onClick: () => {
												setIsEditingUser(true);
												setEditingUserMeta({ user_id: s.user_id, type: "ogrenci" });
												setNewUserForm({ username: s.username, password: "", full_name: s.full_name, role: "ogrenci" });
												setShowUserModal(true);
											},
										}, "Düzenle"),
										React.createElement("button", {
											className: "btn btn-modern btn-danger",
											onClick: () => handleStudentDelete(s.id)
										}, "Sil")
									)
								)
							)
						)
					)
				)
			)
		);
	};

	const renderCourseStudentsModal = () => {
		if (!showCourseStudentsModal || !selectedCourseForStudents) return null;
		const course = selectedCourseForStudents;
		const enrolledStudents = enrollmentStudents.filter((stu) => {
			const courseIds = studentCourseMap[stu.id] || [];
			return courseIds.includes(course.id);
		});

		return React.createElement("div", { className: "modal-overlay", onClick: () => setShowCourseStudentsModal(false) },
			React.createElement("div", { className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement("div", { className: "modal-header-modern" },
					React.createElement("h4", null, `Dersi Alan Öğrenciler - ${course.name}`),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowCourseStudentsModal(false) }, "×")
				),
				React.createElement("div", { className: "modal-body-modern" },
					enrolledStudents.length === 0
						? React.createElement("p", null, "Bu dersi alan öğrenci bulunmuyor.")
						: React.createElement("table", { className: "table table-modern" },
							React.createElement("thead", null,
								React.createElement("tr", null,
									React.createElement("th", null, "ID"),
									React.createElement("th", null, "Ad Soyad"),
									React.createElement("th", null, "Kullanıcı Adı")
								)
							),
							React.createElement("tbody", null,
								enrolledStudents.map((stu) =>
									React.createElement("tr", { key: stu.id },
										React.createElement("td", null, stu.id),
										React.createElement("td", null, stu.full_name),
										React.createElement("td", null, stu.username || "-")
									)
								)
							)
						)
				),
				React.createElement("div", { className: "modal-footer-modern" },
					React.createElement("button", { className: "btn btn-modern btn-secondary", onClick: () => setShowCourseStudentsModal(false) }, "Kapat")
				)
			)
		);
	};

	const renderEnrollment = () => {
		const term = enrollmentSearchTerm.trim().toLowerCase();
		const filteredEnrollmentStudents = term
			? enrollmentStudents.filter((stu) =>
				(stu.full_name || "").toLowerCase().includes(term) ||
				(stu.username || "").toLowerCase().includes(term)
			)
			: enrollmentStudents;

		const renderCourseItem = (c) => {
			const selected = new Set(studentCourseMap[selectedStudent] || []);
			const isChecked = selected.has(c.id);
			return React.createElement("div", {
				key: c.id,
				className: "list-group-item list-group-item-action d-flex align-items-center",
				style: {
					cursor: "pointer",
					borderLeft: isChecked ? "4px solid #22c55e" : "4px solid transparent",
					backgroundColor: isChecked ? "#f0fdf4" : "white",
					transition: "all 0.3s ease"
				},
				onClick: async () => {
					const current = new Set(studentCourseMap[selectedStudent] || []);
					if (isChecked) current.delete(c.id);
					else current.add(c.id);

					const newList = Array.from(current);
					setStudentCourseMap((prev) => ({ ...prev, [selectedStudent]: newList }));

					try {
						await fetch("/api/bolum/student-courses", {
							method: "POST",
							headers: { "Content-Type": "application/json" },
							credentials: "include",
							body: JSON.stringify({ student_id: selectedStudent, course_ids: newList }),
						});
						showMessage(isChecked ? "Ders kaydı silindi." : "Ders kaydı eklendi.");
						// Ders kayıtları değişince hem kayıt haritasını hem derslerdeki öğrenci sayılarını güncelle
						await Promise.all([
							loadInstructors(), // enrollmentStudents & studentCourseMap
							loadCourses(),     // courses içindeki "Ogr. Sayisi" kolonunu tazeleyelim
						]);
					} catch (err) {
						showMessage("Ders kayıtları güncellenemedi.");
					}
				}
			},
			React.createElement("input", {
				type: "checkbox",
				className: "form-check-input me-3",
				checked: isChecked,
				readOnly: true,
				style: {
					pointerEvents: "none",
					width: "20px",
					height: "20px",
					flexShrink: 0
				}
			}),
			React.createElement("span", {
				style: {
					color: isChecked ? "#16a34a" : "#212529",
					fontWeight: isChecked ? "500" : "normal"
				}
			}, c.name,
				c.department_name ? ` (${c.department_name})` : ""
			)
		);
		};

		return React.createElement("div", { className: "card-modern" },
			React.createElement("h4", { className: "mb-3" }, "Öğrenci Ders Kayıtları"),
			React.createElement("div", { className: "row" },
				// Sol: Öğrenci listesi
				React.createElement("div", { className: "col-md-4 mb-3" },
					React.createElement("h5", null, "Öğrenciler"),
					React.createElement("div", { className: "mb-2" },
						React.createElement("input", {
							type: "text",
							className: "form-control",
							placeholder: "Öğrenci ara (ad soyad veya kullanıcı adı)",
							value: enrollmentSearchTerm,
							onChange: (e) => setEnrollmentSearchTerm(e.target.value),
						})
					),
					React.createElement("div", { className: "list-group" },
						filteredEnrollmentStudents.map((stu) =>
							React.createElement("button", {
								key: stu.id,
								className: `list-group-item list-group-item-action ${selectedStudent === stu.id ? "active" : ""}`,
								onClick: () => setSelectedStudent(stu.id),
							},
								React.createElement("div", null,
									React.createElement("strong", null, stu.full_name),
									React.createElement("br"),
									React.createElement("small", { className: "text-muted" }, stu.username)
								)
							)
						)
					)
				),
				// Sağ: Seçili öğrencinin dersleri
				React.createElement("div", { className: "col-md-8" },
					selectedStudent
						? React.createElement("div", null,
								React.createElement("h5", { className: "mb-3" },
									"Kendi Bölüm Dersleri",
									React.createElement("small", { className: "text-muted ms-2" }, "(İşaretli dersler kayıtlı)")
								),
								React.createElement("div", { className: "list-group mb-4" },
									enrollmentCourses.map((c) => renderCourseItem(c))
								),
								facultyOtherCourses && facultyOtherCourses.length > 0 &&
									React.createElement("div", null,
										React.createElement("h5", { className: "mb-3" }, "Fakültedeki Diğer Dersler"),
										React.createElement("div", { className: "list-group" },
											facultyOtherCourses.map((c) => renderCourseItem(c))
										)
									)
							)
						: React.createElement("div", { className: "alert alert-info" },
							"Ders kayıtlarını görüntülemek için soldan bir öğrenci seçin."
						)
				)
			)
		);
		};

	const renderAvailabilities = () => {
		const days = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"];
		return React.createElement("div", { className: "card-modern" },
			React.createElement("h4", null, "Müsaitlik Yönetimi"),
			React.createElement("div", { className: "row" },
				React.createElement("div", { className: "col-md-4 mb-3" },
					React.createElement("h5", null, "Öğretim Üyeleri"),
					React.createElement("div", { className: "list-group" },
						instructors.map((i) =>
							React.createElement("button", {
								key: i.id,
								className: `list-group-item list-group-item-action ${selectedInstructor === i.id ? "active" : ""}`,
								onClick: () => {
									setSelectedInstructor(i.id);
									setAvailForm({ ...availForm, instructor_id: i.id });
									loadAvailabilities(i.id);
								},
							}, i.full_name)
						)
					)
				),
				React.createElement("div", { className: "col-md-8" },
					selectedInstructor &&
						React.createElement("div", null,
							React.createElement("h5", null, "Haftalık Çalışma Günleri"),
							React.createElement("p", { className: "text-muted small" },
								"İşaretli günler hocanın çalıştığı günlerdir. İşareti kaldırdığınız günlerde sınav planlanmaz."
							),
							React.createElement("div", { className: "row" },
								days.map((d) => {
									const isWorking = availabilities.some((a) => a.day_of_week === d);
									return React.createElement("div", { className: "col-md-4 mb-2", key: d },
										React.createElement("div", { className: "form-check" },
											React.createElement("input", {
												type: "checkbox",
												className: "form-check-input",
												id: `day-${d}`,
												checked: isWorking,
												onChange: (e) => handleDayToggle(d, e.target.checked),
											}),
											React.createElement("label", {
												className: "form-check-label",
												htmlFor: `day-${d}`
											}, d)
										)
									);
								})
							)
						)
				)
			)
		);
	};

	const renderSchedule = () => {
		// Bölüm adını courses listesinden al (eğer varsa)
		const departmentName = courses.length > 0 && courses[0].department_name 
			? `${courses[0].department_name} Bölümü Sınav Programı`
			: "Sınav Programı";
		
		return React.createElement("div", { className: "card-modern" },
			React.createElement("h4", null, departmentName),
			React.createElement("div", { className: "d-flex flex-wrap gap-2 mb-3" },
				React.createElement("button", {
					className: "btn btn-modern btn-outline-primary",
					onClick: exportDeptScheduleToXLSX,
				}, "Excel'e Aktar"),
				React.createElement("button", {
					className: "btn btn-modern btn-outline-secondary",
					onClick: downloadDeptSchedulePDF,
				}, "PDF İndir")
			),
			React.createElement("table", { className: "table table-modern", id: "dept-schedule-table" },
				React.createElement("thead", null,
					React.createElement("tr", null,
						React.createElement("th", null, "Tarih"),
						React.createElement("th", null, "Saat"),
						React.createElement("th", null, "Ders"),
						React.createElement("th", null, "Ogretim Uyesi"),
						React.createElement("th", null, "Derslikler"),
						React.createElement("th", null, "Detay")
					)
				),
				React.createElement("tbody", null,
					exams.map((e) =>
						React.createElement("tr", { key: e.id },
							React.createElement("td", null, e.exam_date),
							React.createElement("td", null, `${e.start_time} - ${e.end_time}`),
							React.createElement("td", null, e.course_name),
							React.createElement("td", null, e.instructor_name),
							React.createElement("td", null, e.classroom_names || "-"),
							React.createElement("td", null,
								React.createElement("button", {
									className: "btn btn-modern btn-outline-primary btn-sm",
									onClick: () => openExamDetail(e.id),
								}, "Detay")
							)
						)
					)
				)
			)
		);
	};

	const renderExamDetailModal = () => {
		if (!showExamModal) return null;
		const data = examDetail;
		const exam = data && data.exam ? data.exam : null;
		const classrooms = data && data.classrooms ? data.classrooms : [];
		return React.createElement("div", { className: "modal-overlay", onClick: () => setShowExamModal(false) },
			React.createElement("div", { className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement("div", { className: "modal-header-modern" },
					React.createElement("h4", null, "Sınav Detayı"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowExamModal(false) }, "×")
				),
				React.createElement("div", { className: "modal-body-modern" },
					examDetailLoading && React.createElement("div", null, "Yükleniyor..."),
					!examDetailLoading && !exam && !data?.error && React.createElement("div", null, "Veri bulunamadı."),
					!examDetailLoading && data?.error && React.createElement("div", { className: "alert alert-modern alert-danger" }, data.error),
					!examDetailLoading && exam && React.createElement(React.Fragment, null,
						React.createElement("div", { className: "mb-3" },
							React.createElement("p", null, React.createElement("strong", null, "Tarih: "), exam.exam_date),
							React.createElement("p", null, React.createElement("strong", null, "Saat: "), `${exam.start_time} - ${exam.end_time}`),
							React.createElement("p", null, React.createElement("strong", null, "Ders: "), exam.course_name),
							React.createElement("p", null, React.createElement("strong", null, "Sınav Süresi: "), (exam.exam_duration || "") + " dk"),
							React.createElement("p", null, React.createElement("strong", null, "Bölüm: "), exam.department_name),
							React.createElement("p", null, React.createElement("strong", null, "Fakülte: "), exam.faculty_name)
						),
						classrooms.map((c) =>
							React.createElement("div", { key: c.classroom_id, className: "mb-3" },
								React.createElement("h5", { className: "mb-1" }, c.classroom_name),
								React.createElement("p", null,
									React.createElement("strong", null, "Gözetmen(ler): "),
									c.invigilators && c.invigilators.length > 0 ? c.invigilators.join(", ") : "-"
								),
								React.createElement("div", null,
									React.createElement("strong", null, "Öğrenciler:"),
									c.students && c.students.length > 0
										? React.createElement("ul", { className: "mt-1" }, c.students.map((s) => React.createElement("li", { key: s.student_id }, s.full_name)))
										: React.createElement("p", { className: "mt-1" }, "Öğrenci atanmadı.")
								)
							)
						)
					)
				),
				React.createElement("div", { className: "modal-footer-modern" },
					React.createElement("button", { className: "btn btn-modern btn-secondary", onClick: () => setShowExamModal(false) }, "Kapat")
				)
			)
		);
	};

	const renderUserModal = () => {
		if (!showUserModal) return null;
		return React.createElement("div", { className: "modal-overlay", onClick: () => setShowUserModal(false) },
			React.createElement("div", { className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement("div", { className: "modal-header-modern" },
					React.createElement("h4", null, isEditingUser ? "Kullanıcıyı Düzenle" : "Yeni Kullanıcı Oluştur"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowUserModal(false) }, "×")
				),
				React.createElement("form", { onSubmit: handleBolumUserCreate, className: "modal-body-modern" },
					React.createElement("div", { className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Kullanıcı Adı"),
						React.createElement("input", {
							type: "text",
							className: "form-control",
							value: newUserForm.username,
							onChange: (e) => setNewUserForm({ ...newUserForm, username: e.target.value }),
							required: true,
							autoFocus: true
						})
					),
					React.createElement("div", { className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Şifre"),
						React.createElement("input", {
							type: "password",
							className: "form-control",
							value: newUserForm.password,
							onChange: (e) => setNewUserForm({ ...newUserForm, password: e.target.value }),
							required: true
						})
					),
					React.createElement("div", { className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Ad Soyad"),
						React.createElement("input", {
							type: "text",
							className: "form-control",
							value: newUserForm.full_name,
							onChange: (e) => setNewUserForm({ ...newUserForm, full_name: e.target.value }),
							required: true
						})
					),
					React.createElement("div", { className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Rol"),
						React.createElement("select", {
							className: "form-select",
							value: newUserForm.role,
							onChange: (e) => setNewUserForm({ ...newUserForm, role: e.target.value })
						},
							React.createElement("option", { value: "ogretim_uyesi" }, "Öğretim Üyesi"),
							React.createElement("option", { value: "ogrenci" }, "Öğrenci")
						)
					),
					React.createElement("div", { className: "modal-footer-modern" },
						React.createElement("button", {
							type: "button",
							className: "btn btn-modern btn-secondary",
							onClick: () => setShowUserModal(false)
						}, "İptal"),
						React.createElement("button", {
							type: "submit",
							className: "btn btn-modern btn-primary"
						}, isEditingUser ? "Kaydet" : "Oluştur")
					)
				)
			)
		);
	};

	if (loading) return React.createElement("div", { className: "loading-modern" }, React.createElement("div", { className: "spinner" }));

	return React.createElement("div", { className: "admin-dashboard" },
		React.createElement("header", { className: "dashboard-header" },
			React.createElement("h2", null, "Bölüm Yetkilisi Paneli"),
			React.createElement("div", { className: "user-info-header" },
				React.createElement("span", null, currentUser?.full_name ? `Hoş geldiniz, ${currentUser.full_name}` : "Hoş geldiniz"),
				React.createElement("button", { onClick: handleLogout, className: "btn btn-modern btn-secondary ms-3" }, "Çıkış")
			)
		),
		React.createElement("div", { className: "dashboard-content" },
			message && React.createElement("div", { className: "alert alert-modern alert-info" }, message),
			React.createElement("div", { className: "nav nav-tabs-modern mb-3" },
				["courses", "instructors", "enrollment", "availabilities", "schedule"].map(tab => 
					React.createElement("button", { key: tab, className: `nav-link ${activeTab === tab ? "active" : ""}`, onClick: () => setActiveTab(tab) }, 
						{ courses: "Dersler", instructors: "Kullanıcılar", enrollment: "Ders Kayıt", availabilities: "Müsaitlikler", schedule: "Sınav Programı" }[tab]
					)
				)
			),
			activeTab === "courses" && renderCourses(),
			activeTab === "instructors" && renderInstructors(),
			activeTab === "enrollment" && renderEnrollment(),
			activeTab === "availabilities" && renderAvailabilities(),
			activeTab === "schedule" && renderSchedule()
		),
		renderCourseStudentsModal(),
		renderUserModal(),
		renderExamDetailModal()
	);
}

const deptRoot = document.getElementById("root");
if (deptRoot) {
	ReactDOM.createRoot(deptRoot).render(React.createElement(DepartmentHeadDashboard));
}