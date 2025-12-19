// Ogrenci paneli - React dashboard
function StudentDashboard() {
	const [currentUser, setCurrentUser] = React.useState(null);
	const [loading, setLoading] = React.useState(true);
	const [courses, setCourses] = React.useState([]);
	const [exams, setExams] = React.useState([]);

	React.useEffect(() => {
		fetch("/api/auth/me", { credentials: "include" })
			.then((res) => {
				if (!res.ok) throw new Error("Not authenticated");
				return res.json();
			})
			.then((data) => {
				if (data.role !== "Öğrenci") {
					alert("Bu sayfaya erisim yetkiniz yok!");
					window.location.href = "/";
					return;
				}
				setCurrentUser(data);
				loadData();
			})
			.catch(() => {
				window.location.href = "/";
			});
	}, []);

	const loadData = async () => {
		try {
			const res = await fetch("/api/student/info", { credentials: "include" });
			if (res.ok) {
				const data = await res.json();
				setCourses(data.courses || []);
				setExams(data.exams || []);
			}
		} catch (e) {}
		setLoading(false);
	};

	const handleLogout = async () => {
		await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
		window.location.href = "/";
	};

	// Yardımcı: öğrenci sınav programını CSV olarak indir
	const exportStudentScheduleToCSV = () => {
		const table = document.getElementById("student-schedule-table");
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
		link.download = "sinav_programim_ogrenci.csv";
		link.click();
	};

	// Yardımcı: öğrenci sınav programını XLSX olarak indir (geniş sütunlar)
	const exportStudentScheduleToXLSX = () => {
		const table = document.getElementById("student-schedule-table");
		if (!table) return;
		if (!window.XLSX || !XLSX.utils || !XLSX.writeFile) {
			alert("Excel kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}
		const wb = XLSX.utils.book_new();
		const ws = XLSX.utils.table_to_sheet(table, { raw: true });
		// Sütun genişlikleri (Tarih, Saat, Ders, Sınav Süresi, Derslik, Konum)
		ws["!cols"] = [
			{ wch: 12 },
			{ wch: 18 },
			{ wch: 30 },
			{ wch: 15 },
			{ wch: 25 },
			{ wch: 30 },
		];
		XLSX.utils.book_append_sheet(wb, ws, "Sinav Programim");
		XLSX.writeFile(wb, "sinav_programim_ogrenci.xlsx");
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

	// Öğrenci sınav programını PDF olarak indir (Türkçe karakter destekli)
	const downloadStudentSchedulePDF = async () => {
		const table = document.getElementById("student-schedule-table");
		if (!table) return;

		const JsPDFCtor =
			(window.jspdf && window.jspdf.jsPDF) ||
			window.jsPDF ||
			null;
		if (!JsPDFCtor) {
			alert("PDF kütüphanesi yüklenemedi. Lütfen sayfayı yenileyip tekrar deneyin.");
			return;
		}

		const doc = await createDocWithTurkishFont(JsPDFCtor);
		doc.setFontSize(14);
		const pdfTitle = currentUser?.full_name ? `${currentUser.full_name} - Sınav Programım` : "Sınav Programım";
		doc.text(pdfTitle, 40, 40);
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
		doc.autoTable({ head, body, startY: 60, styles: { font: "Poppins" } });
		doc.save("sinav_programim_ogrenci.pdf");
	};

	if (loading) {
		return React.createElement("div", { className: "loading-modern" }, React.createElement("div", { className: "spinner" }));
	}

	return React.createElement(
		"div",
		{ className: "admin-dashboard" },
		React.createElement(
			"div",
			{ className: "dashboard-header" },
			React.createElement("h2", null, "Öğrenci Paneli"),
			React.createElement(
				"div",
				{ className: "user-info-header" },
				React.createElement("span", null, "Hoş geldiniz, " + currentUser.full_name),
				React.createElement(
					"button",
					{ onClick: handleLogout, className: "btn btn-modern btn-secondary" },
					"Çıkış"
				)
			)
		),
		React.createElement(
			"div",
			{ className: "dashboard-content" },
			React.createElement(
				"div",
				{ className: "card-modern mb-4" },
				React.createElement("h4", null, "Kayitli Oldugum Dersler"),
				React.createElement(
					"table",
					{ className: "table table-modern" },
					React.createElement(
						"thead",
						null,
						React.createElement(
							"tr",
							null,
							React.createElement("th", null, "Ders Adi"),
							React.createElement("th", null, "Ogretim Uyesi"),
							React.createElement("th", null, "Sinav Var mi?")
						)
					),
					React.createElement(
						"tbody",
						null,
						courses.length === 0 &&
							React.createElement(
								"tr",
								null,
								React.createElement(
									"td",
									{ colSpan: 3, className: "text-center" },
									"Henuz ders kaydınız yok."
								)
							),
						courses.map((c) =>
							React.createElement(
								"tr",
								{ key: c.id },
								React.createElement("td", null, c.name),
								React.createElement("td", null, c.instructor_name),
								React.createElement("td", null, c.exam_exists ? "Evet" : "Hayir")
							)
						)
					)
				)
			),
			React.createElement(
				"div",
				{ className: "card-modern" },
				React.createElement("h4", null, "Sinav Programim"),
				React.createElement(
					"div",
					{ className: "d-flex flex-wrap gap-2 mb-3" },
					React.createElement(
						"button",
						{
							className: "btn btn-modern btn-outline-primary",
							onClick: exportStudentScheduleToXLSX,
						},
						"Excel'e Aktar"
					),
					React.createElement(
						"button",
						{
							className: "btn btn-modern btn-outline-secondary",
							onClick: downloadStudentSchedulePDF,
						},
						"PDF İndir"
					)
				),
				React.createElement(
					"table",
					{ className: "table table-modern", id: "student-schedule-table" },
					React.createElement(
						"thead",
						null,
						React.createElement(
							"tr",
							null,
							React.createElement("th", null, "Tarih"),
							React.createElement("th", null, "Saat"),
							React.createElement("th", null, "Ders"),
							React.createElement("th", null, "Sinav Suresi"),
							React.createElement("th", null, "Derslik"),
							React.createElement("th", null, "Konum")
						)
					),
					React.createElement(
						"tbody",
						null,
						exams.length === 0 &&
							React.createElement(
								"tr",
								null,
								React.createElement(
									"td",
									{ colSpan: 6, className: "text-center" },
									"Henuz sinav programi olusturulmamis."
								)
							),
						exams.map((e) =>
							React.createElement(
								"tr",
								{ key: e.id },
								React.createElement("td", null, e.exam_date),
								React.createElement("td", null, e.start_time + " - " + e.end_time),
								React.createElement("td", null, e.course_name),
								React.createElement("td", null, (e.exam_duration || "") + " dk"),
								React.createElement("td", null, e.classroom_names || "-"),
								React.createElement("td", null, e.classroom_location || "-")
							)
						)
					)
				)
			)
		)
	);
}

const studentRoot = document.getElementById("root");
if (studentRoot) {
	const studentApp = ReactDOM.createRoot(studentRoot);
	studentApp.render(React.createElement(StudentDashboard));
}
