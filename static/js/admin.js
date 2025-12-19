// Admin paneli - Tam fonksiyonel React dashboard
function AdminDashboard() {
	const [currentUser, setCurrentUser] = React.useState(null);
	const [loading, setLoading] = React.useState(true);
	const [activeTab, setActiveTab] = React.useState("structure");
	// Kullanıcı Listeleri
	const [userTables, setUserTables] = React.useState({ officials: [], instructors: [], students: [] });
	const [userSearchTerm, setUserSearchTerm] = React.useState("");
	const [isUserEditMode, setIsUserEditMode] = React.useState(false);
	const [editingUser, setEditingUser] = React.useState(null); // { type, id }
	const [showUserEditModal, setShowUserEditModal] = React.useState(false);
	const [userEditForm, setUserEditForm] = React.useState({ full_name: "", username: "", department_id: "" });
	// Derslikler
	const [classrooms, setClassrooms] = React.useState([]);
	const [classroomForm, setClassroomForm] = React.useState({ name: "", capacity: "", is_available: true, near_info: "" });
	const [editingClassroom, setEditingClassroom] = React.useState(null);
	const [showExamClassroomsModal, setShowExamClassroomsModal] = React.useState(false);
	// Kullanıcı Listeleri yükle
	const loadUserTables = async () => {
		try {
			const res = await fetch("/api/admin/user-tables", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setUserTables(data);
			}
		} catch (e) {}
	};
	const [message, setMessage] = React.useState(null);

	// Faculties & Departments
	const [faculties, setFaculties] = React.useState([]);
	const [departments, setDepartments] = React.useState([]);
	const [facultyForm, setFacultyForm] = React.useState({ name: "" });
	const [deptForm, setDeptForm] = React.useState({ name: "", faculty_id: "" });
	const [isFacultyEditMode, setIsFacultyEditMode] = React.useState(false);
	const [isDeptEditMode, setIsDeptEditMode] = React.useState(false);
	const [editingFaculty, setEditingFaculty] = React.useState(null);
	const [editingDept, setEditingDept] = React.useState(null);
	const [facultyEditName, setFacultyEditName] = React.useState("");
	const [deptEditForm, setDeptEditForm] = React.useState({ name: "", faculty_id: "" });
	const [showFacultyEditModal, setShowFacultyEditModal] = React.useState(false);
	const [showDeptEditModal, setShowDeptEditModal] = React.useState(false);

	// Department Officials
	const [officials, setOfficials] = React.useState([]);
	const [users, setUsers] = React.useState([]);
	const [officialForm, setOfficialForm] = React.useState({ department_id: "", user_id: "" });

	// User Creation Modal (sadece Bölüm Yetkilisi oluşturur)
	const [showUserModal, setShowUserModal] = React.useState(false);
	const [userForm, setUserForm] = React.useState({ username: "", password: "", full_name: "", faculty_id: "", department_id: "", role: "bolum_yetkilisi" });

	// Exam Schedule
	const [exams, setExams] = React.useState([]);
	const [filterFacultyId, setFilterFacultyId] = React.useState("");
	const [filterDeptId, setFilterDeptId] = React.useState("");
	const [showScheduleModal, setShowScheduleModal] = React.useState(false);
	const [scheduleForm, setScheduleForm] = React.useState({ start_date: "", end_date: "", exam_type: "donem_sonu" });

	React.useEffect(() => {
		fetch("/api/auth/me", { credentials: "include" })
			.then((res) => {
				if (!res.ok) throw new Error("Not authenticated");
				return res.json();
			})
			.then((data) => {
				if (data.role !== "Admin") {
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

	// === DEPARTMENT OFFICIALS HELPERS ===
	const loadOfficials = async () => {
		try {
			// Backend: /api/admin/department_officials JSON -> { users: [], officials: [] }
			const res = await fetch("/api/admin/department_officials", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setOfficials(data.officials || []);
				setUsers(data.users || []);
			}
		} catch (e) {
			showMessage("Bolum yetkilileri yuklenemedi.");
		}
	};

	// Derslik listesini yükle
	const loadClassrooms = async () => {
		try {
			const res = await fetch("/api/classrooms", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setClassrooms(data || []);
			}
		} catch (e) {
			showMessage("Derslikler yuklenemedi.");
		}
	};

	const handleOfficialSubmit = async (e) => {
		e.preventDefault();
		try {
			const res = await fetch("/api/admin/officials", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(officialForm),
			});
			if (!res.ok) throw new Error();
			showMessage("Bolum yetkilisi atandi.");
			setOfficialForm({ department_id: "", user_id: "" });
			// Atama sonrası hem bolum yetkilileri hem de genel kullanıcı
			// tabloları güncellensin ki "Kullanıcılar" sekmesi sayfa
			// yenilemeden anında güncellensin.
			loadOfficials();
			loadUserTables();
		} catch (e) {
			showMessage("Bolum yetkilisi atanamadi.");
		}
	};

	const loadAllData = async () => {
		try {
			await Promise.all([
				loadFaculties(),
				loadOfficials(),
				loadExamSchedule(),
				loadUserTables(),
				loadClassrooms(),
			]);
			setLoading(false);
		} catch (e) {
			setLoading(false);
		}
	};

	const showMessage = (text) => {
		setMessage(text);
		setTimeout(() => setMessage(null), 3000);
	};

	// === USER TABLE EDIT HELPERS ===
	const toggleUserEditMode = () => {
		setIsUserEditMode(!isUserEditMode);
	};

	const handleUserDelete = async () => {
		if (!editingUser) return;
		if (!confirm("Bu kullanıcıyı ve ilişkili kayıtları silmek istediğinize emin misiniz?")) return;
		const { type, id } = editingUser;
		let url = "";
		if (type === "official") {
			url = `/api/admin/officials/${id}`;
		} else if (type === "instructor") {
			url = `/api/admin/instructors/${id}`;
		} else if (type === "student") {
			url = `/api/admin/students/${id}`;
		} else {
			return;
		}
		try {
			const res = await fetch(url, {
				method: "DELETE",
				credentials: "include",
			});
			if (!res.ok) {
				showMessage("Kullanıcı silinemedi.");
				return;
			}
			const data = await res.json().catch(() => ({}));
			showMessage(data.message || "Kullanıcı silindi.");
			setShowUserEditModal(false);
			setIsUserEditMode(false);
			setEditingUser(null);
			setUserEditForm({ full_name: "", username: "", department_id: "" });
			loadUserTables();
		} catch (e) {
			showMessage("Kullanıcı silinemedi.");
		}
	};

	// Yeni Bölüm Yetkilisi oluşturma
	const handleUserCreate = async (e) => {
		e.preventDefault();
		try {
			const payload = {
				username: (userForm.username || "").trim(),
				password: (userForm.password || "").trim(),
				full_name: (userForm.full_name || "").trim(),
				role: userForm.role || "bolum_yetkilisi",
			};
			if (!payload.username || !payload.password || !payload.full_name) {
				showMessage("Tüm alanlar zorunludur.");
				return;
			}
			const res = await fetch("/api/admin/users", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(payload),
			});
			if (!res.ok) {
				let errMsg = "Kullanıcı oluşturulamadı.";
				try {
					const err = await res.json();
					if (err && (err.message || err.error)) {
						errMsg = err.message || err.error;
					}
				} catch (_) {}
				showMessage(errMsg);
				return;
			}
			const data = await res.json().catch(() => ({}));
			showMessage(data.message || "Bölüm yetkilisi oluşturuldu.");
			setUserForm({ username: "", password: "", full_name: "", faculty_id: "", department_id: "", role: "bolum_yetkilisi" });
			setShowUserModal(false);
			// Yeni kullanıcıyı atama listelerinde görebilmek için verileri tazele
			loadOfficials();
			loadUserTables();
		} catch (err) {
			showMessage("Kullanıcı oluşturulamadı.");
		}
	};

	const openUserEdit = (row, type) => {
		if (!isUserEditMode) return;
		// Mevcut bölüm id'sini, isimden departman listesinde bularak tahmin et
		let deptId = "";
		if (row.department && departments && departments.length > 0) {
			const dept = departments.find(
				(d) => (d.department_name || d.name) === row.department
			);
			if (dept) deptId = dept.id;
		}
		setEditingUser({ type, id: row.id });
		setUserEditForm({ full_name: row.full_name || row.username, username: row.username || "", department_id: deptId });
		setShowUserEditModal(true);
	};

	const handleUserUpdateSubmit = async (e) => {
		e.preventDefault();
		if (!editingUser) return;
		const { type, id } = editingUser;
		let url = "";
		if (type === "official") {
			url = `/api/admin/officials/${id}`;
		} else if (type === "instructor") {
			url = `/api/admin/instructors/${id}`;
		} else if (type === "student") {
			url = `/api/admin/students/${id}`;
		} else {
			return;
		}
		try {
			const payload = { ...userEditForm };
			// For officials, backend expects username via full_name field
			if (type === "official") {
				// Kullanıcının modaldaki "Ad Soyad" alanında yaptığı değişikliği baz al
				payload.full_name = userEditForm.full_name || userEditForm.username;
			}
			const res = await fetch(url, {
				method: "PUT",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(payload),
			});
			if (!res.ok) {
				throw new Error("Güncellenemedi");
			}
			showMessage("Kullanıcı guncellendi.");
			setShowUserEditModal(false);
			setIsUserEditMode(false);
			setEditingUser(null);
			setUserEditForm({ full_name: "", username: "", department_id: "" });
			loadUserTables();
		} catch (err) {
			showMessage("Kullanıcı guncellenemedi.");
		}
	};

	const handleLogout = async () => {
		await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
		window.location.href = "/";
	};

	// === FACULTIES & DEPARTMENTS ===
	const loadFaculties = async () => {
		try {
			const res = await fetch("/api/admin/faculties", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setFaculties(data || []);
			}
			const resD = await fetch("/api/admin/departments", { credentials: "include" });
			if (resD.ok) {
				const dataD = await resD.json();
				setDepartments(dataD || []);
			}
		} catch (e) {
			showMessage("Yapilar yuklenemedi.");
		}
	};

	const handleFacultySubmit = async (e) => {
		e.preventDefault();
		try {
			await fetch("/api/admin/faculties", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(facultyForm),
			});
			showMessage("Fakulte eklendi.");
			setFacultyForm({ name: "" });
			loadFaculties();
		} catch (e) {
			showMessage("Hata.");
		}
	};

	const handleDepartmentSubmit = async (e) => {
		e.preventDefault();
		try {
			await fetch("/api/admin/departments", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(deptForm),
			});
			showMessage("Bolum eklendi.");
			setDeptForm({ name: "", faculty_id: "" });
			loadFaculties();
		} catch (e) {
			showMessage("Hata.");
		}
	};

	// === FACULTY & DEPARTMENT EDIT HELPERS ===
	const toggleFacultyEditMode = () => {
		setIsFacultyEditMode(!isFacultyEditMode);
	};

	const toggleDeptEditMode = () => {
		setIsDeptEditMode(!isDeptEditMode);
	};

	const handleFacultyDelete = async () => {
		if (!editingFaculty) return;
		if (!confirm("Bu fakülteyi ve bağlı tüm verileri silmek istediğinize emin misiniz?")) return;
		try {
			const res = await fetch(`/api/admin/faculties/${editingFaculty.id}`, {
				method: "DELETE",
				credentials: "include",
			});
			if (!res.ok) {
				showMessage("Fakülte silinemedi.");
				return;
			}
			const data = await res.json().catch(() => ({}));
			showMessage(data.message || "Fakülte silindi.");
			setShowFacultyEditModal(false);
			setIsFacultyEditMode(false);
			setEditingFaculty(null);
			setFacultyEditName("");
			loadFaculties();
		} catch (e) {
			showMessage("Fakülte silinemedi.");
		}
	};

	const handleFacultyRowClick = (f) => {
		if (!isFacultyEditMode) return;
		setEditingFaculty(f);
		setFacultyEditName(f.name);
		setShowFacultyEditModal(true);
	};

	const handleDeptRowClick = (d) => {
		if (!isDeptEditMode) return;
		setEditingDept(d);
		setDeptEditForm({ name: d.department_name || d.name, faculty_id: d.faculty_id });
		setShowDeptEditModal(true);
	};

	const handleFacultyUpdateSubmit = async (e) => {
		e.preventDefault();
		if (!editingFaculty) return;
		try {
			const res = await fetch(`/api/admin/faculties/${editingFaculty.id}`, {
				method: "PUT",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify({ name: facultyEditName }),
			});
			if (!res.ok) {
				throw new Error("Güncellenemedi");
			}
			showMessage("Fakulte guncellendi.");
			setShowFacultyEditModal(false);
			setIsFacultyEditMode(false);
			setEditingFaculty(null);
			setFacultyEditName("");
			loadFaculties();
		} catch (err) {
			showMessage("Fakulte guncellenemedi.");
		}
	};

	const handleDeptUpdateSubmit = async (e) => {
		e.preventDefault();
		if (!editingDept) return;
		try {
			const res = await fetch(`/api/admin/departments/${editingDept.id}`,
				{
					method: "PUT",
					headers: { "Content-Type": "application/json" },
					credentials: "include",
					body: JSON.stringify({ name: deptEditForm.name, faculty_id: deptEditForm.faculty_id }),
				}
			);
			if (!res.ok) {
				throw new Error("Güncellenemedi");
			}
			showMessage("Bolum guncellendi.");
			setShowDeptEditModal(false);
			setIsDeptEditMode(false);
			setEditingDept(null);
			setDeptEditForm({ name: "", faculty_id: "" });
			loadFaculties();
		} catch (err) {
			showMessage("Bolum guncellenemedi.");
		}
	};

	const handleDeptDelete = async () => {
		if (!editingDept) return;
		if (!confirm("Bu bölümü ve bağlı tüm verileri silmek istediğinize emin misiniz?")) return;
		try {
			const res = await fetch(`/api/admin/departments/${editingDept.id}`, {
				method: "DELETE",
				credentials: "include",
			});
			if (!res.ok) {
				showMessage("Bölüm silinemedi.");
				return;
			}
			const data = await res.json().catch(() => ({}));
			showMessage(data.message || "Bölüm silindi.");
			setShowDeptEditModal(false);
			setIsDeptEditMode(false);
			setEditingDept(null);
			setDeptEditForm({ name: "", faculty_id: "" });
			loadFaculties();
		} catch (e) {
			showMessage("Bölüm silinemedi.");
		}
	};

	const handleClassroomSubmit = async (e) => {
		e.preventDefault();
		const method = editingClassroom ? "PUT" : "POST";
		const url = editingClassroom ? `/api/classrooms/${editingClassroom.id}` : "/api/classrooms";
		const payload = {
			...classroomForm,
			capacity: parseInt(classroomForm.capacity, 10) || 0,
		};
		try {
			const res = await fetch(url, {
				method,
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify(payload),
			});
			if (!res.ok) throw new Error();
			showMessage(editingClassroom ? "Derslik guncellendi." : "Derslik eklendi.");
			setClassroomForm({ name: "", capacity: "", is_available: true, near_info: "" });
			setEditingClassroom(null);
			loadClassrooms();
		} catch (e) {
			showMessage(editingClassroom ? "Derslik guncellenemedi." : "Derslik eklenemedi.");
		}
	};

	const handleClassroomEdit = (c) => {
		setEditingClassroom(c);
		setClassroomForm({
			name: c.name,
			capacity: c.capacity != null ? String(c.capacity) : "",
			is_available: !!c.is_available,
			near_info: c.near_info || "",
		});
	};

	const handleClassroomDelete = async (id) => {
		if (!confirm("Silmek istediginizden emin misiniz?")) return;
		try {
			await fetch(`/api/classrooms/${id}`, { method: "DELETE", credentials: "include" });
			showMessage("Derslik silindi.");
			loadClassrooms();
		} catch (e) {}
	};

	// === EXAM SCHEDULE ===
	const loadExamSchedule = async () => {
		try {
			const res = await fetch("/api/exams/schedule", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setExams(data.exams || []);
			}
		} catch (e) {}
	};

	const handleScheduleClick = () => {
		// Varsayılan tarih aralığını bugün + 14 gün olarak ayarla ve modalı aç
		const today = new Date();
		const end = new Date();
		end.setDate(end.getDate() + 14);
		const formatDate = (d) => d.toISOString().slice(0, 10);
		setScheduleForm({
			start_date: formatDate(today),
			end_date: formatDate(end),
			exam_type: "donem_sonu",
		});
		setShowScheduleModal(true);
	};

	const handleScheduleSubmit = async (e) => {
		if (e && e.preventDefault) e.preventDefault();
		const { start_date, end_date, exam_type } = scheduleForm;
		if (!start_date || !end_date) {
			showMessage("Başlangıç ve bitiş tarihleri zorunludur.");
			return;
		}
		if (!exam_type) {
			showMessage("Lütfen sınav tipini seçin.");
			return;
		}
		try {
			const res = await fetch("/api/admin/schedule", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				credentials: "include",
				body: JSON.stringify({ start_date, end_date, exam_type }),
			});
			if (res.ok) {
				const data = await res.json();
				if (data.warning) {
					showMessage(data.warning);
				} else {
					showMessage("Planlama tamamlandi.");
				}
				setShowScheduleModal(false);
				loadExamSchedule();
			} else {
				const err = await res.json();
				showMessage("Hata: " + (err.message || err.error || "Bilinmeyen hata"));
			}
		} catch (e) {
			showMessage("Planlama hatasi.");
		}
	};

	if (loading) {
		return React.createElement("div", { className: "loading-modern" }, React.createElement("div", { className: "spinner" }));
	}

	const filterExams = () => {
		let filtered = exams;
		if (filterFacultyId) filtered = filtered.filter((e) => e.faculty_id == filterFacultyId);
		if (filterDeptId) filtered = filtered.filter((e) => e.department_id == filterDeptId);
		return filtered;
	};

	// === RENDER TABS ===
	const renderTabs = () =>
		React.createElement(
			"div",
			{ className: "nav nav-tabs-modern mb-3" },
			[
				{ key: "structure", label: "Yapı Yönetimi" },
				{ key: "classrooms", label: "Derslikler" },
				{ key: "officials", label: "Bölüm Yetkilileri" },
				{ key: "schedule", label: "Sınav Programı" },
				{ key: "users", label: "Kullanıcı Listeleri" },
			].map((tab) =>
				React.createElement(
					"button",
					{
						key: tab.key,
						className: `nav-link ${activeTab === tab.key ? "active" : ""}`,
						onClick: () => setActiveTab(tab.key),
					},
					tab.label
				)
			)
		);

	// Derslik Yönetimi sekmesi
	const renderClassrooms = () =>
		React.createElement(
			"div",
			{ className: "card-modern" },
			React.createElement(
				"div",
				{ className: "d-flex justify-content-between align-items-center mb-3" },
				React.createElement("h4", { className: "mb-0" }, "Derslik Yönetimi"),
				React.createElement(
					"button",
					{
						className: "btn btn-modern btn-outline-primary",
						onClick: () => setShowExamClassroomsModal(true),
					},
					"Sınav Yapılabilecek Derslikler",
				),
			),
			React.createElement(
				"form",
				{ className: "form-modern row g-3 mb-3", onSubmit: handleClassroomSubmit },
				React.createElement(
					"div",
					{ className: "col-md-3" },
					React.createElement("input", {
						className: "form-control",
						placeholder: "Derslik Adı",
						value: classroomForm.name,
						onChange: (e) => setClassroomForm({ ...classroomForm, name: e.target.value }),
						required: true,
					}),
				),
				React.createElement(
					"div",
					{ className: "col-md-2" },
					React.createElement("input", {
						type: "number",
						className: "form-control",
						placeholder: "Kapasite",
						value: classroomForm.capacity,
						onChange: (e) => setClassroomForm({ ...classroomForm, capacity: e.target.value }),
					}),
				),
				React.createElement(
					"div",
					{ className: "col-md-3" },
					React.createElement("input", {
						className: "form-control",
						placeholder: "Konum",
						value: classroomForm.near_info,
						onChange: (e) => setClassroomForm({ ...classroomForm, near_info: e.target.value }),
					}),
				),
				React.createElement(
					"div",
					{ className: "col-md-2" },
					React.createElement("input", {
						type: "checkbox",
						className: "form-check-input me-2",
						checked: classroomForm.is_available,
						onChange: (e) => setClassroomForm({ ...classroomForm, is_available: e.target.checked }),
					}),
					"Uygun",
				),
				React.createElement(
					"div",
					{ className: "col-md-2" },
					React.createElement(
						"button",
						{ type: "submit", className: "btn btn-modern btn-primary w-100" },
						editingClassroom ? "Güncelle" : "Ekle",
					),
				),
			),
			React.createElement(
				"table",
				{ className: "table table-modern" },
				React.createElement(
					"thead",
					null,
					React.createElement(
						"tr",
						null,
						React.createElement("th", null, "Ad"),
						React.createElement("th", null, "Kapasite"),
						React.createElement("th", null, "Uygun"),
						React.createElement("th", null, "Konum"),
						React.createElement("th", null, "İşlemler")
					)
				),
				React.createElement(
					"tbody",
					null,
					classrooms.map((c) =>
						React.createElement(
							"tr",
							{ key: c.id },
							React.createElement("td", null, c.name),
							React.createElement("td", null, c.capacity),
							React.createElement("td", null, c.is_available ? "Evet" : "Hayır"),
							React.createElement("td", null, c.near_info || "-"),
							React.createElement(
								"td",
								null,
								React.createElement(
									"button",
									{
										className: "btn btn-modern btn-warning me-1",
										onClick: () => handleClassroomEdit(c),
									},
									"Düzenle"
								),
								React.createElement(
									"button",
									{
										className: "btn btn-modern btn-danger",
										onClick: () => handleClassroomDelete(c.id),
									},
									"Sil"
								)
							)
						)
					)
				)
			)
		);
// Kullanıcı Listeleri sekmesi
const renderUserTables = () => {
	const term = userSearchTerm.trim().toLowerCase();
	const filterByTerm = (list) =>
		term
			? list.filter((u) =>
					(u.full_name || "").toLowerCase().includes(term) ||
					(u.username || "").toLowerCase().includes(term)
			  )
			: list;

	const filteredOfficials = filterByTerm(userTables.officials || []);
	const filteredInstructors = filterByTerm(userTables.instructors || []);
	const filteredStudents = filterByTerm(userTables.students || []);

	return React.createElement(
		"div",
		{ className: "card-modern" },
		React.createElement(
			"div",
			{ className: "d-flex justify-content-between align-items-center mb-3" },
			React.createElement("h4", { className: "mb-0" }, "Kullanıcı Listeleri"),
			React.createElement(
				"button",
				{
					className: `btn btn-modern btn-outline-secondary${isUserEditMode ? " active" : ""}`,
					onClick: toggleUserEditMode,
					type: "button",
				},
				"Düzenle"
			)
		),
		React.createElement(
			"div",
			{ className: "mb-3" },
			React.createElement("input", {
				type: "text",
				className: "form-control",
				placeholder: "Kullanıcı ara (ad soyad veya kullanıcı adı)",
				value: userSearchTerm,
				onChange: (e) => setUserSearchTerm(e.target.value),
			})
		),
		React.createElement(
			"ul",
			{ className: "nav nav-tabs", role: "tablist" },
			[
				{ key: "officials", label: "Bölüm Yetkilileri" },
				{ key: "instructors", label: "Öğretim Üyeleri" },
				{ key: "students", label: "Öğrenciler" },
			].map((tab, idx) =>
				React.createElement(
					"li",
					{ className: "nav-item", role: "presentation", key: tab.key },
					React.createElement(
						"button",
						{
							className: `nav-link${idx === 0 ? " active" : ""}`,
							id: `${tab.key}-tab`,
							"data-bs-toggle": "tab",
							"data-bs-target": `#${tab.key}`,
							type: "button",
							role: "tab",
						},
						tab.label
					)
				)
			)
		),
		React.createElement(
			"div",
			{ className: "tab-content mt-3" },
			React.createElement(
				"div",
				{ className: "tab-pane fade show active", id: "officials", role: "tabpanel" },
				React.createElement(
					"table",
					{ className: "table table-modern" },
					React.createElement(
						"thead",
						null,
						React.createElement(
							"tr",
							null,
							React.createElement("th", null, "ID"),
							React.createElement("th", null, "Kullanıcı Adı"),
							React.createElement("th", null, "Ad Soyad"),
							React.createElement("th", null, "Bölüm")
						)
					),
					React.createElement(
						"tbody",
						null,
						filteredOfficials.map((row) =>
							React.createElement(
								"tr",
								{
									key: row.id,
									className: isUserEditMode ? "table-row-clickable" : "",
									onClick: () => openUserEdit(row, "official"),
								},
								React.createElement("td", null, row.id),
								React.createElement("td", null, row.username || "-"),
								React.createElement("td", null, row.full_name || row.username),
								React.createElement("td", null, row.department)
							)
						)
					)
				)
			),
			React.createElement(
				"div",
				{ className: "tab-pane fade", id: "instructors", role: "tabpanel" },
				React.createElement(
					"table",
					{ className: "table table-modern" },
					React.createElement(
						"thead",
						null,
						React.createElement(
							"tr",
							null,
							React.createElement("th", null, "ID"),
							React.createElement("th", null, "Kullanıcı Adı"),
							React.createElement("th", null, "Ad Soyad"),
							React.createElement("th", null, "Bölüm")
						)
					),
					React.createElement(
						"tbody",
						null,
						filteredInstructors.map((row) =>
							React.createElement(
								"tr",
								{
									key: row.id,
									className: isUserEditMode ? "table-row-clickable" : "",
									onClick: () => openUserEdit(row, "instructor"),
								},
								React.createElement("td", null, row.id),
								React.createElement("td", null, row.username || "-"),
								React.createElement("td", null, row.full_name),
								React.createElement("td", null, row.department)
							)
						)
					)
				)
			),
			React.createElement(
				"div",
				{ className: "tab-pane fade", id: "students", role: "tabpanel" },
				React.createElement(
					"table",
					{ className: "table table-modern" },
					React.createElement(
						"thead",
						null,
						React.createElement(
							"tr",
							null,
							React.createElement("th", null, "ID"),
							React.createElement("th", null, "Kullanıcı Adı"),
							React.createElement("th", null, "Ad Soyad"),
							React.createElement("th", null, "Bölüm")
						)
					),
					React.createElement(
						"tbody",
						null,
						filteredStudents.map((row) =>
							React.createElement(
								"tr",
								{
									key: row.id,
									className: isUserEditMode ? "table-row-clickable" : "",
									onClick: () => openUserEdit(row, "student"),
								},
								React.createElement("td", null, row.id),
								React.createElement("td", null, row.username || "-"),
								React.createElement("td", null, row.full_name),
								React.createElement("td", null, row.department)
							)
						)
					)
				)
			)
		)
	);
};

	// === RENDER USER MODAL ===
	const renderUserModal = () => {
		if (!showUserModal) return null;
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowUserModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Yeni Bölüm Yetkilisi Oluştur"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowUserModal(false) }, "×")
				),
				React.createElement(
					"form",
					{ onSubmit: handleUserCreate, className: "modal-body-modern" },
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Kullanıcı Adı"),
						React.createElement("input", { type: "text", className: "form-control", value: userForm.username, onChange: (e) => setUserForm({ ...userForm, username: e.target.value }), required: true, autoFocus: true })
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Şifre"),
						React.createElement("input", { type: "password", className: "form-control", value: userForm.password, onChange: (e) => setUserForm({ ...userForm, password: e.target.value }), required: true })
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Ad Soyad"),
						React.createElement("input", { type: "text", className: "form-control", value: userForm.full_name, onChange: (e) => setUserForm({ ...userForm, full_name: e.target.value }), required: true })
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Rol"),
						React.createElement(
							"select",
							{ className: "form-select", value: userForm.role, disabled: true },
							React.createElement("option", { value: "bolum_yetkilisi" }, "Bölüm Yetkilisi")
						)
					),
					React.createElement(
						"div",
						{ className: "modal-footer-modern" },
						React.createElement("button", { type: "button", className: "btn btn-modern btn-secondary", onClick: () => setShowUserModal(false) }, "İptal"),
						React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Oluştur")
					)
				)
			)
		);
	};

	// === RENDER USER EDIT MODAL ===
	const renderUserEditModal = () => {
		if (!showUserEditModal || !editingUser) return null;
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowUserEditModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Kullanıcı Düzenle"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowUserEditModal(false) }, "×")
				),
				React.createElement(
					"form",
					{ onSubmit: handleUserUpdateSubmit, className: "modal-body-modern" },
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Ad Soyad"),
						React.createElement("input", {
							className: "form-control",
							value: userEditForm.full_name,
							onChange: (e) => setUserEditForm({ ...userEditForm, full_name: e.target.value }),
							required: true,
						})
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Bölüm"),
						React.createElement(
							"select",
							{
								className: "form-select",
								value: userEditForm.department_id,
								onChange: (e) => setUserEditForm({ ...userEditForm, department_id: e.target.value }),
								required: true,
							},
							React.createElement("option", { value: "" }, "Bölüm Seç"),
							departments.map((d) =>
								React.createElement("option", { key: d.id, value: d.id }, d.department_name || d.name)
							)
						)
					),
					React.createElement(
						"div",
						{ className: "modal-footer-modern" },
						React.createElement("button", { type: "button", className: "btn btn-modern btn-secondary", onClick: () => setShowUserEditModal(false) }, "İptal"),
						React.createElement("button", { type: "button", className: "btn btn-modern btn-danger me-2", onClick: handleUserDelete }, "Sil"),
						React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Kaydet")
					)
				)
			)
		);
	};

	// === RENDER STRUCTURE ===
	const renderStructure = () =>
		React.createElement(
			"div",
			{ className: "card-modern" },
			React.createElement(
				"div",
				{ className: "d-flex justify-content-between align-items-center mb-3" },
				React.createElement("h4", { className: "mb-0" }, "Fakülteler ve Bölümler"),
				React.createElement("button", { className: "btn btn-modern btn-success", onClick: () => setShowUserModal(true) }, "Bölüm Yetkilisi Oluştur")
			),
			React.createElement(
				"div",
				{ className: "row g-4" },
				React.createElement(
					"div",
					{ className: "col-md-6" },
					React.createElement("h5", null, "Fakülte Ekle"),
					React.createElement(
						"form",
						{ onSubmit: handleFacultySubmit, className: "form-modern mb-3" },
						React.createElement("input", { className: "form-control mb-2", placeholder: "Fakülte Adı", value: facultyForm.name, onChange: (e) => setFacultyForm({ name: e.target.value }), required: true }),
						React.createElement(
							"div",
							{ className: "d-flex gap-2" },
							React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Ekle"),
							React.createElement(
								"button",
								{ type: "button", className: `btn btn-modern btn-outline-secondary${isFacultyEditMode ? " active" : ""}`, onClick: toggleFacultyEditMode },
								"Düzenle"
							)
						)
					),
					React.createElement(
						"table",
						{ className: "table table-modern" },
						React.createElement(
							"thead",
							null,
							React.createElement("tr", null, React.createElement("th", null, "Fakülte"))
						),
						React.createElement(
							"tbody",
							null,
							faculties.map((f) =>
								React.createElement(
									"tr",
									{
										key: f.id,
										className: isFacultyEditMode ? "table-row-clickable" : "",
										onClick: () => handleFacultyRowClick(f),
									},
									React.createElement("td", null, f.name)
								)
							)
						)
					)
				),
				React.createElement(
					"div",
					{ className: "col-md-6" },
					React.createElement("h5", null, "Bölüm Ekle"),
					React.createElement(
						"form",
						{ onSubmit: handleDepartmentSubmit, className: "form-modern mb-3" },
						React.createElement("input", { className: "form-control mb-2", placeholder: "Bölüm Adı", value: deptForm.name, onChange: (e) => setDeptForm({ ...deptForm, name: e.target.value }), required: true }),
						React.createElement(
							"select",
							{ className: "form-select mb-2", value: deptForm.faculty_id, onChange: (e) => setDeptForm({ ...deptForm, faculty_id: e.target.value }), required: true },
							React.createElement("option", { value: "" }, "Fakülte Seç"),
							faculties.map((f) => React.createElement("option", { key: f.id, value: f.id }, f.name))
						),
						React.createElement(
							"div",
							{ className: "d-flex gap-2" },
							React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Ekle"),
							React.createElement(
								"button",
								{ type: "button", className: `btn btn-modern btn-outline-secondary${isDeptEditMode ? " active" : ""}`, onClick: toggleDeptEditMode },
								"Düzenle"
							)
						)
					),
					React.createElement(
						"table",
						{ className: "table table-modern" },
						React.createElement(
							"thead",
							null,
							React.createElement("tr", null, React.createElement("th", null, "Bölüm"), React.createElement("th", null, "Fakülte"))
						),
						React.createElement(
							"tbody",
							null,
							departments.map((d) =>
								React.createElement(
									"tr",
									{
										key: d.id,
										className: isDeptEditMode ? "table-row-clickable" : "",
										onClick: () => handleDeptRowClick(d),
									},
									React.createElement("td", null, d.department_name),
									React.createElement("td", null, d.faculty_name)
								)
							)
						)
					)
				)
			)
		);

	// === RENDER FACULTY EDIT MODAL ===
	const renderFacultyEditModal = () => {
		if (!showFacultyEditModal || !editingFaculty) return null;
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowFacultyEditModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Fakülte Düzenle"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowFacultyEditModal(false) }, "×")
				),
				React.createElement(
					"form",
					{ onSubmit: handleFacultyUpdateSubmit, className: "modal-body-modern" },
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Fakülte Adı"),
						React.createElement("input", { className: "form-control", value: facultyEditName, onChange: (e) => setFacultyEditName(e.target.value), required: true })
					),
					React.createElement(
						"div",
						{ className: "modal-footer-modern" },
						React.createElement("button", { type: "button", className: "btn btn-modern btn-secondary", onClick: () => setShowFacultyEditModal(false) }, "İptal"),
						React.createElement("button", { type: "button", className: "btn btn-modern btn-danger me-2", onClick: handleFacultyDelete }, "Sil"),
						React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Kaydet")
					)
				)
			)
		);
	};

	// === RENDER DEPARTMENT EDIT MODAL ===
	const renderDeptEditModal = () => {
		if (!showDeptEditModal || !editingDept) return null;
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowDeptEditModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Bölüm Düzenle"),
					React.createElement("button", { className: "btn-close-modern", onClick: () => setShowDeptEditModal(false) }, "×")
				),
				React.createElement(
					"form",
					{ onSubmit: handleDeptUpdateSubmit, className: "modal-body-modern" },
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Bölüm Adı"),
						React.createElement("input", { className: "form-control", value: deptEditForm.name, onChange: (e) => setDeptEditForm({ ...deptEditForm, name: e.target.value }), required: true })
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Fakülte"),
						React.createElement(
							"div",
							{ className: "btn-group flex-wrap", role: "group" },
							faculties.map((f) =>
								React.createElement(
									"button",
									{
										key: f.id,
										type: "button",
										className:
											"btn btn-modern btn-sm me-2 mb-2 " +
											(String(deptEditForm.faculty_id) === String(f.id) ? "btn-primary" : "btn-outline-primary"),
										onClick: () => setDeptEditForm({ ...deptEditForm, faculty_id: f.id }),
									},
									f.name
								)
							)
						)
					),
					React.createElement(
						"div",
						{ className: "modal-footer-modern" },
						React.createElement("button", { type: "button", className: "btn btn-modern btn-secondary", onClick: () => setShowDeptEditModal(false) }, "İptal"),
						React.createElement("button", { type: "button", className: "btn btn-modern btn-danger me-2", onClick: handleDeptDelete }, "Sil"),
						React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary" }, "Kaydet")
					)
				)
			)
		);
	};

	// === RENDER OFFICIALS ===
	const renderOfficials = () =>
		React.createElement(
			"div",
			{ className: "card-modern" },
			React.createElement("h4", null, "Bölüm Yetkilisi Atama"),
			React.createElement(
				"form",
				{ className: "form-modern row g-3 mb-3", onSubmit: handleOfficialSubmit },
				React.createElement(
					"div",
					{ className: "col-md-4" },
					React.createElement(
						"select",
						{ className: "form-select", value: officialForm.department_id, onChange: (e) => setOfficialForm({ ...officialForm, department_id: e.target.value }), required: true },
						React.createElement("option", { value: "" }, "Bölüm Seç"),
						departments.map((d) => React.createElement("option", { key: d.id, value: d.id }, d.department_name || d.name))
					)
				),
				React.createElement(
					"div",
					{ className: "col-md-4" },
					React.createElement(
						"select",
						{ className: "form-select", value: officialForm.user_id, onChange: (e) => setOfficialForm({ ...officialForm, user_id: e.target.value }), required: true },
						React.createElement("option", { value: "" }, "Kullanıcı Seç"),
						users.map((u) => React.createElement("option", { key: u.id, value: u.id }, u.full_name || u.username))
					)
				),
				React.createElement("div", { className: "col-md-4" }, React.createElement("button", { type: "submit", className: "btn btn-modern btn-primary w-100" }, "Ata"))
			),
			React.createElement(
				"table",
				{ className: "table table-modern" },
				React.createElement(
					"thead",
					null,
					React.createElement("tr", null, React.createElement("th", null, "Bölüm"), React.createElement("th", null, "Fakülte"), React.createElement("th", null, "Yetkili"))
				),
				React.createElement(
					"tbody",
					null,
					officials.map((o) => React.createElement("tr", { key: o.id }, React.createElement("td", null, o.name), React.createElement("td", null, o.faculty_name), React.createElement("td", null, o.user_name || "-")))
				)
			)
		);

	// Yardımcı: tabloyu CSV olarak indir
	const exportTableToCSV = (tableId, filename) => {
		const table = document.getElementById(tableId);
		if (!table) return;
		// UTF-8 BOM ekleyerek Excel'in Türkçe karakterleri doğru algılamasını sağla
		let csv = "\uFEFF";
		for (const row of table.rows) {
			const cells = Array.from(row.cells).map((cell) => '"' + (cell.innerText || "").replace(/"/g, '""') + '"');
			csv += cells.join(";") + "\r\n";
		}
		const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
		const link = document.createElement("a");
		link.href = URL.createObjectURL(blob);
		link.download = filename;
		link.click();
	};

	// Yardımcı: sınav programını XLSX olarak indir (geniş sütunlar)
	const exportAdminScheduleToXLSX = () => {
		const table = document.getElementById("admin-schedule-table");
		if (!table) return;
		if (!window.XLSX || !XLSX.utils || !XLSX.writeFile) {
			alert("Excel kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}
		const wb = XLSX.utils.book_new();
		const ws = XLSX.utils.table_to_sheet(table, { raw: true });
		// Sütun genişliklerini ayarla (Tarih, Saat, Ders, Öğretim Üyesi, Derslikler, Bölüm)
		ws["!cols"] = [
			{ wch: 12 },
			{ wch: 18 },
			{ wch: 30 },
			{ wch: 30 },
			{ wch: 25 },
			{ wch: 25 },
		];
		XLSX.utils.book_append_sheet(wb, ws, "Sinav Programi");
		XLSX.writeFile(wb, "sinav_programi_admin.xlsx");
	};

	// Yardımcı: Türkçe karakter destekli doc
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

	// PDF olarak sınav programını indir (Türkçe karakter destekli)
	const downloadAdminSchedulePDF = async () => {
		const table = document.getElementById("admin-schedule-table");
		if (!table) return;

		const JsPDFCtor =
			(window.jspdf && window.jspdf.jsPDF) ||
			window.jsPDF ||
			null;
		if (!JsPDFCtor) {
			alert("PDF kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}

		// DepartmentHeadDashboard içindeki yardımcıyı tekrar kullan
		const doc = await createDocWithTurkishFont(JsPDFCtor);
		doc.setFontSize(14);
		doc.text("Tüm Fakülteler Sınav Programı", 40, 40);
		if (typeof doc.autoTable !== "function") {
			alert("PDF tablo eklentisi (autoTable) yüklenemedi.");
			return;
		}
		const head = [[]];
		const body = [];
		const thead = table.tHead;
		if (thead && thead.rows.length > 0) {
			const hCells = Array.from(thead.rows[0].cells).map((cell) => cell.innerText || "");
			head[0] = hCells;
		}
		for (const row of table.tBodies[0].rows) {
			const rowData = Array.from(row.cells).map((cell) => cell.innerText || "");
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
		doc.save("sinav_programi_admin.pdf");
	};

	// === RENDER SCHEDULE ===
	const renderSchedule = () => {
		// Seçilen fakülteye göre bölüm listesini daralt
		const filteredDepartments = filterFacultyId
			? departments.filter((d) => String(d.faculty_id) === String(filterFacultyId))
			: departments;

		return React.createElement(
			"div",
			{ className: "card-modern" },
			React.createElement("h4", null, "Sınav Programı"),
			React.createElement(
				"div",
				{ className: "d-flex flex-wrap gap-2 mb-3" },
				React.createElement("button", { className: "btn btn-modern btn-success", onClick: handleScheduleClick }, "Otomatik Planlama Başlat"),
				React.createElement(
					"button",
					{
						className: "btn btn-modern btn-outline-primary",
						onClick: exportAdminScheduleToXLSX,
					},
					"Excel'e Aktar"
				),
				React.createElement(
					"button",
					{
						className: "btn btn-modern btn-outline-secondary",
						onClick: downloadAdminSchedulePDF,
					},
					"PDF İndir"
				)
			),
			React.createElement(
				"div",
				{ className: "row g-3 mb-3" },
				React.createElement(
					"div",
					{ className: "col-md-3" },
					React.createElement(
						"select",
						{
							className: "form-select",
							value: filterFacultyId,
							onChange: (e) => {
								const val = e.target.value;
								setFilterFacultyId(val);
								// Fakülte değişince bölüm filtresini sıfırla
								setFilterDeptId("");
							},
						},
						React.createElement("option", { value: "" }, "Tüm Fakülteler"),
						faculties.map((f) => React.createElement("option", { key: f.id, value: f.id }, f.name))
					)
				),
				React.createElement(
					"div",
					{ className: "col-md-3" },
					React.createElement(
						"select",
						{ className: "form-select", value: filterDeptId, onChange: (e) => setFilterDeptId(e.target.value) },
						React.createElement("option", { value: "" }, "Tüm Bölümler"),
						filteredDepartments.map((d) =>
							React.createElement(
								"option",
								{ key: d.id, value: d.id },
								d.department_name || d.name
							)
						)
					)
				)
			),
			React.createElement(
				"table",
				{ className: "table table-modern", id: "admin-schedule-table" },
				React.createElement(
					"thead",
					null,
					React.createElement("tr", null, React.createElement("th", null, "Tarih"), React.createElement("th", null, "Saat"), React.createElement("th", null, "Ders"), React.createElement("th", null, "Öğretim Üyesi"), React.createElement("th", null, "Derslikler"), React.createElement("th", null, "Bölüm"))
				),
				React.createElement(
					"tbody",
					null,
					filterExams().map((e) =>
						React.createElement(
							"tr",
							{ key: e.id },
							React.createElement("td", null, e.exam_date),
							React.createElement("td", null, `${e.start_time} - ${e.end_time}`),
							React.createElement("td", null, e.course_name),
							React.createElement("td", null, e.instructor_name),
							React.createElement("td", null, e.classroom_names || "-"),
							React.createElement("td", null, e.department_name)
						)
					)
				)
			)
		);
	};

	// === RENDER SCHEDULE MODAL ===
	const renderScheduleModal = () => {
		if (!showScheduleModal) return null;
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowScheduleModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Sınav Planlama"),
					React.createElement(
						"button",
						{ className: "btn-close-modern", onClick: () => setShowScheduleModal(false) },
						"×"
					)
				),
				React.createElement(
					"form",
					{ onSubmit: handleScheduleSubmit, className: "modal-body-modern" },
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Sınav Tipi"),
						React.createElement(
							"select",
							{
								className: "form-select",
								value: scheduleForm.exam_type,
								onChange: (e) => setScheduleForm({ ...scheduleForm, exam_type: e.target.value }),
								required: true,
							},
							React.createElement("option", { value: "donem_sonu" }, "Dönem Sonu"),
							React.createElement("option", { value: "ara_sinav" }, "Ara Sınav")
						)
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Başlangıç Tarihi"),
						React.createElement("input", {
							type: "date",
							className: "form-control",
							value: scheduleForm.start_date,
							onChange: (e) => setScheduleForm({ ...scheduleForm, start_date: e.target.value }),
							required: true,
						})
					),
					React.createElement(
						"div",
						{ className: "mb-3" },
						React.createElement("label", { className: "form-label" }, "Bitiş Tarihi"),
						React.createElement("input", {
							type: "date",
							className: "form-control",
							value: scheduleForm.end_date,
							onChange: (e) => setScheduleForm({ ...scheduleForm, end_date: e.target.value }),
							required: true,
						})
					),
					React.createElement(
						"div",
						{ className: "modal-footer-modern" },
						React.createElement(
							"button",
							{ type: "button", className: "btn btn-modern btn-secondary", onClick: () => setShowScheduleModal(false) },
							"İptal"
						),
						React.createElement(
							"button",
							{ type: "submit", className: "btn btn-modern btn-primary" },
							"Planlamayı Başlat"
						),
					),
				),
			),
		);
	};

	// === RENDER EXAM CLASSROOMS MODAL ===
	const renderExamClassroomsModal = () => {
		if (!showExamClassroomsModal) return null;
		const examClassrooms = classrooms.filter((c) => c.is_available);
		return React.createElement(
			"div",
			{ className: "modal-overlay", onClick: () => setShowExamClassroomsModal(false) },
			React.createElement(
				"div",
				{ className: "modal-content-modern", onClick: (e) => e.stopPropagation() },
				React.createElement(
					"div",
					{ className: "modal-header-modern" },
					React.createElement("h4", null, "Sınav Yapılabilecek Derslikler"),
					React.createElement(
						"button",
						{ className: "btn-close-modern", onClick: () => setShowExamClassroomsModal(false) },
						"×"
					)
				),
				React.createElement(
					"div",
					{ className: "modal-body-modern" },
					React.createElement(
						"table",
						{ className: "table table-modern" },
						React.createElement(
							"thead",
							null,
							React.createElement(
								"tr",
								null,
								React.createElement("th", null, "Ad"),
								React.createElement("th", null, "Kapasite"),
								React.createElement("th", null, "Konum")
							)
						),
						React.createElement(
							"tbody",
							null,
							examClassrooms.length === 0
								? React.createElement(
									"tr",
									null,
									React.createElement(
										"td",
										{ colSpan: 3, className: "text-center" },
										"Sınav yapılabilecek derslik bulunamadı."
									)
								)
								: examClassrooms.map((c) =>
										React.createElement(
											"tr",
											{ key: c.id },
											React.createElement("td", null, c.name),
											React.createElement("td", null, c.capacity),
											React.createElement("td", null, c.near_info || "-")
										)
								)
						)
					)
				),
				React.createElement(
					"div",
					{ className: "modal-footer-modern" },
					React.createElement(
						"button",
						{ className: "btn btn-modern btn-secondary", onClick: () => setShowExamClassroomsModal(false) },
						"Kapat"
					)
				)
			)
		);
	};

	   return React.createElement(
		   "div",
		   { className: "admin-dashboard" },
		   React.createElement(
			   "header",
			   { className: "dashboard-header" },
			   React.createElement("h2", null, "Admin Paneli"),
			   React.createElement("div", { className: "user-info-header" }, React.createElement("span", { className: "me-3" }, `Hoş geldiniz, ${currentUser.full_name}`), React.createElement("button", { onClick: handleLogout, className: "btn btn-modern btn-secondary" }, "Çıkış"))
		   ),
		   React.createElement(
			   "div",
			   { className: "dashboard-content" },
			   message && React.createElement("div", { className: "alert alert-modern alert-info" }, message),
			   renderTabs(),
			   activeTab === "structure" && renderStructure(),
			   activeTab === "classrooms" && renderClassrooms(),
			   activeTab === "officials" && renderOfficials(),
			   activeTab === "schedule" && renderSchedule(),
		   	   activeTab === "users" && renderUserTables()
		   ),
		   renderUserModal(),
		   renderUserEditModal(),
		   renderScheduleModal(),
		   renderExamClassroomsModal(),
		   renderFacultyEditModal(),
		   renderDeptEditModal()
	   );
}

const adminRoot = document.getElementById("root");
if (adminRoot) {
	const adminApp = ReactDOM.createRoot(adminRoot);
	adminApp.render(React.createElement(AdminDashboard));
}
