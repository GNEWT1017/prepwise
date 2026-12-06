// PrepWise client-side behavior. No outside services are called from here:
// the browser only talks to our own Flask server.
(function () {
  "use strict";

  // 1) Client-side validation (server-side validation still runs on every POST)
  document.querySelectorAll("form[data-validate]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var errors = [];
      Array.from(form.elements).filter(function (f) {
        return f.matches("input[required], select[required], input[type=number]");
      }).forEach(function (field) {
        var label = field.dataset.label || field.name;
        var value = field.value.trim();
        field.classList.remove("invalid");
        if (field.required && value === "") {
          errors.push(label + " is required.");
        } else if (field.type === "number" && value !== "") {
          var n = Number(value);
          if (Number.isNaN(n) || n < 0) {
            errors.push(label + " must be zero or more.");
          } else if (field.step === "1" && !Number.isInteger(n)) {
            errors.push(label + " must be a whole number.");
          }
        }
        if (errors.length && errors[errors.length - 1].indexOf(label) === 0) {
          field.classList.add("invalid");
        }
      });
      var sold = form.elements["sold"];
      var prepared = form.elements["prepared"];
      if (sold && prepared && Number(sold.value) > Number(prepared.value) * 3 + 50) {
        errors.push("Sold looks far too high compared with prepared.");
      }
      if (errors.length) {
        event.preventDefault();
        showError(form, errors[0]);
      }
    });
  });

  function showError(form, message) {
    var box = document.querySelector(".flash-client");
    if (!box) {
      box = document.createElement("div");
      box.className = "flash flash-error flash-client";
      box.setAttribute("role", "alert");
      document.querySelector("main").prepend(box);
    }
    box.textContent = message;
    box.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // 2) Dashboard bars: widths come from data attributes (CSP forbids inline styles)
  document.querySelectorAll(".bar-fill").forEach(function (el) {
    el.style.width = el.dataset.pct + "%";
  });

  // 3) AI coach: POST to our Flask route, which calls the AI service server-side
  var btn = document.getElementById("insights-btn");
  if (btn) {
    var out = document.getElementById("insights-out");
    btn.addEventListener("click", function () {
      btn.disabled = true;
      btn.textContent = "Thinking...";
      out.textContent = "";
      var token = document.querySelector('meta[name="csrf-token"]').content;
      fetch("/api/insights", { method: "POST", headers: { "X-CSRF-Token": token } })
        .then(function (res) { return res.json(); })
        .then(function (data) {
          out.textContent = data.ok ? data.insights : data.message;
          out.className = "insights " + (data.ok ? "ok" : "fail");
        })
        .catch(function () {
          out.textContent = "Could not reach the server. Check your connection.";
          out.className = "insights fail";
        })
        .finally(function () {
          btn.disabled = false;
          btn.textContent = "Get AI insights";
        });
    });
  }
})();
