function LoginForm() {
  const [username, setUsername] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [message, setMessage] = React.useState(null);

  // Input focus effects
  React.useEffect(() => {
    const inputs = document.querySelectorAll('.input-div input');
    inputs.forEach(input => {
      input.addEventListener('focus', function() {
        this.parentElement.parentElement.classList.add('focus');
      });
      input.addEventListener('blur', function() {
        if(this.value === '') {
          this.parentElement.parentElement.classList.remove('focus');
        }
      });
    });
  }, []);

  const onSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage(null);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.message || "Giriş başarısız");
      setMessage({ type: "success", text: "Giriş başarılı. Yönlendiriliyor..." });

      setTimeout(() => {
        if (data.user.role === "Admin") {
          window.location.href = "/admin";
        } else if (data.user.role === "Bölüm Başkanı") {
          window.location.href = "/bolum";
        } else if (data.user.role === "Öğretim Üyesi") {
          window.location.href = "/ogretim";
        } else if (data.user.role === "Öğrenci") {
          window.location.href = "/ogrenci";
        } else {
          window.location.href = "/";
        }
      }, 500);
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  // Wave SVG
  const waveSvg = React.createElement("svg", {
    key: "wave",
    className: "wave",
    viewBox: "0 0 1440 320",
    xmlns: "http://www.w3.org/2000/svg"
  }, 
    React.createElement("path", {
      fill: "#0f3460",
      fillOpacity: "0.8",
      d: "M0,96L48,112C96,128,192,160,288,186.7C384,213,480,235,576,213.3C672,192,768,128,864,128C960,128,1056,192,1152,208C1248,224,1344,192,1392,176L1440,160L1440,320L1392,320C1344,320,1248,320,1152,320C1056,320,960,320,864,320C768,320,672,320,576,320C480,320,384,320,288,320C192,320,96,320,48,320L0,320Z"
    })
  );

  // Left side image
  const imgDiv = React.createElement("div", { key: "img", className: "img" },
    React.createElement("img", { 
      src: "/static/images/login-image.png",
      alt: "Education System",
      onError: (e) => {
        // Fallback to another login-themed image if the custom image fails
        e.target.onerror = null;
        e.target.src = "https://images.unsplash.com/photo-1633265486064-086b219458ec?w=500&h=500&fit=crop";
      }
    })
  );

  // Username input div
  const usernameDiv = React.createElement("div", { key: "username-div", className: "input-div one" },
    React.createElement("div", { className: "i" },
      React.createElement("i", { className: "fas fa-user" })
    ),
    React.createElement("div", { className: "div" },
      React.createElement("h5", null, "Kullanıcı Adı"),
      React.createElement("input", {
        type: "text",
        className: "input",
        value: username,
        onChange: (e) => setUsername(e.target.value),
        required: true
      })
    )
  );

  // Password input div
  const passwordDiv = React.createElement("div", { key: "password-div", className: "input-div pass" },
    React.createElement("div", { className: "i" },
      React.createElement("i", { className: "fas fa-lock" })
    ),
    React.createElement("div", { className: "div" },
      React.createElement("h5", null, "Şifre"),
      React.createElement("input", {
        type: "password",
        className: "input",
        value: password,
        onChange: (e) => setPassword(e.target.value),
        required: true
      })
    )
  );

  // Submit button
  const submitButton = React.createElement("button", {
    key: "submit-btn",
    type: "submit",
    className: "btn",
    disabled: loading
  }, loading ? "Giriş yapılıyor..." : "Giriş Yap");

  // Login content (right side)
  const loginContent = React.createElement("div", { key: "login-content", className: "login-content" },
    React.createElement("form", { onSubmit: onSubmit },
      usernameDiv,
      passwordDiv,
      submitButton,
      message && React.createElement("div", { className: `msg ${message.type}` }, message.text)
    )
  );

  // Main container
  return React.createElement("div", null,
    waveSvg,
    React.createElement("div", { className: "container" },
      imgDiv,
      loginContent
    )
  );
}

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(React.createElement(LoginForm));
